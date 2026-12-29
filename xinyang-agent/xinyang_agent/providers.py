"""免费大模型网关：多家 provider 注册表 + 模型目录 + 自动 fallback。

设计目标（v0.3 聚合前台）：
- 只接入真正免费（free）或有免费试用额度（trial）的模型服务，
  国内、国际都覆盖；没有免费 API 的厂商不进注册表（见 docs/FREE_MODELS.md）。
- 每家带一份免费模型目录（models），前台按「国内免费 / 国际免费 /
  试用额度」分组展示全部模型，未配置 key 的也可见（灰显）。
- 全部走 OpenAI-compatible ``POST {base_url}/chat/completions``，零第三方依赖。
- 只尝试已配置 API key 的 provider；一家失败（限流 429、额度/权限
  402/403、服务端 5xx、超时等）自动切下一家；429 后该家进入内存冷却期。
- 全部失败或一家都没配置时抛 GatewayError，由 Agent 降级本地 mock 并说明。

免费额度与模型名单核查于 2026-12-24，名单经常轮换，一切以各官网为准。
API key 来自环境变量（优先）或网页设置保存的本地 data/config.json
（settings.SettingsStore）；状态接口绝不返回 key 本身。
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional

from .llm import LLMClient, LLMError

# 传输层签名：(provider, api_key, base_url, model, messages) -> 回复文本。
# 默认实现走 LLMClient（urllib）；测试时注入假实现，不发真实请求。
Transport = Callable[["Provider", str, str, str, list], str]


@dataclass(frozen=True)
class Provider:
    """一家模型服务商的静态注册信息（不含任何密钥）。"""

    id: str                 # 唯一标识，如 "bigmodel"
    name: str               # 展示名
    region: str             # "CN" 国内 / "INTL" 国际
    tier: str               # "free" 真免费 / "trial" 试用额度（会过期）
    base_url: str           # OpenAI-compatible base（可含 {ENV} 占位符）
    api_key_env: str        # API key 的环境变量名
    default_model: str      # 默认模型；"" 表示必须用 model_env 指定
    model_env: str          # 覆盖模型名的环境变量名
    free_quota: str         # 免费额度说明（2026-12-24 核查，以官网为准）
    signup_url: str         # 官网 / 申请 key 的入口
    notes: str = ""         # 备注：地区限制、非商用、防扣费等
    extra_env: tuple = ()   # 除 key 外还必须配置的环境变量（如账号 ID）
    models: tuple = ()      # 该家免费模型目录（2026-12-24 名单，会轮换，以官网为准）

    @property
    def group(self) -> str:
        """前台分组：国内免费 / 国际免费 / 试用额度。"""
        if self.tier == "trial":
            return "试用额度"
        if self.tier == "free" and self.region == "CN":
            return "国内免费"
        if self.tier == "free":
            return "国际免费"
        return "自定义"

    def catalog_models(self) -> list[str]:
        """模型目录：注册表名单 + 默认模型（去重保序）。

        没有默认模型、目录也为空的几家（需在控制台选模型）返回空列表，
        前台会提示用户在设置里填模型 ID。
        """
        result: list[str] = []
        for name in (*self.models, self.default_model):
            if name and name not in result:
                result.append(name)
        return result

    # ---------- 从环境变量解析运行时配置 ----------
    def api_key(self, env: Mapping) -> str:
        return (env.get(self.api_key_env) or "").strip()

    def model(self, env: Mapping) -> str:
        return (env.get(self.model_env) or "").strip() or self.default_model

    def resolved_base_url(self, env: Mapping) -> str:
        """把 base_url 里的 {ENV_NAME} 占位符替换为环境变量值。"""
        url = self.base_url
        for name in self.extra_env:
            url = url.replace("{" + name + "}", (env.get(name) or "").strip())
        return url.rstrip("/")

    def is_configured(self, env: Mapping) -> bool:
        """key、必需的额外变量、可用模型名都齐了才算已配置。"""
        if not self.api_key(env):
            return False
        if any(not (env.get(name) or "").strip() for name in self.extra_env):
            return False
        if not self.model(env):
            return False
        return "{" not in self.resolved_base_url(env)

    def status(self, env: Mapping, cooling_down: bool = False,
               key_source: str | None = None) -> dict:
        """对外状态：绝不包含 key 或账号 ID。key_source: env/file/None。"""
        return {
            "id": self.id,
            "name": self.name,
            "region": self.region,
            "tier": self.tier,
            "group": self.group,
            "configured": self.is_configured(env),
            "key_source": key_source,
            "model": self.model(env),
            "models": self.catalog_models(),
            "default_model": self.default_model,
            "model_env": self.model_env,
            "api_key_env": self.api_key_env,
            "extra_env": list(self.extra_env),
            "base_url": self.base_url,
            "free_quota": self.free_quota,
            "signup_url": self.signup_url,
            "notes": self.notes,
            "cooling_down": cooling_down,
        }


# ----------------------------------------------------------------------
# 注册表。顺序即默认 fallback 顺序：
#   国内真免费 → 国际真免费 → 试用额度（trial，默认排最后）
# 额度说明核查于 2026-12-24，以各官网最新页面为准。
# ----------------------------------------------------------------------
PROVIDERS: tuple[Provider, ...] = (
    # ---------------- 国内 · 真免费 ----------------
    Provider(
        id="bigmodel",
        name="智谱 BigModel",
        region="CN",
        tier="free",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        api_key_env="BIGMODEL_API_KEY",
        default_model="glm-4.7-flash",
        model_env="BIGMODEL_MODEL",
        free_quota="glm-4.7-flash 免费（¥0）",
        signup_url="https://open.bigmodel.cn",
        notes="国内首选：注册后在控制台创建 API key 即可。",
        models=("glm-4.7-flash", "glm-4-flash-250414", "glm-4.6v-flash"),
    ),
    Provider(
        id="modelscope",
        name="ModelScope 魔搭",
        region="CN",
        tier="free",
        base_url="https://api-inference.modelscope.cn/v1",
        api_key_env="MODELSCOPE_API_KEY",
        default_model="Qwen/Qwen3.8-27B",
        model_env="MODELSCOPE_MODEL",
        free_quota="每日 Magicubes 额度，约 125–500 次/天",
        signup_url="https://modelscope.cn",
        notes="免费额度限非商用；可用模型名单会轮换，可用 MODELSCOPE_MODEL 覆盖。",
        models=("Qwen/Qwen3.8-27B", "ZhipuAI/GLM-5.2", "deepseek-ai/DeepSeek-V4.1-Flash", "MiniMax/MiniMax-M3"),
    ),
    Provider(
        id="siliconflow",
        name="SiliconFlow 硅基流动",
        region="CN",
        tier="free",
        base_url="https://api.siliconflow.cn/v1",
        api_key_env="SILICONFLOW_API_KEY",
        default_model="Qwen/Qwen3-8B",
        model_env="SILICONFLOW_MODEL",
        free_quota="部分小模型 ¥0 免费",
        signup_url="https://cloud.siliconflow.cn",
        notes="只选标价 ¥0 的模型才是免费的，大模型通常收费，选模型时看清价格。",
        models=("Qwen/Qwen3-8B", "Qwen/Qwen2.5-7B-Instruct", "Qwen/Qwen3.5-4B", "deepseek-ai/DeepSeek-R1-0528-Qwen3-8B", "THUDM/GLM-4-9B-0414"),
    ),
    # ---------------- 国际 · 真免费 ----------------
    Provider(
        id="openrouter",
        name="OpenRouter",
        region="INTL",
        tier="free",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="OPENROUTER_API_KEY",
        default_model="openrouter/free",
        model_env="OPENROUTER_MODEL",
        free_quota=":free 模型 20 RPM、50 次/天",
        signup_url="https://openrouter.ai/keys",
        notes="openrouter/free 会自动路由到当下可用的免费模型；也可指定某个 :free 模型。",
        models=("openrouter/free", "baidu/ernie-5.5-flash-preview:free"),
    ),
    Provider(
        id="groq",
        name="Groq",
        region="INTL",
        tier="free",
        base_url="https://api.groq.com/openai/v1",
        api_key_env="GROQ_API_KEY",
        default_model="openai/gpt-oss-120b",
        model_env="GROQ_MODEL",
        free_quota="免费层约 100 次/天/模型",
        signup_url="https://console.groq.com/keys",
        notes="速度快；免费层有速率与每日上限。",
        models=("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
    ),
    Provider(
        id="cloudflare",
        name="Cloudflare Workers AI",
        region="INTL",
        tier="free",
        base_url="https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1",
        api_key_env="CLOUDFLARE_API_TOKEN",
        default_model="@cf/openai/gpt-oss-120b",
        model_env="CLOUDFLARE_MODEL",
        free_quota="10,000 Neurons/天",
        signup_url="https://dash.cloudflare.com",
        notes="除 API Token 外还要填 CLOUDFLARE_ACCOUNT_ID（账号 ID）。",
        extra_env=("CLOUDFLARE_ACCOUNT_ID",),
        models=("@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b", "@cf/zai-org/glm-4.7-flash", "@cf/google/gemma-4-26b-a4b-it"),
    ),
    Provider(
        id="sambanova",
        name="SambaNova",
        region="INTL",
        tier="free",
        base_url="https://api.sambanova.ai/v1",
        api_key_env="SAMBANOVA_API_KEY",
        default_model="gpt-oss-120b",
        model_env="SAMBANOVA_MODEL",
        free_quota="免费层约 20 次/天/模型",
        signup_url="https://cloud.sambanova.ai",
        notes="每日次数较少，适合做 fallback 之一。",
        models=("gpt-oss-120b", "gemma-4-31B-it"),
    ),
    Provider(
        id="cohere",
        name="Cohere",
        region="INTL",
        tier="free",
        base_url="https://api.cohere.ai/compatibility/v1",
        api_key_env="COHERE_API_KEY",
        default_model="command-a-03-2025",
        model_env="COHERE_MODEL",
        free_quota="trial key 约 1,000 次/月",
        signup_url="https://dashboard.cohere.com/api-keys",
        notes="trial key 限非生产用途；默认模型名以官网当前文档为准，可用 COHERE_MODEL 覆盖。",
        models=("command-a-03-2025",),
    ),
    Provider(
        id="nvidia",
        name="NVIDIA NIM",
        region="INTL",
        tier="free",
        base_url="https://integrate.api.nvidia.com/v1",
        api_key_env="NVIDIA_API_KEY",
        default_model="",
        model_env="NVIDIA_MODEL",
        free_quota="免费 prototyping 额度",
        signup_url="https://build.nvidia.com",
        notes="需在 build.nvidia.com 选好模型后把模型 ID 填到 NVIDIA_MODEL。",
    ),
    Provider(
        id="gemini",
        name="Google Gemini",
        region="INTL",
        tier="free",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        api_key_env="GEMINI_API_KEY",
        default_model="gemini-3.8-flash",
        model_env="GEMINI_MODEL",
        free_quota="免费层（Flash 类模型，有速率/每日上限）",
        signup_url="https://aistudio.google.com/apikey",
        notes="⚠️ 中国大陆不在 Gemini API 免费层支持地区内，国内直连通常不可用。",
        models=("gemini-3.8-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite"),
    ),
    # ---------------- 试用额度（免费但会过期，默认排最后） ----------------
    Provider(
        id="dashscope",
        name="阿里云百炼",
        region="CN",
        tier="trial",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key_env="DASHSCOPE_API_KEY",
        default_model="qwen3.8-max",
        model_env="DASHSCOPE_MODEL",
        free_quota="试用：约 1M tokens/模型，90 天内有效",
        signup_url="https://bailian.console.aliyun.com",
        notes="⚠️ 试用额度用完可能自动转付费扣费：请在控制台开启 Free Quota Only（仅用免费额度）。",
        models=("qwen3.8-max",),
    ),
    Provider(
        id="ark",
        name="火山方舟",
        region="CN",
        tier="trial",
        base_url="https://ark.cn-beijing.volces.com/api/v3",
        api_key_env="ARK_API_KEY",
        default_model="",
        model_env="ARK_MODEL",
        free_quota="试用：约 500k tokens/模型",
        signup_url="https://console.volcengine.com/ark",
        notes="模型 ID 需在控制台开通后填到 ARK_MODEL；额度用完注意防自动扣费。",
    ),
    Provider(
        id="tokenhub",
        name="腾讯 TokenHub",
        region="CN",
        tier="trial",
        base_url="https://tokenhub.tencentmaas.com/v1",
        api_key_env="TOKENHUB_API_KEY",
        default_model="",
        model_env="TOKENHUB_MODEL",
        free_quota="试用：约 1M tokens/模型（2026-12-31 前领取）",
        signup_url="https://cloud.tencent.com",
        notes="模型名以控制台为准，填到 TOKENHUB_MODEL；领取截止时间以官网为准。",
    ),
    Provider(
        id="moonshot",
        name="Moonshot Kimi",
        region="CN",
        tier="trial",
        base_url="https://api.moonshot.cn/v1",
        api_key_env="MOONSHOT_API_KEY",
        default_model="kimi-k3.1-pro",
        model_env="MOONSHOT_MODEL",
        free_quota="试用：新用户约 ¥15 体验券",
        signup_url="https://platform.moonshot.cn",
        notes="体验券用完即收费；不想付费就不要充值，余额耗尽后网关会自动切下一家。",
        models=("kimi-k3.1-pro",),
    ),
)

PROVIDERS_BY_ID: dict[str, Provider] = {p.id: p for p in PROVIDERS}
DEFAULT_ORDER: tuple[str, ...] = tuple(p.id for p in PROVIDERS)

# 明确不接入：没有免费 API（或已退役）。见 docs/FREE_MODELS.md。
EXCLUDED_PROVIDERS: tuple[str, ...] = (
    "DeepSeek", "MiniMax", "阶跃星辰 StepFun", "Mistral", "Together AI",
    "Hugging Face", "GitHub Models（已退役）", "OpenAI", "Anthropic",
)

# 前台模型目录分组（顺序即展示顺序）
MODEL_GROUPS: tuple[str, ...] = ("国内免费", "国际免费", "试用额度")


def model_catalog() -> list[dict]:
    """全部免费模型目录（静态名单，不含配置状态）：[{provider, name, group, tier, model}]。"""
    catalog = []
    for provider in PROVIDERS:
        for model in provider.catalog_models():
            catalog.append({
                "provider": provider.id,
                "provider_name": provider.name,
                "group": provider.group,
                "tier": provider.tier,
                "model": model,
            })
    return catalog


def parse_order(raw: str | None) -> list[str]:
    """解析 XINYANG_PROVIDER_ORDER。

    形如 "bigmodel,openrouter,groq"：列出的排前面（忽略未知/重复 id），
    没列出的按默认顺序补在后面；custom（v0.1 兼容配置）也可写进顺序里。
    空字符串返回默认顺序（不含 custom，custom 由网关按规则插入）。
    """
    if not raw or not raw.strip():
        return list(DEFAULT_ORDER)
    seen: list[str] = []
    for part in raw.split(","):
        pid = part.strip().lower()
        if pid and pid not in seen and (pid in PROVIDERS_BY_ID or pid == "custom"):
            seen.append(pid)
    for pid in DEFAULT_ORDER:
        if pid not in seen:
            seen.append(pid)
    return seen


@dataclass
class GatewayResult:
    reply: str
    provider_id: str
    provider_name: str
    model: str
    attempts: list = field(default_factory=list)  # 失败过的尝试 [{provider, provider_name, model, error}]

    @property
    def fallback(self) -> bool:
        """是否发生过自动切换（前面有 provider 失败）。"""
        return bool(self.attempts)


class GatewayError(RuntimeError):
    """所有已配置 provider 都失败，或一家都没配置。"""

    def __init__(self, message: str, attempts: list | None = None):
        super().__init__(message)
        self.attempts = attempts or []


def _default_transport(provider: Provider, api_key: str, base_url: str,
                       model: str, messages: list) -> str:
    client = LLMClient(api_key=api_key, base_url=base_url, model=model)
    return client.chat(messages)


class ModelGateway:
    """多家免费模型的网关：按顺序尝试、失败自动切换、429 冷却熔断。"""

    def __init__(
        self,
        env: Mapping | None = None,
        transport: Transport | None = None,
        cooldown_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        settings_store=None,
    ):
        # _base_env 是真实环境变量；settings_store 是网页设置保存的本地配置
        # （data/config.json）。有效配置 = 文件配置打底、环境变量优先覆盖，
        # 每次访问 env 时现合并，网页刚保存的 key 立刻生效、无需重启。
        self._base_env: dict = dict(os.environ if env is None else env)
        self.settings_store = settings_store
        self.transport = transport or _default_transport
        self.cooldown_seconds = cooldown_seconds
        self._clock = clock
        self._cooldown_until: dict[str, float] = {}
        self._lock = threading.Lock()
        self.default_selection = (
            (self._base_env.get("XINYANG_PROVIDER") or "auto").strip().lower() or "auto"
        )
        self._order = self._build_order()

    @property
    def env(self) -> dict:
        """有效配置视图：本地文件配置 + 环境变量（环境变量优先）。"""
        merged: dict = {}
        if self.settings_store is not None:
            merged.update(self.settings_store.as_env(PROVIDERS_BY_ID))
        for name, value in self._base_env.items():
            if isinstance(value, str) and not value.strip():
                continue  # 空环境变量不覆盖网页保存的配置
            merged[name] = value
        return merged

    def key_source(self, provider: Provider) -> str | None:
        """key 来源：env（环境变量）/ file（网页设置）/ None（未配置）。"""
        if (self._base_env.get(provider.api_key_env) or "").strip():
            return "env"
        if self.settings_store is not None:
            entry = self.settings_store.get(provider.id)
            if (entry.get("api_key") or "").strip():
                return "file"
        return None

    # ---------------- 顺序与 custom 兼容 ----------------
    def _custom_provider(self) -> Provider | None:
        """v0.1 的 XINYANG_LLM_* 自定义配置，作为 custom provider 兼容保留。

        它不在免费注册表里：接什么服务、是否收费由用户自己负责。
        只有配置了 XINYANG_LLM_API_KEY 时才存在。
        """
        if not (self.env.get("XINYANG_LLM_API_KEY") or "").strip():
            return None
        return Provider(
            id="custom",
            name="自定义接口（v0.1 兼容）",
            region="CUSTOM",
            tier="custom",
            base_url=(self.env.get("XINYANG_LLM_BASE_URL") or "").strip()
            or "https://api.openai.com/v1",
            api_key_env="XINYANG_LLM_API_KEY",
            default_model=(self.env.get("XINYANG_LLM_MODEL") or "").strip()
            or "gpt-4o-mini",
            model_env="XINYANG_LLM_MODEL",
            free_quota="用户自定义接口，费用以所接服务为准（不在免费注册表内）",
            signup_url="",
            notes="v0.1 兼容配置；想只用免费模型就不要设置 XINYANG_LLM_API_KEY。",
            models=((self.env.get("XINYANG_LLM_MODEL") or "").strip()
                    or "gpt-4o-mini",),
        )

    def _build_order(self) -> list[str]:
        raw = self.env.get("XINYANG_PROVIDER_ORDER")
        order = parse_order(raw)
        if self._custom_provider() is not None and "custom" not in order:
            # custom 未被显式写进顺序时排最前（延续 v0.1 行为）；
            # 若用户在 XINYANG_PROVIDER_ORDER 里写了 custom，parse_order 已按其位置放好。
            order.insert(0, "custom")
        return order

    @property
    def order(self) -> list[str]:
        return list(self._order)

    def get_provider(self, provider_id: str) -> Provider | None:
        if provider_id == "custom":
            return self._custom_provider()
        return PROVIDERS_BY_ID.get(provider_id)

    def known_provider_ids(self) -> list[str]:
        ids = list(DEFAULT_ORDER)
        if self._custom_provider() is not None:
            ids.insert(0, "custom")
        return ids

    # ---------------- 状态 ----------------
    def _cooling_down(self, provider_id: str) -> bool:
        with self._lock:
            until = self._cooldown_until.get(provider_id, 0.0)
        return self._clock() < until

    def configured_providers(self) -> list[Provider]:
        result = []
        for pid in self._order:
            provider = self.get_provider(pid)
            if provider is not None and provider.is_configured(self.env):
                result.append(provider)
        return result

    @property
    def configured_count(self) -> int:
        return len(self.configured_providers())

    @property
    def is_configured(self) -> bool:
        return self.configured_count > 0

    def status_list(self) -> list[dict]:
        """全部 provider 的状态（按网关顺序），绝不含 key。"""
        env = self.env
        items = []
        for pid in self._order:
            provider = self.get_provider(pid)
            if provider is None:
                continue
            items.append(provider.status(
                env, cooling_down=self._cooling_down(pid),
                key_source=self.key_source(provider),
            ))
        return items

    # ---------------- 网页设置（一键配置） ----------------
    def settings_status(self) -> list[dict]:
        """设置面板用的 14 家状态：绝不含 key 明文，只回 configured/来源。"""
        env = self.env
        items = []
        for provider in PROVIDERS:
            item = provider.status(
                env, cooling_down=self._cooling_down(provider.id),
                key_source=self.key_source(provider),
            )
            item["needs_model"] = not provider.default_model
            item["has_file_key"] = (
                self.settings_store is not None
                and bool((self.settings_store.get(provider.id).get("api_key") or "").strip())
            )
            items.append(item)
        return items

    def _require_store(self):
        if self.settings_store is None:
            raise GatewayError("本地设置存储未启用（服务需通过 python3 app.py 启动）")
        return self.settings_store

    def save_key(self, provider_id: str, api_key: str,
                 extra: dict | None = None, model: str | None = None) -> dict:
        """保存网页粘贴的 key 到本地文件；返回该家新状态（不含 key）。"""
        provider = PROVIDERS_BY_ID.get((provider_id or "").strip().lower())
        if provider is None:
            raise ValueError(f"未知的大模型 provider：{provider_id}")
        store = self._require_store()
        # 只接受该家声明过的额外字段（如 Cloudflare 账号 ID），其余忽略
        clean_extra = {}
        if isinstance(extra, dict):
            for name in provider.extra_env:
                if name in extra:
                    clean_extra[name] = extra[name]
        store.save_key(provider.id, api_key, extra=clean_extra or None, model=model)
        return self._settings_item(provider.id)

    def clear_key(self, provider_id: str) -> dict:
        """清除某家网页保存的 key（不影响环境变量里的 key）。"""
        provider = PROVIDERS_BY_ID.get((provider_id or "").strip().lower())
        if provider is None:
            raise ValueError(f"未知的大模型 provider：{provider_id}")
        self._require_store().clear(provider.id)
        return self._settings_item(provider.id)

    def _settings_item(self, provider_id: str) -> dict:
        for item in self.settings_status():
            if item["id"] == provider_id:
                return item
        raise KeyError(provider_id)  # pragma: no cover - 注册表内必存在

    def test_provider(self, provider_id: str, model: str | None = None) -> dict:
        """给某家发一个最小请求测连通性；回报成功/失败原因，绝不泄露 key。"""
        provider = self.get_provider((provider_id or "").strip().lower())
        if provider is None:
            raise ValueError(f"未知的大模型 provider：{provider_id}")
        env = self.env
        use_model = (model or "").strip() or provider.model(env)
        base = {"provider": provider.id, "provider_name": provider.name,
                "model": use_model}
        if not provider.is_configured(env) and not (
            provider.api_key(env) and use_model
            and all((env.get(n) or "").strip() for n in provider.extra_env)
        ):
            return {**base, "ok": False,
                    "error": f"还没配置好：需要先保存 {provider.api_key_env}"
                             + ("" if provider.default_model else " 和模型 ID")}
        try:
            reply = self.transport(
                provider, provider.api_key(env),
                provider.resolved_base_url(env), use_model,
                [{"role": "user", "content": "你好，请只回复 OK"}],
            )
        except Exception as exc:  # 失败原因要给用户看，但先把 key 从文案里抹掉
            error = str(exc)
            key = provider.api_key(env)
            if key:
                error = error.replace(key, "***")
            return {**base, "ok": False, "error": error}
        return {**base, "ok": True, "reply": (reply or "")[:100]}

    # ---------------- 调用 ----------------
    def chat(self, messages: list, provider_id: str | None = None,
             model: str | None = None) -> GatewayResult:
        """按选择调用模型。

        provider_id: None/"auto" 用默认选择（XINYANG_PROVIDER，缺省 auto）；
        "auto" 按顺序 fallback；指定 id 只试那一家（绕过冷却，因为是用户点名）。
        model: 指定具体模型（须与 provider_id 一起用，如前台模型目录点选）；
        auto 模式忽略它——自动切换时每家用自己的默认/已配置模型。
        全部失败/无可用 provider 时抛 GatewayError（带 attempts 明细）。
        """
        env = self.env
        selection = (provider_id or self.default_selection or "auto").strip().lower()
        wanted_model = (model or "").strip()
        if selection == "mock":
            raise GatewayError("已选择本地 mock 模式")
        if selection == "auto":
            candidates = [
                p for p in self.configured_providers()
                if not self._cooling_down(p.id)
            ]
            if not candidates:
                if self.is_configured:
                    raise GatewayError("已配置的免费模型都在冷却中（刚被限流），稍后再试")
                raise GatewayError(
                    "还没有配置任何免费模型的 API key"
                    "（见 docs/FREE_MODELS.md，配任意一家即可）"
                )
        else:
            provider = self.get_provider(selection)
            if provider is None:
                if selection == "custom":
                    raise GatewayError("自定义接口还没配置：需要设置 XINYANG_LLM_API_KEY")
                raise GatewayError(f"未知的大模型 provider：{selection}")
            # 点名了具体模型时，即使该家没有默认模型也算配置可用
            usable = provider.is_configured(env) or bool(
                wanted_model and provider.api_key(env)
                and all((env.get(n) or "").strip() for n in provider.extra_env)
            )
            if not usable:
                raise GatewayError(
                    f"{provider.name} 还没配置好：点右上角「⚙️ 设置」粘贴免费 key，"
                    f"或设置环境变量 {provider.api_key_env}"
                    + (f" 和 {provider.model_env}" if not provider.default_model else "")
                )
            candidates = [provider]

        attempts: list[dict] = []
        for provider in candidates:
            use_model = (
                wanted_model if selection != "auto" and wanted_model
                else provider.model(env)
            )
            try:
                reply = self.transport(
                    provider,
                    provider.api_key(env),
                    provider.resolved_base_url(env),
                    use_model,
                    messages,
                )
            except LLMError as exc:
                attempts.append({
                    "provider": provider.id, "provider_name": provider.name,
                    "model": use_model, "error": str(exc),
                })
                if getattr(exc, "status", None) == 429:
                    with self._lock:
                        self._cooldown_until[provider.id] = (
                            self._clock() + self.cooldown_seconds
                        )
                continue
            except Exception as exc:  # 传输层意外错误也切下一家，不让整轮对话崩掉
                attempts.append({
                    "provider": provider.id, "provider_name": provider.name,
                    "model": use_model, "error": str(exc),
                })
                continue
            return GatewayResult(
                reply=reply,
                provider_id=provider.id,
                provider_name=provider.name,
                model=use_model,
                attempts=attempts,
            )
        names = "、".join(a["provider"] for a in attempts) or "无"
        raise GatewayError(
            f"已配置的免费模型暂时都不可用（试过：{names}）", attempts=attempts
        )
