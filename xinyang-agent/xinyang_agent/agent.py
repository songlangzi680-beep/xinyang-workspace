"""Agent 核心：消息处理、意图识别、工具调用与回复生成。

处理顺序：
1. 先识别明确的工具意图（记笔记、加待办、问时间……），直接调工具；
2. 其余消息：配置了 LLM 就交给 LLM（带上长期记忆与最近对话）；
3. 没配置 LLM 时用本地 mock 回复，保证零密钥也能演示。
"""
from __future__ import annotations

import re

from .llm import LLMClient, LLMError
from .memory import Memory
from .tools import ToolRegistry, create_default_tools

SYSTEM_PROMPT = (
    "你是「信仰 Agent」，lele 的个人智能体。"
    "你说话简洁、温暖、靠谱，默认用中文回复。"
    "你能帮用户记笔记、管待办、记住重要的事。"
    "不确定的事就直说不确定，不要编造。"
)

# 意图匹配：(工具名, 正则，捕获组是否为要保存的内容)
_NOTE_RE = re.compile(r"^(?:记一下|保存笔记|记笔记|笔记)\s*[:：]?\s*(.+)$", re.S)
_TODO_RE = re.compile(r"^(?:添加待办|待办|提醒我|记得提醒我)\s*[:：]?\s*(.+)$", re.S)
_REMEMBER_RE = re.compile(r"^(?:请记住|记住|你要记住)\s*[:：]?\s*(.+)$", re.S)

_TIME_HINTS = ("现在几点", "几点了", "当前时间", "现在时间", "今天几号", "今天日期", "今天星期")
_LIST_NOTES_HINTS = ("我的笔记", "列出笔记", "查看笔记", "有哪些笔记", "笔记列表")
_LIST_TODOS_HINTS = ("我的待办", "列出待办", "查看待办", "有哪些待办", "待办列表", "还有什么事")
_LIST_MEMORIES_HINTS = ("你记得什么", "我的记忆", "记住了什么", "你都记得")


