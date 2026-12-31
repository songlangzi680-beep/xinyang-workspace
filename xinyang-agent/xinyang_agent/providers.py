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

免费额度与模型名单核查于 2026-12-31，名单经常轮换，一切以各官网为准。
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
    free_quota: str         # 免费额度说明（2026-12-31 核查，以官网为准）
    signup_url: str         # 官网 / 申请 key 的入口
    notes: str = ""         # 备注：地区限制、非商用、防扣费等
    extra_env: tuple = ()   # 除 key 外还必须配置的环境变量（如账号 ID）
    models: tuple = ()      # 该家免费模型目录（2026-12-31 名单，会轮换，以官网为准）
    key_optional: bool = False  # True=匿名免费（如 OVH），填 anonymous 启用、不发真实 key
    category: str = "聊天"      # 类别：聊天/多模态/图像生成/…（见 CATEGORIES）
    api_kind: str = "chat"      # chat 可直接聊天调用 / media 专用接口 / local 开源本地 / info 暂无公开 API
    auth_header: str = "Authorization"  # 鉴权头：默认 Bearer；dots 等用 api-key 原样
    privacy_note: str = ""      # 隐私提醒：如请求内容会被记录
    backup_only: bool = False   # True=只作备用通道，自动选择排最后

    @property
    def group(self) -> str:
        """前台分组：国内免费 / 国际免费 / 试用额度。"""
        if self.tier == "premium":
            return "顶级模型（自备 Key）"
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
            "category": self.category,
            "api_kind": self.api_kind,
            "configured": self.is_configured(env) or self.api_kind == "local",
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
            "auth_header": self.auth_header,
            "privacy_note": self.privacy_note,
            "backup_only": self.backup_only,
        }


