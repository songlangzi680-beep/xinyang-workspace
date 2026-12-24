"""免费大模型网关：多家 provider 注册表 + 自动 fallback。

设计目标（v0.2）：
- 只接入真正免费（free）或有免费试用额度（trial）的模型服务，
  国内、国际都覆盖；没有免费 API 的厂商不进注册表（见 docs/FREE_MODELS.md）。
- 全部走 OpenAI-compatible ``POST {base_url}/chat/completions``，零第三方依赖。
- 只尝试已配置 API key 的 provider；一家失败（限流 429、额度/权限
  402/403、服务端 5xx、超时等）自动切下一家；429 后该家进入内存冷却期。
- 全部失败或一家都没配置时抛 GatewayError，由 Agent 降级本地 mock 并说明。

免费额度信息核查于 2026-12-24，额度与模型名单经常变化，一切以各官网为准。
API key 只从环境变量读取，状态接口绝不返回 key 本身。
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

    def status(self, env: Mapping, cooling_down: bool = False) -> dict:
        """对外状态：绝不包含 key 或账号 ID。"""
        return {
            "id": self.id,
            "name": self.name,
            "region": self.region,
            "tier": self.tier,
            "configured": self.is_configured(env),
            "model": self.model(env),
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
    ),
)

PROVIDERS_BY_ID: dict[str, Provider] = {p.id: p for p in PROVIDERS}
DEFAULT_ORDER: tuple[str, ...] = tuple(p.id for p in PROVIDERS)

# 明确不接入：没有免费 API（或已退役）。见 docs/FREE_MODELS.md。
EXCLUDED_PROVIDERS: tuple[str, ...] = (
    "DeepSeek", "MiniMax", "阶跃星辰 StepFun", "Mistral", "Together AI",
    "Hugging Face", "GitHub Models（已退役）", "OpenAI", "Anthropic",
)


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
    attempts: list = field(default_factory=list)  # 失败过的尝试 [{provider, error}]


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
    ):
        self.env: dict = dict(os.environ if env is None else env)
        self.transport = transport or _default_transport
        self.cooldown_seconds = cooldown_seconds
        self._clock = clock
        self._cooldown_until: dict[str, float] = {}
        self._lock = threading.Lock()
        self.default_selection = (
            (self.env.get("XINYANG_PROVIDER") or "auto").strip().lower() or "auto"
        )
        self._order = self._build_order()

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
        items = []
        for pid in self._order:
            provider = self.get_provider(pid)
            if provider is None:
                continue
            items.append(provider.status(self.env, cooling_down=self._cooling_down(pid)))
        return items

    # ---------------- 调用 ----------------
    def chat(self, messages: list, provider_id: str | None = None) -> GatewayResult:
        """按选择调用模型。

        provider_id: None/"auto" 用默认选择（XINYANG_PROVIDER，缺省 auto）；
        "auto" 按顺序 fallback；指定 id 只试那一家（绕过冷却，因为是用户点名）。
        全部失败/无可用 provider 时抛 GatewayError（带 attempts 明细）。
        """
        selection = (provider_id or self.default_selection or "auto").strip().lower()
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
            if not provider.is_configured(self.env):
                raise GatewayError(
                    f"{provider.name} 还没配置好：需要设置 {provider.api_key_env}"
                    + (f" 和 {provider.model_env}" if not provider.default_model else "")
                )
            candidates = [provider]

        attempts: list[dict] = []
        for provider in candidates:
            model = provider.model(self.env)
            try:
                reply = self.transport(
                    provider,
                    provider.api_key(self.env),
                    provider.resolved_base_url(self.env),
                    model,
                    messages,
                )
            except LLMError as exc:
                attempts.append({"provider": provider.id, "error": str(exc)})
                if getattr(exc, "status", None) == 429:
                    with self._lock:
                        self._cooldown_until[provider.id] = (
                            self._clock() + self.cooldown_seconds
                        )
                continue
            except Exception as exc:  # 传输层意外错误也切下一家，不让整轮对话崩掉
                attempts.append({"provider": provider.id, "error": str(exc)})
                continue
            return GatewayResult(
                reply=reply,
                provider_id=provider.id,
                provider_name=provider.name,
                model=model,
                attempts=attempts,
            )
        names = "、".join(a["provider"] for a in attempts) or "无"
        raise GatewayError(
            f"已配置的免费模型暂时都不可用（试过：{names}）", attempts=attempts
        )
