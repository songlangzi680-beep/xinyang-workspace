"""网页内一键配置的本地存储：用户在前台粘贴的 API key 存到本地文件。

安全约定（v0.3）：
- 配置文件默认 ``data/config.json``，``data/`` 已被 .gitignore 忽略，
  绝不进仓库；写入时权限尽量收紧为 0600（仅本人可读写）。
- 接口层只回传 ``configured`` 布尔与来源（env/file），绝不回传 key 明文。
- 环境变量里的 key 优先于本文件（见 providers.ModelGateway.effective_env），
  这样高级用户用 env 管理时，网页保存不会悄悄覆盖。
- 本文件只适合本地单人使用；服务不要暴露到公网（见 README 安全说明）。
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from .config import PROJECT_ROOT

DEFAULT_CONFIG_PATH = PROJECT_ROOT / "data" / "config.json"


class SettingsStore:
    """data/config.json 的读写封装。文件格式：

    {"providers": {"bigmodel": {"api_key": "...", "extra": {"ENV": "值"},
                                  "model": "可选的模型覆盖"}},
     "persona": {"name": "光枢", "owner": "lele", "style": "说话风格…"}}
    """

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_CONFIG_PATH
        self._lock = threading.Lock()

    # ---------------- 读 ----------------
    def load(self) -> dict:
        """读全部配置；文件不存在/损坏时返回空结构（不抛错、不自动覆盖）。"""
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, ValueError):
            return {"providers": {}}
        if not isinstance(data, dict) or not isinstance(data.get("providers"), dict):
            return {"providers": {}}
        if not isinstance(data.get("persona"), dict):
            data.pop("persona", None)
        if not isinstance(data.get("updates"), dict):
            data.pop("updates", None)
        return data

    def get(self, provider_id: str) -> dict:
        entry = self.load()["providers"].get(provider_id)
        return entry if isinstance(entry, dict) else {}

    def configured_ids(self) -> list[str]:
        return [
            pid for pid, entry in self.load()["providers"].items()
            if isinstance(entry, dict) and (entry.get("api_key") or "").strip()
        ]

    # ---------------- 写 ----------------
    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        # 先以 0600 创建临时文件再原子替换，避免 key 短暂以宽松权限落盘
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, payload.encode("utf-8"))
        finally:
            os.close(fd)
        os.replace(tmp, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass  # 某些文件系统不支持 chmod，不因此让保存失败

    def save_key(self, provider_id: str, api_key: str,
                 extra: dict | None = None, model: str | None = None) -> None:
        """保存某家的 key（及可选的额外字段/模型覆盖）。key 不能为空。"""
        api_key = (api_key or "").strip()
        if not api_key:
            raise ValueError("API key 不能为空")
        with self._lock:
            data = self.load()
            entry = dict(data["providers"].get(provider_id) or {})
            entry["api_key"] = api_key
            if extra:
                merged = dict(entry.get("extra") or {})
                for name, value in extra.items():
                    value = (value or "").strip() if isinstance(value, str) else value
                    if value:
                        merged[str(name)] = str(value)
                    else:
                        merged.pop(str(name), None)
                entry["extra"] = merged
            if model is not None:
                model = model.strip()
                if model:
                    entry["model"] = model
                else:
                    entry.pop("model", None)
            data["providers"][provider_id] = entry
            self._write(data)

    def clear(self, provider_id: str) -> bool:
        """清除某家的本地配置；原本没有则返回 False。"""
        with self._lock:
            data = self.load()
            if provider_id not in data["providers"]:
                return False
            del data["providers"][provider_id]
            self._write(data)
            return True

    # ---------------- 人设（光枢） ----------------
    def get_persona(self) -> dict:
        """本地保存的人设覆盖（可能为空 dict，表示用默认人设）。"""
        persona = self.load().get("persona")
        return persona if isinstance(persona, dict) else {}

    def save_persona(self, persona: dict) -> dict:
        """保存人设覆盖（名字/主人/风格/行为准则），返回保存后的覆盖。"""
        clean: dict = {}
        for field in ("name", "owner", "style"):
            value = persona.get(field)
            if isinstance(value, str) and value.strip():
                clean[field] = value.strip()[:200]
        behavior = persona.get("behavior")
        if isinstance(behavior, list):
            lines = [str(b).strip()[:200] for b in behavior if str(b).strip()]
            if lines:
                clean["behavior"] = lines[:12]
        if not clean:
            raise ValueError("人设不能为空：至少填名字或风格")
        with self._lock:
            data = self.load()
            data["persona"] = clean
            self._write(data)
        return clean

    # ---------------- 动态自动更新设置（v0.8） ----------------
    def get_update_settings(self) -> dict:
        saved = self.load().get("updates")
        saved = saved if isinstance(saved, dict) else {}
        try:
            interval = int(saved.get("interval_hours", 24))
        except (TypeError, ValueError):
            interval = 24
        return {"enabled": bool(saved.get("enabled", True)),
                "interval_hours": max(1, min(168, interval))}

    def save_update_settings(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("更新设置必须是对象")
        current = self.get_update_settings()
        if "enabled" in payload:
            current["enabled"] = bool(payload["enabled"])
        if "interval_hours" in payload:
            try:
                interval = int(payload["interval_hours"])
            except (TypeError, ValueError):
                raise ValueError("检查间隔必须是小时数（1-168）")
            current["interval_hours"] = max(1, min(168, interval))
        with self._lock:
            data = self.load()
            data["updates"] = current
            self._write(data)
        return current

    # ---------------- 转成环境变量视图 ----------------
    def as_env(self, providers_by_id: dict) -> dict:
        """把文件配置映射成 {环境变量名: 值}，供网关与真实 env 合并。

        providers_by_id: providers.PROVIDERS_BY_ID（避免循环导入，由调用方传入）。
        只映射注册表里认识的 provider 与其声明过的字段。
        """
        env: dict[str, str] = {}
        for pid, entry in self.load()["providers"].items():
            provider = providers_by_id.get(pid)
            if provider is None or not isinstance(entry, dict):
                continue
            api_key = (entry.get("api_key") or "").strip()
            if api_key:
                env[provider.api_key_env] = api_key
            model = (entry.get("model") or "").strip()
            if model:
                env[provider.model_env] = model
            extra = entry.get("extra") or {}
            if isinstance(extra, dict):
                for name in provider.extra_env:
                    value = (extra.get(name) or "").strip()
                    if value:
                        env[name] = value
        return env