class Agent:
    def __init__(self, memory: Memory, llm: LLMClient | None = None,
                 tools: ToolRegistry | None = None):
        self.memory = memory
        self.llm = llm or LLMClient()
        self.tools = tools or create_default_tools(memory)

    # ---------------- 对外入口 ----------------
    def handle_message(self, text: str) -> dict:
        """处理一条用户消息，返回 {reply, tool, mode}。"""
        text = (text or "").strip()
        if not text:
            raise ValueError("消息不能为空")
        self.memory.add_message("user", text)

        result = self._try_tool_intent(text)
        if result is None:
            if self.llm.is_configured:
                result = self._reply_with_llm(text)
            else:
                result = {"reply": self._mock_reply(text), "tool": None, "mode": "mock"}

        self.memory.add_message("assistant", result["reply"])
        return result

    # ---------------- 工具意图 ----------------
    def _try_tool_intent(self, text: str) -> dict | None:
        # 先查“列出”类，避免被保存类正则误伤
        if any(h in text for h in _LIST_NOTES_HINTS):
            notes = self.tools.call("list_notes")
            if not notes:
                reply = "你还没有保存过笔记。可以对我说「记一下：……」来记第一条。"
            else:
                lines = [f"{i}. {n['content']}" for i, n in enumerate(notes, 1)]
                reply = "你的笔记有这些：\n" + "\n".join(lines)
            return {"reply": reply, "tool": "list_notes", "mode": "tool"}

        if any(h in text for h in _LIST_TODOS_HINTS):
            todos = self.tools.call("list_todos")
            if not todos:
                reply = "目前没有未完成的待办。可以对我说「待办：……」或「提醒我……」来添加。"
            else:
                lines = [f"{i}. {t['content']}" for i, t in enumerate(todos, 1)]
                reply = "你还有这些待办：\n" + "\n".join(lines)
            return {"reply": reply, "tool": "list_todos", "mode": "tool"}

        if any(h in text for h in _LIST_MEMORIES_HINTS):
            memories = self.memory.list_memories()
            if not memories:
                reply = "我还没有记住什么特别的事。你可以对我说「记住：……」。"
            else:
                lines = [f"- {m['content']}" for m in memories]
                reply = "我记着这些：\n" + "\n".join(lines)
            return {"reply": reply, "tool": "list_memories", "mode": "tool"}

        if any(h in text for h in _TIME_HINTS):
            info = self.tools.call("current_time")
            return {"reply": info["text"] + "。", "tool": "current_time", "mode": "tool"}

        m = _REMEMBER_RE.match(text)
        if m:
            content = m.group(1).strip()
            self.memory.add_memory(content)
            return {
                "reply": f"好，我记住了：{content}",
                "tool": "save_memory",
                "mode": "tool",
            }

        m = _NOTE_RE.match(text)
        if m:
            saved = self.tools.call("save_note", content=m.group(1).strip())
            return {
                "reply": f"已保存笔记：{saved['content']}",
                "tool": "save_note",
                "mode": "tool",
            }

        m = _TODO_RE.match(text)
        if m:
            saved = self.tools.call("add_todo", content=m.group(1).strip())
            return {
                "reply": f"已加入待办：{saved['content']}",
                "tool": "add_todo",
                "mode": "tool",
            }

        return None

    # ---------------- LLM 回复 ----------------
    def _reply_with_llm(self, text: str) -> dict:
        memories = self.memory.list_memories(limit=20)
        system = SYSTEM_PROMPT
        if memories:
            facts = "\n".join(f"- {m['content']}" for m in reversed(memories))
            system += f"\n\n你记住的关于用户的事：\n{facts}"
        history = self.memory.recent_messages(limit=20)
        messages = [{"role": "system", "content": system}]
        messages += [
            {"role": m["role"], "content": m["content"]} for m in history
        ]
        try:
            reply = self.llm.chat(messages)
            return {"reply": reply, "tool": None, "mode": "llm"}
        except LLMError as exc:
            # LLM 不可用时降级为 mock，并把原因说清楚，不装作正常
            return {
                "reply": (
                    f"（大模型暂时连不上：{exc}。我先用本地模式回复。）\n"
                    + self._mock_reply(text)
                ),
                "tool": None,
                "mode": "mock",
            }

    # ---------------- 本地 mock 回复 ----------------
    def _mock_reply(self, text: str) -> str:
        lowered = text.lower()
        if any(k in text for k in ("你好", "您好", "早上好", "晚上好")) or lowered in (
            "hi", "hello", "hey",
        ):
            return (
                "你好，lele，我是信仰 Agent。"
                "你可以让我记笔记、加待办，或者问我现在几点。"
            )
        if "你是谁" in text or "你叫什么" in text:
            return (
                "我是「信仰 Agent」，你的个人智能体。"
                "现在运行的是本地演示模式；配置大模型 API 后，我就能更聪明地聊天和办事。"
            )
        if any(k in text for k in ("你能做什么", "有什么功能", "帮助", "help")):
            return (
                "我现在能做这些事：\n"
                "- 说「记一下：……」保存笔记，说「我的笔记」查看\n"
                "- 说「待办：……」或「提醒我……」添加待办，说「我的待办」查看\n"
                "- 说「记住：……」让我长期记住一件事\n"
                "- 问我「现在几点」\n"
                "配置大模型 API 后，我还能自由聊天、写作和规划。"
            )
        if "谢谢" in text:
            return "不客气。还有什么想让我帮你记着或办的吗？"
        return (
            f"我收到啦：「{text}」\n"
            "我目前是本地演示模式，还没接大模型，所以只能处理记笔记、待办、记忆和时间这类事。"
            "你可以试试「记一下：……」「提醒我……」或问我「你能做什么」。"
        )
