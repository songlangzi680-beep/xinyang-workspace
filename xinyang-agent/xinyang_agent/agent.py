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

from .catalog import ModelCatalog
from .codebench import CodeBench
from .llm import LLMClient, LLMError
from .memory import Memory
from .persona import build_system_prompt, merge_persona
from .providers import GatewayError, ModelGateway
from .tools import ToolRegistry, create_default_tools
from .updates import DynamicUpdates

# 系统提示词由 persona.py 的「光枢」人设生成；用户在设置里改人设后
# 每次调用现生成、立即生效。此常量是默认人设版，兼容旧引用。
SYSTEM_PROMPT = build_system_prompt()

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
                 gateway: ModelGateway | None = None,
                 catalog: ModelCatalog | None = None,
                 codebench: CodeBench | None = None,
                 updates: DynamicUpdates | None = None):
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
        # v0.4：模型目录自动更新 + 自主研发代码工作台
        self.catalog = catalog or ModelCatalog()
        if self.gateway.catalog is None:
            self.gateway.catalog = self.catalog
        self.codebench = codebench or CodeBench(gateway=self.gateway)
        # v0.8：动态自动接入更新（公开追踪源 + 已配置渠道官方列表）
        self.updates = updates or DynamicUpdates(
            self.catalog,
            settings_store=getattr(self.gateway, "settings_store", None))
        # 兼容旧属性：是否已配置任意大模型
        self.llm = llm or LLMClient(
            api_key="gateway-configured" if self.gateway.is_configured else ""  # 仅兼容旧属性的占位标记，不是真 key
        )

    @property
    def persona(self) -> dict:
        """当前生效的人设：默认「光枢」+ 本地设置覆盖（现读，保存即生效）。"""
        store = getattr(self.gateway, "settings_store", None)
        saved = store.get_persona() if store is not None else {}
        return merge_persona(saved)

    # ---------------- 对外入口 ----------------
    def handle_message(self, text: str, provider: str | None = None,
                       model: str | None = None) -> dict:
        """处理一条用户消息，返回 {reply, tool, mode, provider, provider_name,
        model, attempts, fallback}。

        provider: None/"auto" 自动选免费模型并 fallback；指定 provider id
        只用那一家；"mock" 强制本地演示模式。未知 id 抛 ValueError。
        model: 前台模型目录里点选的具体模型（与 provider 一起用）。
        attempts 记录自动切换时失败过的尝试，fallback 表示发生过切换。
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
                result = self._reply_with_llm(text, selection, model)
            else:
                result = self._mock_result(text)

        result.setdefault("provider_name", None)
        result.setdefault("attempts", [])
        result.setdefault("fallback", bool(result["attempts"]))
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
    def _reply_with_llm(self, text: str, selection: str = "auto",
                        model: str | None = None) -> dict:
        memories = self.memory.list_memories(limit=20)
        system = build_system_prompt(
            self.persona,
            memories=[m["content"] for m in reversed(memories)] or None,
        )
        history = self.memory.recent_messages(limit=20)
        messages = [{"role": "system", "content": system}]
        messages += [
            {"role": m["role"], "content": m["content"]} for m in history
        ]
        try:
            result = self.gateway.chat(messages, provider_id=selection, model=model)
            return {
                "reply": result.reply,
                "tool": None,
                "mode": "llm",
                "provider": result.provider_id,
                "provider_name": result.provider_name,
                "model": result.model,
                "attempts": result.attempts,
                "fallback": result.fallback,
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
                "provider_name": "本地演示",
                "model": None,
                "attempts": exc.attempts,
                "fallback": bool(exc.attempts),
            }

    # ---------------- 本地 mock 回复 ----------------
    def _mock_reply(self, text: str) -> str:
        lowered = text.lower()
        if any(k in text for k in ("你好", "您好", "早上好", "晚上好")) or lowered in (
            "hi", "hello", "hey",
        ):
            persona = self.persona
            return (
                f"你好，{persona['owner']}，我是{persona['name']}。"
                "你可以让我记笔记、加待办，或者问我现在几点。"
            )
        if "你是谁" in text or "你叫什么" in text:
            persona = self.persona
            return (
                f"我是「{persona['name']}」，{persona['owner']} 的个人智能体。"
                "现在运行的是本地演示模式；点右上角「⚙️ 设置」，免费领一个智谱 Key 粘贴进来后，"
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
            "点右上角「⚙️ 设置」，免费领一个智谱 Key 粘贴进来就能真聊天。"
            "你可以试试「记一下：……」「提醒我……」或问我「你能做什么」。"
        )
