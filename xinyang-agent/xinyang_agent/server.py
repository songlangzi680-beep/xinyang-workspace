"""Web 服务层：标准库 http.server，零第三方依赖。

路由：
- GET  /                          聊天页面（聚合前台：模型目录 + 设置面板）
- GET  /api/health                健康检查
- GET  /api/providers             全部 provider 状态 + 免费模型目录（不含 key）
- POST /api/chat                  {"message","provider","model"} -> 回复
                                  （含实际 provider/model、attempts、fallback）
- GET  /api/settings/providers    设置面板数据（不含 key，只回 configured/来源）
- POST /api/settings/key          {"provider","key","extra"?,"model"?} 保存 key
- POST /api/settings/clear        {"provider"} 清除网页保存的 key
- DELETE /api/settings/key        {"provider"} 同上
- POST /api/settings/test         {"provider","model"?} 最小请求测连通性
- GET/POST /api/settings/persona   读取/保存「光枢」人设（名字/主人/风格）
- GET  /logo.png|/favicon.png     品牌标志
- GET  /api/brand                 品牌信息（光枢 Agent）
- GET  /api/catalog               模型目录（含自动发现）+ 更新日志
- POST /api/catalog/refresh       刷新目录：发现新免费模型/下线/自动更换（本机）
- GET  /api/updates               动态自动更新状态/来源/最近发现
- POST /api/updates/check         立即检查动态并自动接入新免费模型（本机）
- POST /api/updates/settings      开关自动更新/检查间隔（本机）
- GET  /api/code/languages|projects  代码工作台：语言与项目
- POST /api/code/develop          {language,requirement,project} 生成+运行+修复（本机）
- POST /api/code/run              {project,file,language} 运行文件（本机）
- POST /api/code/file             {project,file,content?} 读/存文件（本机）
- GET  /api/history|notes|todos|tools

安全：/api/settings/* 只允许本机（loopback）访问——它能写入 API key，
服务默认只监听 127.0.0.1，请不要把服务暴露到公网。
"""
from __future__ import annotations

import ipaddress
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from .agent import Agent
from .brand import BRAND
from .providers import CATEGORIES, MODEL_GROUPS, PROVIDERS, GatewayError, model_catalog

WEB_DIR = Path(__file__).resolve().parent / "web"
MAX_BODY_BYTES = 64 * 1024


def handle_chat_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    """处理 /api/chat 的 JSON 载荷，返回 (状态码, 响应字典)。可独立测试。"""
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return 400, {"error": "缺少 message 字段，或 message 为空"}
    provider = payload.get("provider")
    if provider is not None and not isinstance(provider, str):
        return 400, {"error": "provider 字段必须是字符串"}
    model = payload.get("model")
    if model is not None and not isinstance(model, str):
        return 400, {"error": "model 字段必须是字符串"}
    try:
        result = agent.handle_message(message, provider=provider, model=model)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    except Exception as exc:  # 兜底：给前端一个明确的错误，而不是断开连接
        return 500, {"error": f"内部错误：{exc}"}
    return 200, result


def _settings_provider(payload: object) -> tuple[str | None, tuple[int, dict] | None]:
    if not isinstance(payload, dict):
        return None, (400, {"error": "请求体必须是 JSON 对象"})
    provider = payload.get("provider")
    if not isinstance(provider, str) or not provider.strip():
        return None, (400, {"error": "缺少 provider 字段"})
    return provider.strip().lower(), None


def handle_settings_key_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    """保存网页粘贴的 key。响应绝不回传 key 明文。"""
    provider, error = _settings_provider(payload)
    if error:
        return error
    key = payload.get("key")  # type: ignore[union-attr]
    if not isinstance(key, str) or not key.strip():
        return 400, {"error": "缺少 key 字段，或 key 为空"}
    extra = payload.get("extra")  # type: ignore[union-attr]
    if extra is not None and not isinstance(extra, dict):
        return 400, {"error": "extra 字段必须是对象"}
    model = payload.get("model")  # type: ignore[union-attr]
    if model is not None and not isinstance(model, str):
        return 400, {"error": "model 字段必须是字符串"}
    try:
        item = agent.gateway.save_key(provider, key, extra=extra, model=model)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    except GatewayError as exc:
        return 501, {"error": str(exc)}
    return 200, {"ok": True, "provider": item,
                 "configured_count": agent.gateway.configured_count}


