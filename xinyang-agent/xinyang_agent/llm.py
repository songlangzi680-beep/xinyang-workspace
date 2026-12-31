"""LLM 适配层：OpenAI-compatible Chat Completions API。

v0.2 起多家免费模型由 providers.py 的 ModelGateway 统一调度，
本模块只负责单次 OpenAI-compatible 调用（网关的传输层）。
v0.1 的 XINYANG_LLM_* 自定义配置仍兼容，作为 custom provider 接入网关。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    """LLM 调用失败。status 为 HTTP 状态码（网络/超时等为 None），
    网关据此判断是否冷却熔断（如 429 限流）。"""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class LLMClient:
    def __init__(self, api_key: str = "", base_url: str = "", model: str = "",
                 timeout: float = 60.0, allow_anonymous: bool = False,
                 auth_header: str = "Authorization"):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = (model or "gpt-4o-mini").strip()
        self.timeout = timeout
        self.allow_anonymous = allow_anonymous  # 匿名免费端点（如 OVH）：不发真实 key
        self.auth_header = auth_header or "Authorization"  # dots 等用 api-key 原样

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key) or self.allow_anonymous

    def chat(self, messages: list[dict]) -> str:
        """发送一轮对话，返回助手文本。失败时抛 LLMError。"""
        if not self.is_configured:
            raise LLMError("尚未配置 XINYANG_LLM_API_KEY")
        payload = json.dumps(
            {"model": self.model, "messages": messages}, ensure_ascii=False
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                **({} if self.allow_anonymous and self.api_key in ("", "anonymous")
                   else {self.auth_header: (f"Bearer {self.api_key}"
                         if self.auth_header == "Authorization"
                         else self.api_key)}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise LLMError(
                f"LLM 接口返回 {exc.code}：{detail}", status=exc.code
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"无法连接 LLM 接口：{exc}") from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise LLMError("LLM 接口返回了无法解析的内容") from exc
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("LLM 接口返回格式不符合预期") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMError("LLM 返回了空回复")
        return content.strip()
