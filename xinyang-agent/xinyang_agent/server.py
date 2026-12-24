"""Web 服务层：标准库 http.server，零第三方依赖。

路由：
- GET  /            聊天页面
- GET  /api/health  健康检查
- POST /api/chat    {\"message\": \"...\"} -> {\"reply\": ..., \"tool\": ..., \"mode\": ...}
- GET  /api/history 最近对话
- GET  /api/notes   笔记列表
- GET  /api/todos   待办列表
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from .agent import Agent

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
    try:
        result = agent.handle_message(message, provider=provider)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    except Exception as exc:  # 兜底：给前端一个明确的错误，而不是断开连接
        return 500, {"error": f"内部错误：{exc}"}
    return 200, result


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

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            print(f"[信仰 Agent] {self.address_string()} {format % args}")

        # ---------- 路由 ----------
        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/":
                index = WEB_DIR / "index.html"
                if index.exists():
                    self._send_html(index.read_text(encoding="utf-8"))
                else:
                    self._send_json(500, {"error": "聊天页面文件缺失"})
            elif path == "/api/health":
                count = agent.gateway.configured_count
                self._send_json(200, {
                    "status": "ok",
                    "name": "信仰 Agent",
                    "version": __version__,
                    "llm_configured": count > 0,
                    "providers_configured": count,
                    "mode": "gateway" if count > 0 else "mock",
                })
            elif path == "/api/providers":
                self._send_json(200, {
                    "providers": agent.gateway.status_list(),
                    "configured_count": agent.gateway.configured_count,
                    "order": agent.gateway.order,
                    "default_selection": agent.gateway.default_selection,
                })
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
            if path != "/api/chat":
                self._send_json(404, {"error": f"未找到路径：{path}"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"error": "请求体为空或过大"})
                return
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(400, {"error": "请求体不是合法的 UTF-8 JSON"})
                return
            status, data = handle_chat_payload(agent, payload)
            self._send_json(status, data)

        def do_PUT(self) -> None:
            self._send_json(405, {"error": "不支持的方法"})

        do_DELETE = do_PUT
        do_PATCH = do_PUT

    return Handler


def create_server(host: str, port: int, agent: Agent) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(agent))