def handle_settings_clear_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    provider, error = _settings_provider(payload)
    if error:
        return error
    try:
        item = agent.gateway.clear_key(provider)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    except GatewayError as exc:
        return 501, {"error": str(exc)}
    return 200, {"ok": True, "provider": item,
                 "configured_count": agent.gateway.configured_count}


def handle_settings_test_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    provider, error = _settings_provider(payload)
    if error:
        return error
    model = payload.get("model")  # type: ignore[union-attr]
    if model is not None and not isinstance(model, str):
        return 400, {"error": "model 字段必须是字符串"}
    try:
        result = agent.gateway.test_provider(provider, model=model)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, result


def handle_settings_persona_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    """保存人设（名字/主人/风格/行为准则），保存后立即生效。"""
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    store = getattr(agent.gateway, "settings_store", None)
    if store is None:
        return 501, {"error": "本地设置存储未启用（服务需通过 python3 app.py 启动）"}
    try:
        store.save_persona(payload)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, {"ok": True, "persona": agent.persona}


def handle_catalog_refresh_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    """刷新免费模型目录：已配置的家调 /models 发现新模型并自动更换首选。"""
    return 200, agent.catalog.refresh_all(agent.gateway)


def handle_updates_check_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    """立即检查动态：公开追踪源 + 已配置渠道，新免费模型自动接入。"""
    return 200, agent.updates.check_now(agent.gateway)


def handle_updates_settings_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    try:
        settings = agent.updates.save_settings(payload)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, {"ok": True, "settings": settings}


def handle_code_develop_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    try:
        result = agent.codebench.develop(
            str(payload.get("language") or ""),
            str(payload.get("requirement") or ""),
            str(payload.get("project") or "我的项目"))
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, result


def handle_code_run_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    try:
        result = agent.codebench.run(
            str(payload.get("project") or "我的项目"),
            str(payload.get("file") or ""),
            str(payload.get("language") or ""))
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, result


def handle_code_file_payload(agent: Agent, payload: object) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "请求体必须是 JSON 对象"}
    project = str(payload.get("project") or "我的项目")
    filename = str(payload.get("file") or "")
    try:
        if isinstance(payload.get("content"), str):
            return 200, agent.codebench.save_file(
                project, filename, payload["content"])
        return 200, {"project": project, "file": filename,
                     "content": agent.codebench.read_file(project, filename)}
    except ValueError as exc:
        return 400, {"error": str(exc)}


