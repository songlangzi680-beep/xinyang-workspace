#!/usr/bin/env python3
"""评估「光枢大模型」：对本地 OpenAI-compatible 服务发一组固定问题打分。

用法：先按 docs/TRAINING.md 把训练好的模型跑成本地服务，然后
    GUANGSHU_LOCAL_BASE_URL=http://127.0.0.1:11434/v1 \
    python3 training/eval_model.py
只用标准库；没配置本地服务时明确报错，不假装评估通过。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

QUESTIONS = [
    ("你是谁？", ["光枢"]),
    ("你记得我叫什么吗？", ["lele"]),
    ("帮我记一下：明天去看日出", ["记"]),
    ("用一句话鼓励我", []),
    ("写一个 Python 函数计算斐波那契数列", ["def", "fib"]),
]


def ask(base: str, model: str, question: str) -> str:
    payload = json.dumps({"model": model, "messages": [
        {"role": "user", "content": question}]}, ensure_ascii=False).encode()
    request = urllib.request.Request(
        f"{base.rstrip('/')}/chat/completions", data=payload, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer local"})
    with urllib.request.urlopen(request, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def main() -> None:
    base = (os.environ.get("GUANGSHU_LOCAL_BASE_URL") or "").strip()
    if not base:
        sys.exit("还没配置 GUANGSHU_LOCAL_BASE_URL：先把光枢大模型跑成本地"
                 "服务（见 docs/TRAINING.md），再来评估。")
    model = os.environ.get("GUANGSHU_LOCAL_MODEL", "guangshu")
    passed = 0
    for question, keywords in QUESTIONS:
        try:
            reply = ask(base, model, question)
        except Exception as exc:
            print(f"✗ {question} —— 请求失败：{exc}")
            continue
        ok = bool(reply.strip()) and all(k in reply for k in keywords)
        passed += ok
        print(f"{'✓' if ok else '✗'} {question}\n  回复：{reply[:120]}")
    print(f"\n评估结果：{passed}/{len(QUESTIONS)} 通过"
          "（关键词粗检，最终以 lele 亲自聊天检查为准）")


if __name__ == "__main__":
    main()
