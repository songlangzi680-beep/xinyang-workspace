"""配置：服务参数来自环境变量；模型 key 来自环境变量或网页设置
保存的本地 data/config.json（见 settings.py），密钥绝不写死在代码里。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8000
    db_path: Path = PROJECT_ROOT / "data" / "xinyang.db"
    # 网页一键配置的本地文件（存粘贴的 key，0600，绝不进仓库）
    config_path: Path = PROJECT_ROOT / "data" / "config.json"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    # 多免费模型网关：默认选择与顺序（细节见 providers.py）
    provider: str = "auto"
    provider_order: str = ""

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key.strip())

    @classmethod
    def from_env(cls) -> "Config":
        db = os.environ.get("XINYANG_DB_PATH", "").strip()
        db_path = Path(db) if db else PROJECT_ROOT / "data" / "xinyang.db"
        if not db_path.is_absolute():
            db_path = (PROJECT_ROOT / db_path).resolve()
        cfg = os.environ.get("XINYANG_CONFIG_PATH", "").strip()
        config_path = Path(cfg) if cfg else PROJECT_ROOT / "data" / "config.json"
        if not config_path.is_absolute():
            config_path = (PROJECT_ROOT / config_path).resolve()
        try:
            port = int(os.environ.get("XINYANG_PORT", "8000"))
        except ValueError:
            port = 8000
        return cls(
            host=os.environ.get("XINYANG_HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=port,
            db_path=db_path,
            config_path=config_path,
            llm_api_key=os.environ.get("XINYANG_LLM_API_KEY", "").strip(),
            llm_base_url=(
                os.environ.get("XINYANG_LLM_BASE_URL", "https://api.openai.com/v1")
                .strip()
                .rstrip("/")
                or "https://api.openai.com/v1"
            ),
            llm_model=os.environ.get("XINYANG_LLM_MODEL", "gpt-4o-mini").strip()
            or "gpt-4o-mini",
            provider=(
                os.environ.get("XINYANG_PROVIDER", "auto").strip().lower() or "auto"
            ),
            provider_order=os.environ.get("XINYANG_PROVIDER_ORDER", "").strip(),
        )