# ----------------------------------------------------------------------
# 注册表。顺序即默认 fallback 顺序：
#   国内真免费 → 国际真免费 → 试用额度（trial，默认排最后）
# 额度说明核查于 2026-12-31，以各官网最新页面为准。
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
        id="longcat",
        name="美团 LongCat",
        region="CN",
        tier="free",
        base_url="https://api.longcat.chat/openai/v1",
        api_key_env="LONGCAT_API_KEY",
        default_model="LongCat-Flash-Thinking-2601",
        model_env="LONGCAT_MODEL",
        free_quota="每日免费额度：Chat/Thinking 约 500 万 tokens/天（申请提升后），Lite 约 5000 万/天",
        signup_url="https://longcat.chat/platform",
        notes="国内直连；新账号默认额度较低，在控制台申请额度提升；额度口径以平台用量页为准。",
        models=("LongCat-Flash-Thinking-2601", "LongCat-Flash-Chat", "LongCat-Flash-Lite", "LongCat-Flash-Omni-2603"),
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
        models=("Qwen/Qwen3.8-27B", "ZhipuAI/GLM-5.2", "deepseek-ai/DeepSeek-V4.1-Flash", "MiniMax/MiniMax-M3", "nex-agi/Nex-N2.5-Pro", "PaddlePaddle/ERNIE-4.5-300B-A47B-PT", "meituan-longcat/LongCat-Flash-Lite"),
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
    Provider(
        id="spark",
        name="科大讯飞星火",
        region="CN",
        tier="free",
        base_url="https://spark-api-open.xf-yun.com/v1",
        api_key_env="SPARK_API_KEY",
        default_model="lite",
        model_env="SPARK_MODEL",
        free_quota="Spark Lite 永久免费（QPS 约 2，8K 上下文）",
        signup_url="https://xinghuo.xfyun.cn",
        notes="国内直连；在讯飞开放平台控制台获取 API Password 填入；Lite 能力较弱，适合兜底。高阶版本为付费/限时活动，不自动加入。",
        models=("lite",),
    ),

    # ---------------- 国内 · 真免费（v0.7 新增，2026-12-31 核查） ----------------
    Provider(
        id="amd-token-factory", name="AMD Radeon Token Factory（中国）", region="CN", tier="free",
        base_url="https://developer.amd.com.cn/radeon/api/v1", api_key_env="AMD_TOKEN_FACTORY_API_KEY",
        default_model="DeepSeek-V4-Flash", model_env="AMD_TOKEN_FACTORY_MODEL",
        free_quota="免费共享 API：每日积分上限（北京时间 0 点重置），约 20 RPM；官方未公布具体 token 数",
        signup_url="https://developer.amd.com.cn",
        notes="国内直连；免费试用/开发服务非生产、禁止转售；每日积分 0 点重置、别当生产用；模型池轮换，以 GET /models 为准；key 为 rc- 前缀。",
        models=("DeepSeek-V4-Flash", "GLM-5.3-Flash", "Qwen3.8-Flash-Next"),
        privacy_note="⚠️ 请求内容会被记录：敏感资料不要发进去，只作备用通道",
        backup_only=True,
    ),
    Provider(
        id="dots", name="小红书 dots3-note", region="CN", tier="free",
        base_url="https://note3-prev-api.askdiandian.com/v1", api_key_env="DOTS_API_KEY",
        default_model="dots3-note-preview", model_env="DOTS_MODEL",
        free_quota="Preview 免费体验：约 60 次/分钟、150 万 tokens/分钟；收费前会提前公告",
        signup_url="https://dots.ai/platform",
        notes="国内直连；280B MoE 多模态（文本/图/视频/音频输入）、512K 上下文、Apache 2.0 开源；Key 放 api-key 请求头（不是 Bearer），光枢已适配；模型名 dots3-note-prev / dots3-note-preview 以平台文档为准。",
        models=("dots3-note-preview", "dots3-note-prev"),
        auth_header="api-key",
    ),
    Provider(
        id="sensenova", name="商汤 SenseNova", region="CN", tier="free",
        base_url="https://token.sensenova.cn/v1", api_key_env="SENSENOVA_API_KEY",
        default_model="sensenova-6.8-flash-lite", model_env="SENSENOVA_MODEL",
        free_quota="公测免费：通用+Flash-Lite 双积分池（5 小时/每周刷新；具体数值各来源冲突，以控制台为准）",
        signup_url="https://token.sensenova.cn",
        notes="国内直连，需手机号验证；Flash-Lite 为多模态 262K 上下文；公测结束可能转收费，留意公告。",
        models=("sensenova-6.8-flash-lite", "deepseek-v4-flash"),
    ),
    Provider(
        id="ant-ling", name="蚂蚁百灵 Ant Ling", region="CN", tier="free",
        base_url="https://api.ant-ling.com/v1", api_key_env="ANT_LING_API_KEY",
        default_model="Ling-3.3-flash", model_env="ANT_LING_MODEL",
        free_quota="每日免费 50 万 tokens/账号（输入+输出，凌晨发放、不结转；个别来源称 100 万，以控制台为准）",
        signup_url="https://api.ant-ling.com",
        notes="国内直连；Ling-2.6-1T/Ring-2.6-1T API 已于 2026-11-15 退役（开源权重仍在），不要填旧型号。",
        models=("Ling-3.3-flash",),
    ),
    Provider(
        id="unisound", name="云知声 Unisound U Plan", region="CN", tier="free",
        base_url="https://maas-api.unisound.com/v1", api_key_env="UNISOUND_API_KEY",
        default_model="u2-flash", model_env="UNISOUND_MODEL",
        free_quota="U Plan Free ¥0/月：2,500 积分/周 + 500 积分/5 小时窗（官方估算高缓存命中约 6,000 万 tokens/周）",
        signup_url="https://maas.unisound.com",
        notes="国内直连；U Plan key 为 tp- 前缀，与按量 sk- key 不通用；另有医疗 u2-med 与语音/OCR 资源包（见语音/医疗类）。",
        models=("u2-flash", "u2-med"),
    ),
    Provider(
        id="moark", name="Gitee AI 模力方舟 MoArk", region="CN", tier="free",
        base_url="https://api.moark.ai/v1", api_key_env="MOARK_API_KEY",
        default_model="", model_env="MOARK_MODEL",
        free_quota="免费体验 token：100 次/天/账号（模型广场精选模型共享），无需绑卡",
        signup_url="https://ai.gitee.com",
        notes="国内直连，Gitee 账号登录；100+ 开源模型（DeepSeek/Qwen/Kimi 等），模型 ID 以模型广场为准，填到 MOARK_MODEL；接口域名另有 api.moark.com/ai.gitee.com 写法，以控制台为准。",
    ),
    Provider(
        id="streamlake", name="快手万擎 StreamLake", region="CN", tier="free",
        base_url="https://wanqing.streamlakeapi.com/api/gateway/v1/endpoints", api_key_env="STREAMLAKE_API_KEY",
        default_model="kat-coder-air-v1", model_env="STREAMLAKE_MODEL",
        free_quota="KAT-Coder-Air 长期免费；新用户另有 KAT-Coder-Pro 约 2,000 万 tokens 体验额度",
        signup_url="https://www.streamlake.com/product/wanqing",
        notes="国内直连；代码模型强（Pro 版 SWE-bench Verified 73.4% 为官方口径）；model 字段可能是控制台推理点 ID（ep-xxx），以控制台为准填 STREAMLAKE_MODEL。",
        models=("kat-coder-air-v1", "kat-coder-pro-v2.5"),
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
        free_quota="零价格模型（动态核查约 18 个）20 RPM、每日 50 次上限；名单轮换，动态自动更新会发现新零价模型",
        signup_url="https://openrouter.ai/keys",
        notes="openrouter/free 会自动路由到当下可用的免费模型；也可指定某个 :free 模型。",
        models=("openrouter/free", "baidu/ernie-5.5-flash-preview:free", "nvidia/nemotron-3-ultra-550b-a55b:free"),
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
        default_model="moonshotai/kimi-k3.1-pro",
        model_env="NVIDIA_MODEL",
        free_quota="免费 prototyping 端点，约 40 RPM（限测试评估，非生产）",
        signup_url="https://build.nvidia.com",
        notes="只用标 Free Endpoint 的模型；目录为 2026-12-31 核查的免费端点，可用 NVIDIA_MODEL 覆盖。",
        models=("moonshotai/kimi-k3.1-pro", "z-ai/glm-5.3-flash", "minimaxai/minimax-m3.1-flash", "stepfun-ai/step-5-preview", "nvidia/nemotron-3-ultra-550b-a55b", "poolside/laguna-xs-2.1"),
    ),
    Provider(
        id="ovh",
        name="OVHcloud AI Endpoints",
        region="INTL",
        tier="free",
        base_url="https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
        api_key_env="OVH_API_KEY",
        default_model="DeepSeek-V4.1-Flash-1017",
        model_env="OVH_MODEL",
        free_quota="匿名免费：2 次/分钟/IP/模型，无需注册绑卡",
        signup_url="https://endpoints.ai.cloud.ovh.net",
        notes="⚠️ 在设置里填 anonymous 启用匿名免费额度；不要填真实 OVH key——带 key 的调用按量计费。欧洲节点，国内连通性因网络而异。",
        models=("DeepSeek-V4.1-Flash-1017", "Qwen3.5-397B-A17B", "Qwen3.8-27B", "Qwen3.6-27B", "qwen3.6-35b-a3b", "Qwen2.5-VL-72B-Instruct"),
        key_optional=True,
    ),
    Provider(
        id="nous",
        name="Nous Portal",
        region="INTL",
        tier="free",
        base_url="https://inference-api.nousresearch.com/v1",
        api_key_env="NOUS_API_KEY",
        default_model="upstage/solar-mini-4-5:free",
        model_env="NOUS_MODEL",
        free_quota="$0 免费档：轮换的 :free 模型（2026-12-31 仅 Solar Mini 4.5）",
        signup_url="https://portal.nousresearch.com",
        notes="开通免费档可能要求绑卡（$0 结账不扣费）；免费名单轮换很快，刷新目录可自动发现新 :free 模型。国内连通性因网络而异。",
        models=("upstage/solar-mini-4-5:free",),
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

    # ---------------- 国际 · 真免费（v0.7 新增，2026-12-31 核查） ----------------
    Provider(
        id="zai", name="Z.ai 智谱国际站", region="INTL", tier="free",
        base_url="https://api.z.ai/api/paas/v4", api_key_env="ZAI_API_KEY",
        default_model="glm-4.7-flash", model_env="ZAI_MODEL",
        free_quota="Flash 系列免费（输入/输出/缓存均 ¥0 口径）：约 1 次/秒、约 1,000 次/天（第三方口径）",
        signup_url="https://z.ai",
        notes="与国内 BigModel 是两套账号/key，不通用；GLM-5.3-Flash 在国际站为付费，不要误选。国内连通性因网络而异。",
        models=("glm-4.7-flash", "glm-4.5-flash", "glm-4.6v-flash"),
    ),
    Provider(
        id="kilo", name="Kilo Gateway", region="INTL", tier="free",
        base_url="https://ai-gateway.kilo.ai/api/v1", api_key_env="KILO_API_KEY",
        default_model="kilo-auto/free", model_env="KILO_MODEL",
        free_quota="免费模型轮换（2026-12-30 共 13 个）：匿名或带 key 均可，约 200 次/小时/IP",
        signup_url="https://kilo.ai",
        notes="⚠️ 免费端点可能记录提示词用于评估/训练，敏感内容勿发；免费名单轮换，以 /models 为准。国内连通性因网络而异。",
        models=("kilo-auto/free", "nvidia/nemotron-3-ultra-550b-a55b:free", "nvidia/nemotron-3.5-lightning:free", "nvidia/nemotron-3.5-super-vl:free", "reflection/beam-free"),
        privacy_note="⚠️ 免费端点可能记录提示词：敏感资料不要发进去，只作备用通道", backup_only=True,
    ),
    Provider(
        id="vercel", name="Vercel AI Gateway", region="INTL", tier="free",
        base_url="https://ai-gateway.vercel.sh/v1", api_key_env="VERCEL_AI_GATEWAY_API_KEY",
        default_model="nvidia/nemotron-3.5-lightning-free", model_env="VERCEL_MODEL",
        free_quota="每月 $5 免费额度（仅限 Free-Tier-eligible 模型子集）；一旦购买额度，免费额度永久停止",
        signup_url="https://vercel.com/ai-gateway",
        notes="是否需绑卡各来源冲突，以注册页为准；eligible 名单轮换，选模型前看控制台标价。国内连通性因网络而异。",
        models=("nvidia/nemotron-3.5-lightning-free", "recursive/flint-v1.1", "zai/glm-4.7-flash"),
    ),
    Provider(
        id="requesty", name="Requesty", region="INTL", tier="free",
        base_url="https://router.requesty.ai/v1", api_key_env="REQUESTY_API_KEY",
        default_model="nvidia/nemotron-3-ultra-550b-a55b", model_env="REQUESTY_MODEL",
        free_quota="免费档 $0 无需绑卡：新组织约 200 次/天、20 RPM，仅免费模型",
        signup_url="https://requesty.ai",
        notes="NVIDIA 端点标注可能用于训练，Gemma 端点未标注；敏感内容自行斟酌。国内连通性因网络而异。",
        models=("nvidia/nemotron-3-ultra-550b-a55b", "nvidia/nemotron-3.5-lightning-30b-a3b", "google/gemma-4-31b-it", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"),
    ),
    Provider(
        id="llm7", name="LLM7.io", region="INTL", tier="free",
        base_url="https://api.llm7.io/v1", api_key_env="LLM7_API_KEY",
        default_model="gpt-oss:120b", model_env="LLM7_MODEL",
        free_quota="⚠️ 免费额度已不再公布（2026-12-04 核查限额页 404）：小模型集匿名/免费 token 可用，随时可能取消",
        signup_url="https://llm7.io",
        notes="额度口径冲突（100k–100 万 tokens/天均有说法），只当兜底；国内连通性因网络而异。",
        models=("gpt-oss:120b", "gpt-oss:20b", "gemma-3-27b"),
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
        models=("qwen3.8-max", "qwen3.8-flash"),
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
        default_model="hy4-flash",
        model_env="TOKENHUB_MODEL",
        free_quota="试用：约 1M tokens/模型（2026-12-31 前领取）；hunyuan-lite 永久免费",
        signup_url="https://cloud.tencent.com",
        notes="新人包每模型 100 万 Tokens、领取截止 2026-12-31，需冻结账户余额；lele 无余额已决定不领——只登记通道不催领。hunyuan-lite 永久免费不限量（QPS 5）。",
        models=("hy4-flash", "hunyuan-lite"),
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
        models=("kimi-k3.1-pro", "kimi-k3", "kimi-k2.7-code"),
    ),
    Provider(
        id="qianfan",
        name="百度千帆 ERNIE",
        region="CN",
        tier="trial",
        base_url="https://qianfan.baidubce.com/v2",
        api_key_env="QIANFAN_API_KEY",
        default_model="DeepSeek-V3.1-250821",
        model_env="QIANFAN_MODEL",
        free_quota="试用：17 个指定模型各 100 万 tokens，3 个月（首次开通自动发放）",
        signup_url="https://console.bce.baidu.com/qianfan",
        notes="国内直连，需实名；只有指定模型免费，表外模型按量计费，额度用完注意防扣费；部分旧模型已下线，以控制台为准。",
        models=("DeepSeek-V3.1-250821", "Qwen3-Coder-480B-A35B-Instruct", "Qwen3-235B-A22B-Instruct-2507", "Kimi-K2-Instruct", "DeepSeek-R1-250528", "ERNIE-4.5-Turbo-128K"),
    ),
    Provider(
        id="minimax",
        name="MiniMax",
        region="CN",
        tier="trial",
        base_url="https://api.minimaxi.com/v1",
        api_key_env="MINIMAX_API_KEY",
        default_model="MiniMax-M3",
        model_env="MINIMAX_MODEL",
        free_quota="试用：新用户约 ¥15 体验金（约 60 天，以控制台为准）",
        signup_url="https://platform.minimaxi.com",
        notes="国内直连；无永久免费层，体验金用完自动转按量计费，不想付费就不要充值。",
        models=("MiniMax-M3", "MiniMax-M3.1-Flash", "MiniMax-M2.7"),
    ),
    Provider(
        id="scaleway",
        name="Scaleway Generative APIs",
        region="INTL",
        tier="trial",
        base_url="https://api.scaleway.ai/v1",
        api_key_env="SCALEWAY_API_KEY",
        default_model="qwen3.5-397b-a17b",
        model_env="SCALEWAY_MODEL",
        free_quota="试用：一次性 100 万 tokens（全模型共享）",
        signup_url="https://console.scaleway.com",
        notes="注册需绑卡；额度用完自动按量扣费，务必留意。欧洲节点，国内连通性因网络而异。",
        models=("qwen3.5-397b-a17b", "qwen3-235b-a22b-instruct-2507", "qwen3.8-27b", "qwen3.6-35b-a3b", "deepseek-v4-flash-0731"),
    ),
    Provider(
        id="cerebras",
        name="Cerebras",
        region="INTL",
        tier="trial",
        base_url="https://api.cerebras.ai/v1",
        api_key_env="CEREBRAS_API_KEY",
        default_model="gpt-oss-120b",
        model_env="CEREBRAS_MODEL",
        free_quota="试用：绑卡后 $5 额度，30 天有效（无永久免费层）",
        signup_url="https://cloud.cerebras.ai",
        notes="需绑卡才发额度；速度极快。额度用完停服/转付费以控制台为准。国内连通性因网络而异。",
        models=("gpt-oss-120b", "qwen-3.8-27b", "inkling-2-small"),
    ),

    # ---------------- 试用额度（v0.7 新增，2026-12-31 核查） ----------------
    Provider(
        id="baichuan", name="百川智能 Baichuan", region="CN", tier="trial",
        base_url="https://api.baichuan-ai.com/v1", api_key_env="BAICHUAN_API_KEY",
        default_model="Baichuan4-Turbo", model_env="BAICHUAN_MODEL",
        free_quota="试用：新用户 ¥80 赠金，3 个月有效（官方折算约 1,000 万 Baichuan2-Turbo tokens）",
        signup_url="https://platform.baichuan-ai.com",
        notes="国内直连；赠金用完转按量计费，不想付费不要充值；医疗模型见医疗类。",
        models=("Baichuan4-Turbo", "Baichuan4-Air", "Baichuan4"),
    ),
    Provider(
        id="baidu-aistudio", name="百度 AI Studio 星河社区", region="CN", tier="trial",
        base_url="https://aistudio.baidu.com/llm/lmapi/v3", api_key_env="BAIDU_AISTUDIO_API_KEY",
        default_model="ernie-4.5-turbo-128k-preview", model_env="BAIDU_AISTUDIO_MODEL",
        free_quota="试用：每位开发者 100 万 tokens（千帆后端，OpenAI 兼容）",
        signup_url="https://aistudio.baidu.com/account/accessToken",
        notes="国内直连；token 在 AI Studio 账号页获取；额度用完注意防扣费。生图模型见图像生成类。",
        models=("ernie-4.5-turbo-128k-preview", "ernie-5.0-thinking-preview", "ernie-4.5-turbo-vl", "deepseek-r1"),
    ),
    Provider(
        id="mimo", name="小米 MiMo", region="CN", tier="trial",
        base_url="https://api.xiaomimimo.com/v1", api_key_env="MIMO_API_KEY",
        default_model="mimo-v2.6-flash", model_env="MIMO_MODEL",
        free_quota="试用：实名后新客 ¥5 赠金，40 天有效（另有邀请体验金）",
        signup_url="https://platform.xiaomimimo.com",
        notes="国内直连；MiMo-V2.6-Pro 为 1.02T 旗舰/1M 上下文、权重 MIT 开源；按量 key 与 Token Plan key 前缀/地址不通用，填错报 401；赠金小，用完转付费。",
        models=("mimo-v2.6-flash", "mimo-v2.6-pro", "mimo-v2.6-pro-ultraspeed"),
    ),
    Provider(
        id="huawei-maas", name="华为云 ModelArts Studio MaaS", region="CN", tier="trial",
        base_url="https://api.modelarts-maas.com/openai/v1", api_key_env="HUAWEI_MAAS_API_KEY",
        default_model="openpangu-2.0-flash", model_env="HUAWEI_MAAS_MODEL",
        free_quota="试用：新用户预置模型免费 tokens（口径冲突：约 100 万/模型 或 200 万/账号·服务，以控制台为准）",
        signup_url="https://console.huaweicloud.com/modelarts",
        notes="国内直连；预置服务仅西南-贵阳一区域；额度用完注意防扣费。",
        models=("openpangu-2.0-flash", "openpangu-2.0-pro", "DeepSeek-V4-Flash"),
    ),
    Provider(
        id="kingsoft-starflow", name="金山云星流 StarFlow", region="CN", tier="trial",
        base_url="https://kspmas.ksyun.com/v1", api_key_env="KINGSOFT_STARFLOW_API_KEY",
        default_model="", model_env="KINGSOFT_STARFLOW_MODEL",
        free_quota="试用：每个文本/视觉模型首次开通赠 100 万 tokens（160+ 模型：MiMo/GLM/DeepSeek/Qwen/MiniMax 等）",
        signup_url="https://www.ksyun.com",
        notes="国内直连；模型 ID 以星流模型广场已开通模型为准，填 KINGSOFT_STARFLOW_MODEL；赠额用完后付费按量，留意账单。",
    ),
    Provider(
        id="qiniu", name="七牛云 AI 推理", region="CN", tier="trial",
        base_url="https://api.qnaigc.com/v1", api_key_env="QINIU_API_KEY",
        default_model="deepseek/deepseek-v4.1-flash", model_env="QINIU_MODEL",
        free_quota="试用：Conatus 每日免费约 1 亿 Token 活动 2026-12-31 停调（需实名）；另有 300 万 tokens 共享包，以控制台为准",
        signup_url="https://www.qiniu.com/products/ai-token-api",
        notes="国内直连；50+ 主流模型；Conatus 每日免费活动 2026-12-31 停调、需实名认证，额度用尽直接拒绝不扣费（以控制台为准）；其余额度用完转按量计费，留意账单。",
        models=("deepseek/deepseek-v4.1-flash", "z-ai/glm-5.4", "moonshotai/kimi-k3.1-pro", "qwen/qwen4-max"),
    ),
    Provider(
        id="ppio", name="PPIO 派欧云", region="CN", tier="trial",
        base_url="https://api.ppio.com/openai/v1", api_key_env="PPIO_API_KEY",
        default_model="deepseek/deepseek-v4.1-flash", model_env="PPIO_MODEL",
        free_quota="试用：新用户约 ¥5 体验金（第三方口径，以控制台为准）",
        signup_url="https://ppio.com",
        notes="国内直连；DeepSeek/Qwen/GLM/Kimi 等托管；体验金用完转按量计费。",
        models=("deepseek/deepseek-v4.1-flash", "deepseek/deepseek-v4-pro", "zai-org/glm-5.3"),
    ),
    Provider(
        id="opencsg", name="OpenCSG 传神社区", region="CN", tier="trial",
        base_url="https://opencsg.com/aigateway/v1", api_key_env="OPENCSG_API_KEY",
        default_model="deepseek-v4.1-flash-1214", model_env="OPENCSG_MODEL",
        free_quota="试用：新用户赠 50 额度（单位/有效期/能否用于 API 官方未说明，待核实；另有黑客松 Token 券）",
        signup_url="https://opencsg.com",
        notes="国内直连；目录内暂无标价 0 的对话模型，赠额能否抵扣以控制台为准；不想付费不要充值。",
        models=("deepseek-v4.1-flash-1214", "glm-5.2", "kimi-k2.5"),
    ),
    Provider(
        id="inception", name="Inception Labs Mercury", region="INTL", tier="trial",
        base_url="https://api.inceptionlabs.ai/v1", api_key_env="INCEPTION_API_KEY",
        default_model="mercury-3", model_env="INCEPTION_MODEL",
        free_quota="试用：新账号一次性 1 亿 tokens（全模型共享），无需绑卡，1,000 RPM",
        signup_url="https://platform.inceptionlabs.ai",
        notes="扩散式 LLM，1M 上下文、速度极快（官方口径约 1000 tok/s）；有追踪站称厂商可用性待复核，以官网为准。国内连通性因网络而异。",
        models=("mercury-3", "mercury-2.5"),
    ),
    Provider(
        id="lightning", name="Lightning AI Model APIs", region="INTL", tier="trial",
        base_url="https://lightning.ai/api/v1", api_key_env="LIGHTNING_API_KEY",
        default_model="glm-5.3", model_env="LIGHTNING_MODEL",
        free_quota="试用：新账号最高 4,000 万免费 tokens（15 RPM、12 万 tokens/分钟；注册送 5 credits，绑卡再送 25，12 个月过期）",
        signup_url="https://lightning.ai",
        notes="一 key 跨 DeepSeek/GLM/GPT/Claude/Gemini 等（闭源模型扣 credits 更快）；需手机验证。国内连通性因网络而异。",
        models=("glm-5.3", "lightning-ai/gpt-oss-120b"),
    ),
    Provider(
        id="fireworks", name="Fireworks AI", region="INTL", tier="trial",
        base_url="https://api.fireworks.ai/inference/v1", api_key_env="FIREWORKS_API_KEY",
        default_model="accounts/fireworks/models/glm-5p3-flash", model_env="FIREWORKS_MODEL",
        free_quota="试用：一次性 $1 starter credit；无支付方式时 10 RPM，额度耗尽且未绑卡会停服",
        signup_url="https://fireworks.ai",
        notes="托管 Kimi/DeepSeek/GLM/Qwen 等开源强模型，模型 ID 以控制台为准。国内连通性因网络而异。",
        models=("accounts/fireworks/models/glm-5p3-flash",),
    ),
    Provider(
        id="telnyx", name="Telnyx Inference", region="INTL", tier="trial",
        base_url="https://api.telnyx.com/v2/ai/openai", api_key_env="TELNYX_API_KEY",
        default_model="zai-org/GLM-5.3-Flash", model_env="TELNYX_MODEL",
        free_quota="试用：新账号 $5 测试额度（口径冲突：另有 100 万 tokens/月说法未见于定价页，以账单为准）",
        signup_url="https://telnyx.com",
        notes="自有 GPU 托管开源强模型、零数据保留口径；试用账号限 1 个 key。国内连通性因网络而异。",
        models=("zai-org/GLM-5.3-Flash", "Kimi-K3.1-Pro", "DeepSeek-V4.1-Flash-1017"),
    ),
    Provider(
        id="ai21", name="AI21 Labs Jamba", region="INTL", tier="trial",
        base_url="https://api.ai21.com/studio/v1", api_key_env="AI21_API_KEY",
        default_model="jamba-large", model_env="AI21_MODEL",
        free_quota="试用：新账号 $10 额度，无需绑卡（有效期口径冲突：官网 7 天 / 文档 3 个月）",
        signup_url="https://studio.ai21.com",
        notes="Jamba 为 SSM-Transformer 混合架构、256K 上下文；国内直连通常不可用，看网络。",
        models=("jamba-large", "jamba-mini"),
    ),
    Provider(
        id="byteplus", name="BytePlus ModelArk（字节国际站）", region="INTL", tier="trial",
        base_url="https://ark.ap-southeast.bytepluses.com/api/v3", api_key_env="BYTEPLUS_API_KEY",
        default_model="", model_env="BYTEPLUS_MODEL",
        free_quota="试用：每个语言模型 50 万免费 tokens（合计逾 1,000 万；视觉 200 万/模型），可开 Free Tokens Only 防扣费",
        signup_url="https://ai.byteplus.com/ark",
        notes="Seed/DeepSeek/GLM 等；注册可能需绑卡/企业信息，资格以控制台为准；模型 ID 在控制台开通后填 BYTEPLUS_MODEL。国内连通性因网络而异。",
    ),
    # ---------------- 顶级模型（自备 Key，无免费 API，默认不自动调用） ----------------
    Provider(
        id="openai", name="OpenAI GPT（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://api.openai.com/v1", api_key_env="OPENAI_API_KEY",
        default_model="gpt-6.3-astra", model_env="OPENAI_MODEL",
        free_quota="无免费 API：付费按量（旗舰约 $8/$40 每百万 tokens）",
        signup_url="https://platform.openai.com/api-keys",
        notes="顶级模型没有正规免费 API。填你自己的官方 Key 后手动点选才调用；自动选择默认不碰它，绝不默认产生费用。国内连通性因网络而异。",
        models=("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-luna"),
    ),
    Provider(
        id="anthropic", name="Anthropic Claude（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://api.anthropic.com/v1", api_key_env="ANTHROPIC_API_KEY",
        default_model="claude-opus-5-6", model_env="ANTHROPIC_MODEL",
        free_quota="无免费 API：付费按量（Opus 约 $4/$20 每百万 tokens）",
        signup_url="https://console.anthropic.com",
        notes="顶级模型没有正规免费 API。走 Anthropic 官方 OpenAI 兼容层；填自己的官方 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("claude-opus-5-6", "claude-sonnet-5-6"),
    ),
    Provider(
        id="gemini-pro", name="Google Gemini Pro（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        api_key_env="GEMINI_PRO_API_KEY",
        default_model="gemini-4-carbon", model_env="GEMINI_PRO_MODEL",
        free_quota="Pro/旗舰无免费层：付费按量（Flash 免费层见国际免费组）",
        signup_url="https://aistudio.google.com/apikey",
        notes="⚠️ 中国大陆不在支持地区内。填自己的官方 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("gemini-4-carbon", "gemini-4-neon"),
    ),
    Provider(
        id="xai", name="xAI Grok（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://api.x.ai/v1", api_key_env="XAI_API_KEY",
        default_model="grok-4.7", model_env="XAI_MODEL",
        free_quota="无免费层：预付费按量（旗舰约 $2/$6 每百万 tokens）",
        signup_url="https://console.x.ai",
        notes="填自己的官方 Key 后手动点选才调用，自动选择默认不碰它。国内连通性因网络而异。",
        models=("grok-4.7", "grok-4.3"),
    ),
    Provider(
        id="deepseek", name="DeepSeek 旗舰（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://api.deepseek.com", api_key_env="DEEPSEEK_API_KEY",
        default_model="deepseek-v4-pro", model_env="DEEPSEEK_MODEL",
        free_quota="官方无免费 API 层：预付费按量（Pro 峰时约 $1.32/$3.96 每百万 tokens）",
        signup_url="https://platform.deepseek.com",
        notes="国内直连。DeepSeek 模型也可经魔搭/OVH/千帆等免费渠道用；官方旗舰填自己的 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("deepseek-v4-pro", "deepseek-flash"),
    ),
    Provider(
        id="qwen-max", name="阿里 Qwen Max（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key_env="QWEN_MAX_API_KEY", default_model="qwen4-max", model_env="QWEN_MAX_MODEL",
        free_quota="无免费 API：付费按量（Qwen4 Max 约 $1.50/$4.50 每百万 tokens；新用户试用见试用组百炼）",
        signup_url="https://bailian.console.aliyun.com",
        notes="国内直连。填自己的百炼 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("qwen4-max",),
    ),
    Provider(
        id="glm-flagship", name="智谱 GLM 旗舰（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        api_key_env="GLM_FLAGSHIP_API_KEY", default_model="glm-5.4", model_env="GLM_FLAGSHIP_MODEL",
        free_quota="旗舰无免费：付费按量（GLM-5.4 约 $1.40/$4.40 每百万 tokens；Flash 免费见国内免费组）",
        signup_url="https://open.bigmodel.cn",
        notes="国内直连。填自己的智谱 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("glm-5.4", "glm-5.3-flash"),
    ),
    Provider(
        id="kimi-flagship", name="月之暗面 Kimi 旗舰（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://api.moonshot.cn/v1",
        api_key_env="KIMI_FLAGSHIP_API_KEY", default_model="kimi-k3.1-pro", model_env="KIMI_FLAGSHIP_MODEL",
        free_quota="无免费层：付费按量（K3.1 Pro 约 $2/$10 每百万 tokens；体验券见试用组）",
        signup_url="https://platform.moonshot.cn",
        notes="国内直连，1M 长上下文。填自己的 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("kimi-k3.1-pro",),
    ),
    Provider(
        id="minimax-flagship", name="MiniMax 旗舰（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://api.minimaxi.com/v1",
        api_key_env="MINIMAX_FLAGSHIP_API_KEY", default_model="MiniMax-M4", model_env="MINIMAX_FLAGSHIP_MODEL",
        free_quota="无免费永久层：付费按量（M4 约 $0.80/$3.10 每百万 tokens；体验金见试用组）",
        signup_url="https://platform.minimaxi.com",
        notes="国内直连。填自己的 Key 后手动点选才调用，自动选择默认不碰它。M4 型号以控制台为准。",
        models=("MiniMax-M4",),
    ),
    Provider(
        id="doubao", name="字节豆包 Seed（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://ark.cn-beijing.volces.com/api/v3",
        api_key_env="DOUBAO_API_KEY", default_model="doubao-seed-2-2-turbo-261215", model_env="DOUBAO_MODEL",
        free_quota="无免费 API：付费按量（Seed-2.2-turbo 约 ¥3/¥15 每百万 tokens）",
        signup_url="https://console.volcengine.com/ark",
        notes="国内直连，需在火山方舟开通模型。填自己的 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("doubao-seed-2-2-turbo-261215", "doubao-seed-2-1-pro-260628"),
    ),
    Provider(
        id="ernie-flagship", name="百度文心 ERNIE（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://qianfan.baidubce.com/v2",
        api_key_env="ERNIE_FLAGSHIP_API_KEY", default_model="ernie-5.5-flash-preview", model_env="ERNIE_FLAGSHIP_MODEL",
        free_quota="无免费 API：付费按量（ERNIE-5.5-Flash-Preview 约 ¥2/¥8 每百万 tokens；试用额度见试用组千帆）",
        signup_url="https://console.bce.baidu.com/qianfan",
        notes="国内直连。填自己的千帆 Key 后手动点选才调用，自动选择默认不碰它。",
        models=("ernie-5.5-flash-preview",),
    ),
    Provider(
        id="hunyuan-flagship", name="腾讯混元 Hy4（顶级·自备 Key）", region="CN", tier="premium",
        base_url="https://tokenhub.tencentmaas.com/v1",
        api_key_env="HUNYUAN_FLAGSHIP_API_KEY", default_model="hy4", model_env="HUNYUAN_FLAGSHIP_MODEL",
        free_quota="旗舰无免费：付费按量（Hy4 约 ¥6/¥18 每百万 tokens；新人包/Lite 免费见试用组）",
        signup_url="https://cloud.tencent.com",
        notes="国内直连。填自己的 TokenHub Key 后手动点选才调用，自动选择默认不碰它。模型 ID 以控制台为准。",
        models=("hy4", "hy4-flash"),
    ),
    Provider(
        id="mistral", name="Mistral Large（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://api.mistral.ai/v1",
        api_key_env="MISTRAL_API_KEY", default_model="mistral-large-4-0", model_env="MISTRAL_MODEL",
        free_quota="无免费 API（2026-11 起免费档不含 API）：付费按量（Large 4 约 $0.70/$2.10 每百万 tokens）",
        signup_url="https://console.mistral.ai",
        notes="填自己的官方 Key 后手动点选才调用，自动选择默认不碰它。国内连通性因网络而异。",
        models=("mistral-large-4-0",),
    ),
    Provider(
        id="llama", name="Meta Llama（顶级·自备 Key）", region="INTL", tier="premium",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="LLAMA_API_KEY", default_model="meta-llama/llama-4-maverick", model_env="LLAMA_MODEL",
        free_quota="Meta 无免费官方 API：经 OpenRouter 正规付费渠道（约 $0.35/$1.00 每百万 tokens）",
        signup_url="https://openrouter.ai/keys",
        notes="Llama 4 Maverick 经 OpenRouter 调用，填自己的 OpenRouter Key 后手动点选才调用，自动选择默认不碰它。Meta Muse 官方 API 接口待核实，未接入。",
        models=("meta-llama/llama-4-maverick",),
    ),
)

# v0.6 全类别接入：聊天之外的 30 个类别（多模态/生图/视频/语音/…/生理信号），
# 注册表数据在 extra_providers.py；同厂多类别共用 Key，自动选择只用 chat 类。
from .extra_providers import EXTRA_PROVIDER_SPECS as _EXTRA_SPECS

# v0.8 动态帖子补接入：SCNet（聊天试用）+ E2B（代码沙箱类别）
PROVIDERS = PROVIDERS + (
    Provider(
        id="scnet", name="SCNet 国家超算互联网", region="CN", tier="trial",
        base_url="https://api.scnet.cn/api/llm/v1", api_key_env="SCNET_API_KEY",
        default_model="", model_env="SCNET_MODEL",
        free_quota="试用：新用户赠约 1000 万 Token，领取截止 2026-12-31（以控制台为准）",
        signup_url="https://www.scnet.cn",
        notes="国内直连；⚠️ 赠额用完后自动扣现金余额，防扣费：不用就不要充值、留意账单；模型 ID 以控制台为准填 SCNET_MODEL，接口域名以控制台为准。",
    ),
    Provider(
        id="e2b", name="E2B 代码沙箱", region="INTL", tier="trial",
        base_url="https://api.e2b.app", api_key_env="E2B_API_KEY",
        default_model="base", model_env="E2B_MODEL",
        free_quota="试用：免费档一次性约 100 美元沙箱额度（以官网为准）",
        signup_url="https://e2b.dev",
        notes="代码沙箱类别（不是聊天模型）：云端隔离运行代码；⚠️ 一次性额度，部分账号需 5 美元卡验证且不可退，介意就不要绑卡。",
        models=("base",), category="代码", api_kind="media",
    ),
)
PROVIDERS = PROVIDERS + tuple(Provider(**spec) for spec in _EXTRA_SPECS)

# 前台类别分组（顺序即展示顺序）
CATEGORIES: tuple[str, ...] = (
    "聊天", "多模态", "图像生成", "视频生成", "语音", "代码", "推理",
    "向量检索", "3D生成", "音乐生成", "数字人", "文档", "翻译", "智能体",
    "世界模型", "具身机器人", "科学", "天气", "医疗法律金融", "端侧小模型",
    "网络安全", "时间序列", "决策", "全模态实时", "脑机神经", "触觉力觉",
    "空间智能", "自动驾驶", "嗅觉", "味觉", "生理信号",
)

PROVIDERS_BY_ID: dict[str, Provider] = {p.id: p for p in PROVIDERS}
DEFAULT_ORDER: tuple[str, ...] = tuple(p.id for p in PROVIDERS)

# 明确不接入：没有免费 API（或已退役）。见 docs/FREE_MODELS.md。
EXCLUDED_PROVIDERS: tuple[str, ...] = (
    "阶跃星辰 StepFun 官方", "Mistral 官方（2026-11 起免费档不含 API）",
    "Together AI", "GitHub Models（已退役）",
    "OpenCode Zen 免费模型（限官方客户端内使用，外部调用属绕过限制，不接入）",
    "ChatAnywhere 等第三方中转/共享 key 站（逆向代理性质，不接入）",
    "Hugging Face 免费账号（无月度免费额度）",
)

# 前台模型目录分组（顺序即展示顺序）
MODEL_GROUPS: tuple[str, ...] = ("国内免费", "国际免费", "试用额度", "顶级模型（自备 Key）")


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
                "category": provider.category,
                "api_kind": provider.api_kind,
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
        if pid and pid not in seen and (pid in PROVIDERS_BY_ID or pid in ("custom", "guangshu-local")):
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
    client = LLMClient(api_key=api_key, base_url=base_url, model=model,
                       allow_anonymous=provider.key_optional,
                       auth_header=provider.auth_header)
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
        catalog=None,
    ):
        # _base_env 是真实环境变量；settings_store 是网页设置保存的本地配置
        # （data/config.json）。有效配置 = 文件配置打底、环境变量优先覆盖，
        # 每次访问 env 时现合并，网页刚保存的 key 立刻生效、无需重启。
        self._base_env: dict = dict(os.environ if env is None else env)
        self.settings_store = settings_store
        # v0.4 模型目录（catalog.ModelCatalog）：自动发现的新免费模型
        # 参与自动选择；为 None 时用内置目录，行为与 v0.3 一致。
        self.catalog = catalog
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

    def _local_provider(self) -> Provider | None:
        """训练好的「光枢大模型」本地服务（v0.4），可选接入自动选择。

        设置 GUANGSHU_LOCAL_BASE_URL（如 http://127.0.0.1:11434/v1，
        Ollama / vLLM / llama.cpp 的 OpenAI-compatible 接口）后出现，
        排在自动选择最前面：自己的模型优先，失败再切免费云端模型。
        本地服务通常不需要 key，GUANGSHU_LOCAL_API_KEY 可选。
        """
        env = self.env
        base = (env.get("GUANGSHU_LOCAL_BASE_URL")
                or env.get("XINYANG_LOCAL_BASE_URL") or "").strip()
        if not base:
            return None
        model = (env.get("GUANGSHU_LOCAL_MODEL")
                 or env.get("XINYANG_LOCAL_MODEL") or "").strip() \
            or "guangshu"
        return Provider(
            id="guangshu-local",
            name="光枢大模型（本地自研）",
            region="LOCAL",
            tier="free",
            base_url=base.rstrip("/"),
            api_key_env="GUANGSHU_LOCAL_API_KEY",
            default_model=model,
            model_env="GUANGSHU_LOCAL_MODEL",
            free_quota="本地运行，完全免费、数据不出本机",
            signup_url="",
            notes="微调训练见 docs/TRAINING.md 与 docs/FREE_GPU_TRAINING.md。",
            models=(model,),
        )

    def _build_order(self) -> list[str]:
        raw = self.env.get("XINYANG_PROVIDER_ORDER")
        order = parse_order(raw)
        if self._local_provider() is not None:
            order.insert(0, "guangshu-local")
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
        if provider_id == "guangshu-local":
            return self._local_provider()
        return PROVIDERS_BY_ID.get(provider_id)

    def known_provider_ids(self) -> list[str]:
        ids = list(DEFAULT_ORDER)
        if self._custom_provider() is not None:
            ids.insert(0, "custom")
        if self._local_provider() is not None:
            ids.insert(0, "guangshu-local")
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
            if provider is not None and provider.api_kind == "chat" and (
                    provider.is_configured(self.env)
                    or provider.id == "guangshu-local"):
                result.append(provider)
        return result

    @property
    def premium_auto_enabled(self) -> bool:
        """顶级（付费自备 Key）模型是否允许进入自动选择；默认关，
        只有用户显式设置 XINYANG_PREMIUM_AUTO=1 才开启，绝不默认产生费用。"""
        return (self.env.get("XINYANG_PREMIUM_AUTO") or "").strip().lower() in ("1", "true", "yes")

    @property
    def configured_count(self) -> int:
        # 按 Key 去重计数：同一家多类别共用一个 Key 只算一家
        return len({p.api_key_env for p in self.configured_providers()})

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
            item = provider.status(
                env, cooling_down=self._cooling_down(pid),
                key_source=self.key_source(provider),
            )
            if pid == "guangshu-local":
                item["configured"] = True  # 本地服务不需要 key
                item["group"] = "本地自研"
                item["models"] = provider.catalog_models()
            elif self.catalog is not None and pid in PROVIDERS_BY_ID:
                item["models"] = self.catalog.models_for(provider)
            items.append(item)
        return items

    # ---------------- 网页设置（一键配置） ----------------
    def settings_status(self) -> list[dict]:
        """设置面板用的全部 provider 状态：绝不含 key 明文，只回 configured/来源。"""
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
        if provider.api_kind != "chat":
            return {"provider": provider.id, "provider_name": provider.name,
                    "model": provider.model(env), "ok": False,
                    "error": f"{provider.category}类为专用/本地/暂无公开接口，"
                             "不做聊天连通测试；Key 已保存即完成接入登记"}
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

    def _auto_model(self, provider: Provider, env: Mapping) -> str:
        """自动选择时该家用哪个模型：用户显式配置的模型优先；
        否则用目录里当前最强的免费模型（新强大模型自动更换到首选）。"""
        pinned = (env.get(provider.model_env) or "").strip()
        if pinned:
            return pinned
        if self.catalog is not None and provider.id in PROVIDERS_BY_ID:
            best = self.catalog.best_model(provider)
            if best:
                return best
        return provider.model(env)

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
            candidates = []
            seen_keys = set()
            for p in self.configured_providers():
                if self._cooling_down(p.id):
                    continue
                if p.tier == "premium" and not self.premium_auto_enabled:
                    continue
                if p.api_key_env in seen_keys:
                    continue  # 同一家多类别共用 Key，自动选择只试一次
                seen_keys.add(p.api_key_env)
                candidates.append(p)
            # 备用通道（如会记录请求内容的 AMD）排最后
            candidates.sort(key=lambda p: (p.tier == "trial", p.backup_only))
            if not candidates:
                if self.is_configured:
                    raise GatewayError(
                        "没有可自动调用的免费模型（已配置的都在冷却中，"
                        "或只配了顶级自备 Key 模型——顶级模型请手动点选，"
                        "自动选择默认不产生费用）")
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
            if provider.api_kind != "chat":
                kind_note = {
                    "media": "是专用生成/处理接口，不是聊天接口",
                    "local": "是开源权重，需本地自部署后经本地服务接入",
                    "info": "暂无公开 API，仅登记研究进展",
                }.get(provider.api_kind, "不是聊天接口")
                raise GatewayError(
                    f"{provider.name}（{provider.category}类）{kind_note}，"
                    "不能直接聊天；目录与 Key 已接入，"
                    "聊天请用自动选择或聊天类模型")
            # 点名了具体模型时，即使该家没有默认模型也算配置可用
            usable = provider.id == "guangshu-local" \
                or provider.is_configured(env) or bool(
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
                else self._auto_model(provider, env)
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
