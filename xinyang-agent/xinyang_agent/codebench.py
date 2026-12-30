"""自主研发软件开发工作台（v0.4）：多语言生成代码、本地运行、自动修复。

流程：选语言 → 描述需求 → 生成代码 → 本地运行/测试 → 报错自动修复循环。
- 生成：配置了免费模型 Key 时走网关（自动选择/切换）；没 Key 时用内置
  模板脚手架（每种语言一个可运行的起步程序 + 需求注释），诚实标注来源。
- 运行：子进程直接执行（不用 shell），超时限制、输出截断、工作目录锁定
  在项目目录内、环境变量清空敏感项；解释器/编译器不存在时明确报错。
  这是本机自用工具的安全边界，不是多租户沙箱——不要把服务暴露公网。
- 修复：运行失败且有模型可用时，把报错发给模型改代码再跑，最多 N 轮；
  没模型时回报报错原文，不假装修好了。
- 项目文件：data/projects/<项目名>/，可列出、读取、保存（路径防穿越）。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .config import PROJECT_ROOT

DEFAULT_PROJECTS_DIR = PROJECT_ROOT / "data" / "projects"
MAX_OUTPUT_CHARS = 8000
MAX_FILE_BYTES = 256 * 1024
DEFAULT_TIMEOUT = 10.0

# 语言注册表：扩展名、运行命令（{file} 占位）、脚手架模板
LANGUAGES: dict[str, dict] = {
    "python": {"name": "Python", "ext": "py",
               "run": [sys.executable, "{file}"]},
    "javascript": {"name": "JavaScript (Node)", "ext": "js",
                   "run": ["node", "{file}"]},
    "typescript": {"name": "TypeScript", "ext": "ts",
                   "run": ["npx", "--yes", "tsx", "{file}"]},
    "java": {"name": "Java", "ext": "java",
             "run": ["java", "{file}"]},  # JDK 11+ 单文件运行
    "c": {"name": "C", "ext": "c",
          "build": ["cc", "{file}", "-o", "{bin}"], "run": ["{bin}"]},
    "cpp": {"name": "C++", "ext": "cpp",
            "build": ["c++", "{file}", "-o", "{bin}"], "run": ["{bin}"]},
    "go": {"name": "Go", "ext": "go", "run": ["go", "run", "{file}"]},
    "rust": {"name": "Rust", "ext": "rs",
             "build": ["rustc", "{file}", "-o", "{bin}"], "run": ["{bin}"]},
    "php": {"name": "PHP", "ext": "php", "run": ["php", "{file}"]},
    "html": {"name": "HTML", "ext": "html", "run": None},  # 浏览器打开
    "css": {"name": "CSS", "ext": "css", "run": None},
    "sql": {"name": "SQL (SQLite)", "ext": "sql",
            "run": [sys.executable, "-c",
                    "import sqlite3,sys;print(sqlite3.connect(':memory:')"
                    ".executescript(open(sys.argv[1],encoding='utf-8').read())"
                    " or 'SQL 执行成功')", "{file}"]},
    "bash": {"name": "Bash", "ext": "sh", "run": ["bash", "{file}"]},
    "ruby": {"name": "Ruby", "ext": "rb", "run": ["ruby", "{file}"]},
}

_SCAFFOLDS: dict[str, str] = {
    "python": '# 需求：{req}\n# 光枢 Agent 代码工作台脚手架（未配置模型时生成，可直接运行）\n\n\ndef main():\n    print("你好，我是光枢 Agent 生成的 Python 程序")\n    print("需求：{req}")\n\n\nif __name__ == "__main__":\n    main()\n',
    "javascript": '// 需求：{req}\n// 光枢 Agent 代码工作台脚手架（未配置模型时生成，可直接运行）\nconsole.log("你好，我是光枢 Agent 生成的 JavaScript 程序");\nconsole.log("需求：{req}");\n',
    "typescript": '// 需求：{req}\nconst message: string = "你好，我是光枢 Agent 生成的 TypeScript 程序";\nconsole.log(message);\nconsole.log("需求：{req}");\n',
    "java": '// 需求：{req}\npublic class Main {\n    public static void main(String[] args) {\n        System.out.println("你好，我是光枢 Agent 生成的 Java 程序");\n        System.out.println("需求：{req}");\n    }\n}\n',
    "c": '/* 需求：{req} */\n#include <stdio.h>\nint main(void) {\n    printf("你好，我是光枢 Agent 生成的 C 程序\\n");\n    printf("需求：{req}\\n");\n    return 0;\n}\n',
    "cpp": '// 需求：{req}\n#include <iostream>\nint main() {\n    std::cout << "你好，我是光枢 Agent 生成的 C++ 程序" << std::endl;\n    std::cout << "需求：{req}" << std::endl;\n    return 0;\n}\n',
    "go": '// 需求：{req}\npackage main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println("你好，我是光枢 Agent 生成的 Go 程序")\n\tfmt.Println("需求：{req}")\n}\n',
    "rust": '// 需求：{req}\nfn main() {\n    println!("你好，我是光枢 Agent 生成的 Rust 程序");\n    println!("需求：{req}");\n}\n',
    "php": '<?php\n// 需求：{req}\necho "你好，我是光枢 Agent 生成的 PHP 程序\\n";\necho "需求：{req}\\n";\n',
    "html": '<!DOCTYPE html>\n<html lang="zh-CN">\n<head><meta charset="UTF-8"><title>光枢 Agent 生成的页面</title></head>\n<body>\n<h1>你好，我是光枢 Agent 生成的页面</h1>\n<p>需求：{req}</p>\n</body>\n</html>\n',
    "css": '/* 需求：{req} */\nbody { font-family: sans-serif; background: #12275c; color: #f6d488; }\n',
    "sql": '-- 需求：{req}\nCREATE TABLE demo (id INTEGER PRIMARY KEY, name TEXT);\nINSERT INTO demo (name) VALUES (\'光枢 Agent\');\n',
    "bash": '#!/usr/bin/env bash\n# 需求：{req}\necho "你好，我是光枢 Agent 生成的 Bash 脚本"\necho "需求：{req}"\n',
    "ruby": '# 需求：{req}\nputs "你好，我是光枢 Agent 生成的 Ruby 程序"\nputs "需求：{req}"\n',
}

_SAFE_NAME_RE = re.compile(r"^[\w\u4e00-\u9fff][\w\u4e00-\u9fff .\-]{0,60}$")


def _safe_name(name: str, what: str = "名称") -> str:
    name = (name or "").strip()
    if not _SAFE_NAME_RE.match(name) or ".." in name:
        raise ValueError(f"{what}不合法：只能用中文/字母/数字/空格/-/_/.，且不能含 ..")
    return name


def extract_code(reply: str) -> str:
    """从模型回复里提取第一个代码块；没有代码块就整段当代码。"""
    match = re.search(r"```[a-zA-Z0-9_+-]*\n(.*?)```", reply or "", re.S)
    return (match.group(1) if match else (reply or "")).strip() + "\n"


class CodeBench:
    """代码工作台。gateway 可为 None（纯脚手架模式）。"""

    def __init__(self, projects_dir: str | Path | None = None, gateway=None):
        self.root = Path(projects_dir) if projects_dir else DEFAULT_PROJECTS_DIR
        self.gateway = gateway

    # ---------------- 语言与项目 ----------------
    def languages(self) -> list[dict]:
        result = []
        for lid, info in LANGUAGES.items():
            runner = (info.get("build") or info.get("run") or [None])[0]
            available = bool(runner) and (
                runner == sys.executable or shutil.which(runner) is not None)
            result.append({"id": lid, "name": info["name"], "ext": info["ext"],
                           "runnable": info.get("run") is not None,
                           "runner_available": available})
        return result

    def _project_dir(self, project: str) -> Path:
        return self.root / _safe_name(project, "项目名")

    def list_projects(self) -> list[dict]:
        if not self.root.exists():
            return []
        projects = []
        for path in sorted(self.root.iterdir()):
            if path.is_dir():
                files = [p.name for p in sorted(path.iterdir()) if p.is_file()]
                projects.append({"name": path.name, "files": files})
        return projects

    def list_files(self, project: str) -> list[str]:
        directory = self._project_dir(project)
        if not directory.exists():
            return []
        return [p.name for p in sorted(directory.iterdir()) if p.is_file()]

    def _file_path(self, project: str, filename: str) -> Path:
        filename = _safe_name(filename, "文件名")
        path = (self._project_dir(project) / filename).resolve()
        if self._project_dir(project).resolve() not in path.parents:
            raise ValueError("文件路径不合法")
        return path

    def read_file(self, project: str, filename: str) -> str:
        path = self._file_path(project, filename)
        if not path.exists():
            raise ValueError(f"文件不存在：{filename}")
        return path.read_text(encoding="utf-8", errors="replace")

    def save_file(self, project: str, filename: str, content: str) -> dict:
        if len((content or "").encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError("文件太大了（上限 256KB）")
        path = self._file_path(project, filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"project": project, "file": filename,
                "bytes": len(content.encode("utf-8"))}

    # ---------------- 生成 ----------------
    def _model_reply(self, prompt: str) -> tuple[str, str] | None:
        """走免费模型网关生成；没配置/失败返回 None（调用方降级脚手架）。"""
        if self.gateway is None or not self.gateway.is_configured:
            return None
        try:
            result = self.gateway.chat(
                [{"role": "system", "content":
                  "你是光枢 Agent 的自主研发软件开发引擎。只输出一个完整的"
                  "代码块，不要解释；代码要能直接运行，注释用中文。"},
                 {"role": "user", "content": prompt}],
                provider_id="auto")
        except Exception:
            return None
        return result.reply, f"{result.provider_name} · {result.model}"

    def generate(self, language: str, requirement: str,
                 project: str = "我的项目") -> dict:
        language = (language or "").strip().lower()
        if language not in LANGUAGES:
            raise ValueError(f"不支持的语言：{language}（支持："
                             + "、".join(LANGUAGES) + "）")
        requirement = (requirement or "").strip()
        if not requirement:
            raise ValueError("请先描述要开发什么")
        info = LANGUAGES[language]
        filename = ("Main.java" if language == "java"
                    else f"main.{info['ext']}")
        model = self._model_reply(
            f"用 {info['name']} 写一个完整可运行的程序，需求：{requirement}")
        if model:
            code, source = extract_code(model[0]), f"免费大模型生成（{model[1]}）"
        else:
            safe_req = requirement.replace('"', "'").replace("\n", " ")[:200]
            code = _SCAFFOLDS[language].format(req=safe_req)
            source = "本地模板脚手架（未配置免费模型 Key；配置后将由大模型按需求生成）"
        saved = self.save_file(project, filename, code)
        return {"project": project, "file": filename, "language": language,
                "code": code, "source": source, **saved}

    # ---------------- 运行 ----------------
    def run(self, project: str, filename: str, language: str,
            timeout: float = DEFAULT_TIMEOUT) -> dict:
        language = (language or "").strip().lower()
        if language not in LANGUAGES:
            raise ValueError(f"不支持的语言：{language}")
        info = LANGUAGES[language]
        path = self._file_path(project, filename)
        if not path.exists():
            raise ValueError(f"文件不存在：{filename}")
        if info.get("run") is None:
            return {"ok": True, "exit_code": 0, "timed_out": False,
                    "stdout": "这是网页文件，用浏览器打开即可预览。",
                    "stderr": "", "note": "html/css 不在终端运行"}
        timeout = max(1.0, min(float(timeout or DEFAULT_TIMEOUT), 60.0))
        binary = path.with_suffix(".out")
        steps = []
        if info.get("build"):
            steps.append([part.format(file=str(path), bin=str(binary))
                          for part in info["build"]])
        steps.append([part.format(file=str(path), bin=str(binary))
                      for part in info["run"]])
        # 清空敏感环境变量：子进程拿不到任何 API key
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(path.parent),
               "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8"}
        stdout = stderr = ""
        for command in steps:
            runner = command[0]
            if runner != sys.executable and not Path(runner).exists() \
                    and shutil.which(runner) is None:
                return {"ok": False, "exit_code": None, "timed_out": False,
                        "stdout": "", "stderr":
                        f"本机没装 {runner}，装好后就能运行 {info['name']} 代码。"}
            try:
                proc = subprocess.run(
                    command, cwd=str(path.parent), env=env,
                    capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                return {"ok": False, "exit_code": None, "timed_out": True,
                        "stdout": (exc.stdout or "")[:MAX_OUTPUT_CHARS]
                        if isinstance(exc.stdout, str) else "",
                        "stderr": f"运行超过 {timeout:.0f} 秒，已自动停止（防死循环）。"}
            stdout += proc.stdout or ""
            stderr += proc.stderr or ""
            if proc.returncode != 0:
                return {"ok": False, "exit_code": proc.returncode,
                        "timed_out": False,
                        "stdout": stdout[:MAX_OUTPUT_CHARS],
                        "stderr": stderr[:MAX_OUTPUT_CHARS]}
        return {"ok": True, "exit_code": 0, "timed_out": False,
                "stdout": stdout[:MAX_OUTPUT_CHARS],
                "stderr": stderr[:MAX_OUTPUT_CHARS]}

    # ---------------- 生成→运行→自动修复循环 ----------------
    def develop(self, language: str, requirement: str,
                project: str = "我的项目", max_rounds: int = 3) -> dict:
        """一键自主开发：生成代码、运行、报错自动修复（最多 max_rounds 轮）。"""
        generated = self.generate(language, requirement, project)
        rounds = []
        result = self.run(project, generated["file"], language)
        rounds.append({"round": 1, "action": "运行", "ok": result["ok"]})
        attempt = 1
        while not result["ok"] and attempt < max(1, min(max_rounds, 5)):
            code = self.read_file(project, generated["file"])
            model = self._model_reply(
                f"这段 {LANGUAGES[language]['name']} 代码运行报错，请修复后"
                f"只输出完整代码块。\n需求：{requirement}\n代码：\n```\n{code}```\n"
                f"报错：\n{result['stderr'][:2000]}")
            if not model:
                rounds.append({"round": attempt + 1, "action": "自动修复",
                               "ok": False,
                               "note": "未配置免费模型，无法自动修复；"
                                       "报错原文见结果，配置 Key 后可自动修复"})
                break
            self.save_file(project, generated["file"], extract_code(model[0]))
            attempt += 1
            result = self.run(project, generated["file"], language)
            rounds.append({"round": attempt, "action": "自动修复后运行",
                           "ok": result["ok"], "by": model[1]})
        return {"project": project, "file": generated["file"],
                "language": language, "source": generated["source"],
                "code": self.read_file(project, generated["file"]),
                "run": result, "rounds": rounds}
