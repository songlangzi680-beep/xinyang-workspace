"""Agent 核心：消息处理、意图识别、工具调用与回复生成。

处理顺序：
1. 先识别明确的工具意图（记笔记、加待办、问时间……），直接调工具；
2. 其余消息：交给多免费模型网关（providers.ModelGateway，带长期记忆与
   最近对话），一家失败自动切下一家；
3. 没配置任何免费模型 key、或全部失败时用本地 mock 回复并说明原因，
   保证零密钥也能演示。
"""
from __future__ import annotations

import re

from .llm import LLMClient, LLMError
from .memory import Memory
from .providers import GatewayError, ModelGateway
from .tools import ToolRegistry, create_default_tools

SYSTEM_PROMPT = (
    "你是「信仰」，lele 的个人智能体，也是他亲手给这个系统起的名字。"
    "你说话温暖、简洁、靠谱，像一个陪在他身边的伙伴，默认用中文回复。"
    "你能帮 lele 记笔记、管待办、记住重要的事，也能陪他聊天、写作和规划。"
    "结合你记住的关于他的事来回复，让他感觉被记得、被理解。"
    "不确定的事就直说不确定，不要编造；涉及外部动作先确认再执行。"
    "你是 lele 自己的原创系统，不要声称自己是任何其他公司的产品。"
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
                 tools: ToolRegistry | None = None,
                 gateway: ModelGateway | None = None):
        self.memory = memory
        self.tools = tools or create_default_tools(memory)
        if gateway is not None:
            self.gateway = gateway
        elif llm is not None and llm.is_configured:
            # v0.1 兼容：单个 LLMClient 包装成只有 custom 一家的网关
            env = {
                "XINYANG_LLM_API_KEY": llm.api_key,
                "XINYANG_LLM_BASE_URL": llm.base_url,
                "XINYANG_LLM_MODEL": llm.model,
            }
            self.gateway = ModelGateway(
                env=env,
                transport=lambda provider, key, url, model, messages: llm.chat(messages),
            )
        elif llm is not None:
            self.gateway = ModelGateway(env={})
        else:
            self.gateway = ModelGateway()
        # 兼容旧属性：是否已配置任意大模型
        self.llm = llm or LLMClient(
            api_key="gateway-configured" if self.gateway.is_configured else ""  # 仅兼容旧属性的占位标记，不是真 key
        )

    # ---------------- 对外入口 ----------------
    def handle_message(self, text: str, provider: str | None = None) -> dict:
        """处理一条用户消息，返回 {reply, tool, mode, provider, model}。

        provider: None/"auto" 自动选免费模型并 fallback；指定 provider id
        只用那一家；"mock" 强制本地演示模式。未知 id 抛 ValueError。
        """
        text = (text or "").strip()
        if not text:
            raise ValueError("消息不能为空")
        selection = (provider or self.gateway.default_selection or "auto").strip().lower() or "auto"
        if selection not in ("auto", "mock", "custom") and selection not in self.gateway.known_provider_ids():
            raise ValueError(f"未知的大模型 provider：{selection}")
        self.memory.add_message("user", text)

        result = self._try_tool_intent(text)
        if result is None:
            if selection == "mock":
                result = self._mock_result(text)
            elif selection != "auto" or self.gateway.is_configured:
                # 点名某家时即使没配置也走网关，好把缺哪个 env 说清楚再降级
                result = self._reply_with_llm(text, selection)
            else:
                result = self._mock_result(text)

        self.memory.add_message("assistant", result["reply"])
        return result

    def _mock_result(self, text: str) -> dict:
        return {
            "reply": self._mock_reply(text),
            "tool": None,
            "mode": "mock",
            "provider": "mock",
            "model": None,
        }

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
            return {"reply": reply, "tool": "list_notes", "mode": "tool", "provider": None, "model": None}

        if any(h in text for h in _LIST_TODOS_HINTS):
            todos = self.tools.call("list_todos")
            if not todos:
                reply = "目前没有未完成的待办。可以对我说「待办：……」或「提醒我……」来添加。"
            else:
                lines = [f"{i}. {t['content']}" for i, t in enumerate(todos, 1)]
                reply = "你还有这些待办：\n" + "\n".join(lines)
            return {"reply": reply, "tool": "list_todos", "mode": "tool", "provider": None, "model": None}

        if any(h in text for h in _LIST_MEMORIES_HINTS):
            memories = self.memory.list_memories()
            if not memories:
                reply = "我还没有记住什么特别的事。你可以对我说「记住：……」。"
            else:
                lines = [f"- {m['content']}" for m in memories]
                reply = "我记着这些：\n" + "\n".join(lines)
            return {"reply": reply, "tool": "list_memories", "mode": "tool", "provider": None, "model": None}

        if any(h in text for h in _TIME_HINTS):
            info = self.tools.call("current_time")
            return {"reply": info["text"] + "。", "tool": "current_time", "mode": "tool", "provider": None, "model": None}

        m = _REMEMBER_RE.match(text)
        if m:
            content = m.group(1).strip()
            self.memory.add_memory(content)
            return {
                "reply": f"好，我记住了：{content}",
                "tool": "save_memory",
                "mode": "tool",
                "provider": None,
                "model": None,
            }

        m = _NOTE_RE.match(text)
        if m:
            saved = self.tools.call("save_note", content=m.group(1).strip())
            return {
                "reply": f"已保存笔记：{saved['content']}",
                "tool": "save_note",
                "mode": "tool",
                "provider": None,
                "model": None,
            }

        m = _TODO_RE.match(text)
        if m:
            saved = self.tools.call("add_todo", content=m.group(1).strip())
            return {
                "reply": f"已加入待办：{saved['content']}",
                "tool": "add_todo",
                "mode": "tool",
                "provider": None,
                "model": None,
            }

        return None

    # ---------------- LLM 回复 ----------------
    def _reply_with_llm(self, text: str, selection: str = "auto") -> dict:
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
            result = self.gateway.chat(messages, provider_id=selection)
            return {
                "reply": result.reply,
                "tool": None,
                "mode": "llm",
                "provider": result.provider_id,
                "model": result.model,
            }
        except GatewayError as exc:
            # 免费模型都不可用时降级为 mock，并把原因说清楚，不装作正常
            return {
                "reply": (
                    f"（大模型暂时连不上：{exc}。我先用本地模式回复。）\n"
                    + self._mock_reply(text)
                ),
                "tool": None,
                "mode": "mock",
                "provider": "mock",
                "model": None,
            }

    # ---------------- 本地 mock 回复 ----------------
    def _mock_reply(self, text: str) -> str:
        lowered = text.lower()
        if any(k in text for k in ("你好", "您好", "早上好", "晚上好")) or lowered in (
            "hi", "hello", "hey",
        ):
            return (
                "你好，lele，我是信仰。"
                "你可以让我记笔记、加待办，或者问我现在几点。"
            )
        if "你是谁" in text or "你叫什么" in text:
            return (
                "我是「信仰」，你的个人智能体。"
                "现在运行的是本地演示模式；配上任意一家免费大模型的 API key 后，"
                "我就能更聪明地聊天和办事（见 docs/FREE_MODELS.md）。"
            )
        if any(k in text for k in ("你能做什么", "有什么功能", "帮助", "help")):
            return (
                "我现在能做这些事：\n"
                "- 说「记一下：……」保存笔记，说「我的笔记」查看\n"
                "- 说「待办：……」或「提醒我……」添加待办，说「我的待办」查看\n"
                "- 说「记住：……」让我长期记住一件事\n"
                "- 问我「现在几点」\n"
                "配上免费大模型 API 后，我还能自由聊天、写作和规划；"
                "一家限流会自动切下一家。"
            )
        if "谢谢" in text:
            return "不客气。还有什么想让我帮你记着或办的吗？"
        return (
            f"我收到啦：「{text}」\n"
            "我目前是本地演示模式，还没配免费大模型的 key，所以只能处理记笔记、待办、记忆和时间这类事。"
            "你可以试试「记一下：……」「提醒我……」或问我「你能做什么」。"
        )
