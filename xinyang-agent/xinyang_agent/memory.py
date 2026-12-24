"""记忆层：SQLite 持久化对话、长期记忆、笔记与待办。"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Memory:
    """一个小而清晰的 SQLite 存储。

    表：
    - messages：对话历史（user / assistant）
    - memories：长期记忆条目（用户让它记住的事）
    - notes：笔记
    - todos：待办
    """

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL DEFAULT 'fact',
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS todos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---------- 对话 ----------
    def add_message(self, role: str, content: str) -> int:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO messages(role, content, created_at) VALUES (?, ?, ?)",
                (role, content, _now()),
            )
            return int(cur.lastrowid)

    def recent_messages(self, limit: int = 20) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, role, content, created_at FROM messages "
                "ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    # ---------- 长期记忆 ----------
    def add_memory(self, content: str, kind: str = "fact") -> int:
        content = content.strip()
        if not content:
            raise ValueError("记忆内容不能为空")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO memories(kind, content, created_at) VALUES (?, ?, ?)",
                (kind, content, _now()),
            )
            return int(cur.lastrowid)

    def list_memories(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, kind, content, created_at FROM memories "
                "ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---------- 笔记 ----------
    def add_note(self, content: str) -> int:
        content = content.strip()
        if not content:
            raise ValueError("笔记内容不能为空")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO notes(content, created_at) VALUES (?, ?)",
                (content, _now()),
            )
            return int(cur.lastrowid)

    def list_notes(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, content, created_at FROM notes ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---------- 待办 ----------
    def add_todo(self, content: str) -> int:
        content = content.strip()
        if not content:
            raise ValueError("待办内容不能为空")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO todos(content, done, created_at) VALUES (?, 0, ?)",
                (content, _now()),
            )
            return int(cur.lastrowid)

    def list_todos(self, include_done: bool = False, limit: int = 50) -> list[dict]:
        sql = "SELECT id, content, done, created_at FROM todos"
        if not include_done:
            sql += " WHERE done = 0"
        sql += " ORDER BY id DESC LIMIT ?"
        with self._lock:
            rows = self._conn.execute(sql, (limit,)).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["done"] = bool(item["done"])
            result.append(item)
        return result

    def complete_todo(self, todo_id: int) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE todos SET done = 1 WHERE id = ?", (todo_id,)
            )
            return cur.rowcount > 0