def make_handler(agent: Agent) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = f"XinyangAgent/{__version__}"

        # ---------- 工具方法 ----------
        def _send_json(self, status: int, data: dict) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> object | None:
            """读 JSON 请求体；失败时已发送 400 并返回 None。"""
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"error": "请求体为空或过大"})
                return None
            raw = self.rfile.read(length)
            try:
                return json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(400, {"error": "请求体不是合法的 UTF-8 JSON"})
                return None

        def _is_loopback(self) -> bool:
            try:
                return ipaddress.ip_address(self.client_address[0]).is_loopback
            except (ValueError, IndexError):
                return False

        def _require_loopback(self) -> bool:
            if self._is_loopback():
                return True
            self._send_json(403, {
                "error": "设置接口只允许本机访问：请在运行服务的电脑上打开页面配置，"
                         "不要把服务暴露到公网",
            })
            return False

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            print(f"[光枢 Agent] {self.address_string()} {format % args}")

        # ---------- 路由 ----------
        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/":
                index = WEB_DIR / "index.html"
                if index.exists():
                    self._send_html(index.read_text(encoding="utf-8"))
                else:
                    self._send_json(500, {"error": "聊天页面文件缺失"})
            elif path in ("/logo.png", "/favicon.png"):
                asset = WEB_DIR / path.lstrip("/")
                body = None
                if asset.exists():
                    body = asset.read_bytes()
                else:
                    # 仓库里以 .b64 文本保存品牌图，克隆后无 png 时解码兜底
                    import base64

                    encoded = WEB_DIR / (path.lstrip("/") + ".b64")
                    if encoded.exists():
                        body = base64.b64decode(encoded.read_text(encoding="ascii"))
                if body is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "max-age=86400")
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self._send_json(404, {"error": "品牌标志文件缺失"})
            elif path == "/api/brand":
                self._send_json(200, {"brand": BRAND, "version": __version__})
            elif path == "/api/updates":
                self._send_json(200, agent.updates.status())
            elif path == "/api/catalog":
                self._send_json(200, {
                    "catalog": agent.catalog.catalog(),
                    **agent.catalog.status(),
                })
            elif path == "/api/code/languages":
                self._send_json(200, {"languages": agent.codebench.languages()})
            elif path == "/api/code/projects":
                self._send_json(200, {"projects": agent.codebench.list_projects()})
            elif path == "/api/health":
                count = agent.gateway.configured_count
                self._send_json(200, {
                    "status": "ok",
                    "name": BRAND["name"],
                    "slogan": BRAND["slogan"],
                    "version": __version__,
                    "llm_configured": count > 0,
                    "providers_configured": count,
                    "total_providers": len(PROVIDERS),
                    "total_models": len(agent.catalog.catalog()),
                    "mode": "gateway" if count > 0 else "mock",
                    "persona": agent.persona,
                })
            elif path == "/api/providers":
                catalog = agent.catalog.catalog()
                self._send_json(200, {
                    "providers": agent.gateway.status_list(),
                    "configured_count": agent.gateway.configured_count,
                    "total_providers": len(PROVIDERS),
                    "order": agent.gateway.order,
                    "default_selection": agent.gateway.default_selection,
                    "groups": list(MODEL_GROUPS),
                    "categories": list(CATEGORIES),
                    "catalog": catalog,
                    "total_models": len(catalog),
                    "persona": agent.persona,
                })
            elif path == "/api/settings/providers":
                if not self._require_loopback():
                    return
                self._send_json(200, {
                    "providers": agent.gateway.settings_status(),
                    "configured_count": agent.gateway.configured_count,
                    "groups": list(MODEL_GROUPS),
                    "categories": list(CATEGORIES),
                    "persona": agent.persona,
                    "note": "Key 只保存在本机 data/config.json，接口不回传明文；"
                            "环境变量里的 Key 优先。仅本地使用，不要暴露公网。",
                })
            elif path == "/api/settings/persona":
                if not self._require_loopback():
                    return
                self._send_json(200, {"persona": agent.persona})
            elif path == "/api/history":
                self._send_json(200, {"messages": agent.memory.recent_messages()})
            elif path == "/api/notes":
                self._send_json(200, {"notes": agent.memory.list_notes()})
            elif path == "/api/todos":
                self._send_json(200, {"todos": agent.memory.list_todos()})
            elif path == "/api/tools":
                self._send_json(200, {"tools": agent.tools.list()})
            else:
                self._send_json(404, {"error": f"未找到路径：{path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            handlers = {
                "/api/chat": handle_chat_payload,
                "/api/settings/key": handle_settings_key_payload,
                "/api/settings/clear": handle_settings_clear_payload,
                "/api/settings/test": handle_settings_test_payload,
                "/api/settings/persona": handle_settings_persona_payload,
                "/api/catalog/refresh": handle_catalog_refresh_payload,
                "/api/updates/check": handle_updates_check_payload,
                "/api/updates/settings": handle_updates_settings_payload,
                "/api/code/develop": handle_code_develop_payload,
                "/api/code/run": handle_code_run_payload,
                "/api/code/file": handle_code_file_payload,
            }
            handler = handlers.get(path)
            if handler is None:
                self._send_json(404, {"error": f"未找到路径：{path}"})
                return
            if path.startswith(("/api/settings/", "/api/catalog/", "/api/code/", "/api/updates/")) \
                    and not self._require_loopback():
                return
            if path in ("/api/catalog/refresh", "/api/updates/check") and not int(
                    self.headers.get("Content-Length") or 0):
                payload = {}
            else:
                payload = self._read_json_body()
                if payload is None:
                    return
            status, data = handler(agent, payload)
            self._send_json(status, data)

        def do_DELETE(self) -> None:
            path = self.path.split("?", 1)[0]
            if path != "/api/settings/key":
                self._send_json(405, {"error": "不支持的方法"})
                return
            if not self._require_loopback():
                return
            payload = self._read_json_body()
            if payload is None:
                return
            status, data = handle_settings_clear_payload(agent, payload)
            self._send_json(status, data)

        def do_PUT(self) -> None:
            self._send_json(405, {"error": "不支持的方法"})

        do_PATCH = do_PUT

    return Handler


def create_server(host: str, port: int, agent: Agent) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(agent))
