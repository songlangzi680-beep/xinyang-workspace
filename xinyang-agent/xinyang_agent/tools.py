"""工具层：注册表 + 内置工具。

每个工具是一个带名字、说明和处理函数的条目。Agent 通过注册表调用工具，
以后接邮箱、日历、定时任务时，只需往注册表里加新工具。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from .memory import Memory

_WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


@dataclass
class Tool:
    name: str
    description: str
    handler: Callable[..., Any]

    def __call__(self, **kwargs: Any) -> Any:
        return self.handler(**kwargs)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        self._tools[tool.name] = tool
        return tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise KeyError(f"未知工具：{name}")
        return self._tools[name]

    def call(self, name: str, **kwargs: Any) -> Any:
        return self.get(name)(**kwargs)

    def list(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description}
            for t in self._tools.values()
        ]

    def __contains__(self, name: str) -> bool:
        return name in self._tools


def create_default_tools(memory: Memory) -> ToolRegistry:
    registry = ToolRegistry()

    def current_time() -> dict:
        now = datetime.now().astimezone()
        return {
            "iso": now.isoformat(timespec="seconds"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "weekday": _WEEKDAYS[now.weekday()],
            "timezone": str(now.tzinfo),
            "text": (
                f"现在是 {now:%Y年%m月%d日} {_WEEKDAYS[now.weekday()]} "
                f"{now:%H:%M:%S}"
            ),
        }

    def save_note(content: str) -> dict:
        note_id = memory.add_note(content)
        return {"id": note_id, "content": content.strip()}

    def list_notes(limit: int = 20) -> list[dict]:
        return memory.list_notes(limit=limit)

    def add_todo(content: str) -> dict:
        todo_id = memory.add_todo(content)
        return {"id": todo_id, "content": content.strip(), "done": False}

    def list_todos(limit: int = 20) -> list[dict]:
        return memory.list_todos(limit=limit)

    registry.register(Tool("current_time", "获取当前日期与时间", current_time))
    registry.register(Tool("save_note", "保存一条笔记", save_note))
    registry.register(Tool("list_notes", "列出已保存的笔记", list_notes))
    registry.register(Tool("add_todo", "添加一条待办事项", add_todo))
    registry.register(Tool("list_todos", "列出未完成的待办事项", list_todos))
    return registry
