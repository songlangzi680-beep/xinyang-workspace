#!/usr/bin/env python3
"""把光枢 Agent 的对话/记忆导出清洗成「光枢大模型」微调训练集。

用法：
    python3 training/export_dataset.py                 # 读 data/xinyang.db
    python3 training/export_dataset.py --db 路径 --out training/data/train.jsonl

输出 JSONL，每行一条对话微调样本（messages 格式，兼容主流 SFT 工具）：
    {"messages": [{"role": "system", ...}, {"role": "user", ...},
                  {"role": "assistant", ...}]}

清洗规则：去空、去重、过滤过短/过长、抹掉疑似 API key 的字符串、
跳过本地 mock 的兜底话术（不拿演示回复训练模型）。只用标准库。
诚实说明：个人对话量通常只有几百条，适合做风格/人设微调；
想让模型明显变聪明，还需要叠加公开中文指令数据集（见 docs/TRAINING.md）。
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYSTEM = ("你是「光枢」，lele 的个人智能体。说话温暖、直接、简洁，"
          "先做事再汇报，记住重要信息，主动跟进。")
_KEY_RE = re.compile(r"\b(?:sk|gsk|xai|AIza)[-_A-Za-z0-9]{12,}\b")
_MOCK_HINTS = ("本地演示模式", "还没配免费大模型", "点右上角「⚙️ 设置」")


def clean(text: str) -> str:
    text = _KEY_RE.sub("***", (text or "").strip())
    return re.sub(r"\n{3,}", "\n\n", text)


def usable(text: str) -> bool:
    return 2 <= len(text) <= 4000 and not any(h in text for h in _MOCK_HINTS)


def export(db_path: Path) -> list[dict]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    samples: list[dict] = []
    seen: set[tuple[str, str]] = set()
    try:
        rows = conn.execute(
            "SELECT role, content FROM messages ORDER BY id").fetchall()
    except sqlite3.Error:
        rows = []
    pending_user: str | None = None
    for row in rows:
        text = clean(row["content"])
        if row["role"] == "user" and usable(text):
            pending_user = text
        elif row["role"] == "assistant" and pending_user and usable(text):
            key = (pending_user, text)
            if key not in seen:
                seen.add(key)
                samples.append({"messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": pending_user},
                    {"role": "assistant", "content": text},
                ]})
            pending_user = None
    # 长期记忆 → 问答样本（让模型记住 lele 的事）
    try:
        memories = conn.execute("SELECT content FROM memories").fetchall()
    except sqlite3.Error:
        memories = []
    for row in memories:
        text = clean(row["content"])
        if usable(text):
            samples.append({"messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": "你记得关于我的什么事？"},
                {"role": "assistant", "content": f"我记得：{text}"},
            ]})
    conn.close()
    return samples


def main() -> None:
    parser = argparse.ArgumentParser(description="导出光枢大模型训练集")
    parser.add_argument("--db", default=str(ROOT / "data" / "xinyang.db"))
    parser.add_argument("--out", default=str(
        ROOT / "training" / "data" / "train.jsonl"))
    args = parser.parse_args()
    samples = export(Path(args.db))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(s, ensure_ascii=False)
                             for s in samples) + ("\n" if samples else ""),
                   encoding="utf-8")
    print(f"已导出 {len(samples)} 条训练样本 → {out}")
    if len(samples) < 100:
        print("提示：样本偏少，建议叠加公开中文指令数据集，见 docs/TRAINING.md")


if __name__ == "__main__":
    main()
