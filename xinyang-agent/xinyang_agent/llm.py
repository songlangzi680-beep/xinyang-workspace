"""LLM 适配层：OpenAI-compatible Chat Completions API。

通过环境变量配置（见 config.py）：
- XINYANG_LLM_API_KEY
- XINYANG_LLM_BASE_URL（默认 https://api.openai.com/v1）
- XINYANG_LLM_MODEL

未配置 API key 时 is_configured 为 False，Agent 会改用本地 mock 回复，
这样没有密钥也能把整套系统跑起来演示。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, api_key: str = "", base_url: str = "", model: str = "",
                 timeout: float = 60.0):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = (model or "gpt-4o-mini").strip()
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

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
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise LLMError(f"LLM 接口返回 {exc.code}：{detail}") from exc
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
