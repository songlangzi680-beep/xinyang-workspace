"""v0.2 免费模型网关测试：注册表、顺序、fallback、熔断、降级。

全部用假传输层，不发任何真实网络请求、不需要真实 key。
"""
import json
import unittest

from xinyang_agent.agent import Agent
from xinyang_agent.llm import LLMError
from xinyang_agent.memory import Memory
from xinyang_agent.providers import (
    DEFAULT_ORDER,
    EXCLUDED_PROVIDERS,
    PROVIDERS,
    PROVIDERS_BY_ID,
    GatewayError,
    ModelGateway,
    parse_order,
)
from xinyang_agent.server import handle_chat_payload

FREE_IDS = [
    "bigmodel", "longcat", "modelscope", "siliconflow", "spark",  # 国内真免费
    "amd-token-factory", "dots", "sensenova", "ant-ling",  # v0.7 国内真免费
    "unisound", "moark", "streamlake",
    "openrouter", "groq", "cloudflare", "sambanova",  # 国际真免费
    "cohere", "nvidia", "ovh", "nous", "gemini",
    "zai", "kilo", "vercel", "requesty", "llm7",  # v0.7 国际真免费
]
TRIAL_IDS = ["dashscope", "ark", "tokenhub", "moonshot",
             "qianfan", "minimax", "scaleway", "cerebras",
             # v0.7 试用额度
             "baichuan", "baidu-aistudio", "mimo", "huawei-maas",
             "kingsoft-starflow", "qiniu", "ppio", "opencsg",
             "inception", "lightning", "fireworks", "telnyx", "ai21",
             "byteplus"]
PREMIUM_IDS = ["openai", "anthropic", "gemini-pro", "xai", "deepseek",
               "qwen-max", "glm-flagship", "kimi-flagship", "minimax-flagship",
               "doubao", "ernie-flagship", "hunyuan-flagship", "mistral", "llama"]


def ok_transport(reply="免费模型的回复", calls=None):
    def transport(provider, api_key, base_url, model, messages):
        if calls is not None:
            calls.append((provider.id, model, base_url))
        return reply
    return transport


class RegistryTest(unittest.TestCase):
    def test_default_order_cn_free_then_intl_free_then_trial(self):
        chat_ids = FREE_IDS + TRIAL_IDS + PREMIUM_IDS
        self.assertEqual(list(DEFAULT_ORDER[:len(chat_ids)]), chat_ids)
        self.assertGreater(len(DEFAULT_ORDER), len(chat_ids))  # v0.6 全类别

    def test_tier_classification(self):
        for pid in FREE_IDS:
            self.assertEqual(PROVIDERS_BY_ID[pid].tier, "free", pid)
        for pid in TRIAL_IDS:
            self.assertEqual(PROVIDERS_BY_ID[pid].tier, "trial", pid)
        for pid in PREMIUM_IDS:
            self.assertEqual(PROVIDERS_BY_ID[pid].tier, "premium", pid)

    def test_regions(self):
        for pid in ("bigmodel", "longcat", "modelscope", "siliconflow", "spark",
                    "dashscope", "ark", "tokenhub", "moonshot", "qianfan", "minimax"):
            self.assertEqual(PROVIDERS_BY_ID[pid].region, "CN", pid)
        for pid in ("openrouter", "groq", "cloudflare", "sambanova",
                    "cohere", "nvidia", "ovh", "nous", "gemini",
                    "scaleway", "cerebras"):
            self.assertEqual(PROVIDERS_BY_ID[pid].region, "INTL", pid)

    def test_no_paid_only_providers_in_registry(self):
        names = " ".join(p.name for p in PROVIDERS).lower()
        ids = {p.id for p in PROVIDERS}
        for banned in ("stepfun",
                       "together", "huggingface",
                       "github"):
            self.assertNotIn(banned, ids)
            self.assertNotIn(banned, names)
        self.assertTrue(EXCLUDED_PROVIDERS)  # 不接入名单有记录

    def test_every_provider_has_env_and_quota(self):
        for p in PROVIDERS:
            self.assertTrue(p.api_key_env.endswith(("_API_KEY", "_API_TOKEN")), p.id)
            self.assertTrue(p.model_env.endswith("_MODEL"), p.id)
            self.assertTrue(p.free_quota, p.id)
            if p.api_kind == "chat":
                self.assertTrue(p.base_url.startswith("https://"), p.id)
            self.assertTrue(p.signup_url.startswith("https://"), p.id)

    def test_gemini_region_warning(self):
        self.assertIn("中国大陆", PROVIDERS_BY_ID["gemini"].notes)

    def test_dashscope_free_quota_only_warning(self):
        self.assertIn("Free Quota Only", PROVIDERS_BY_ID["dashscope"].notes)


class OrderParsingTest(unittest.TestCase):
    def test_empty_is_default(self):
        self.assertEqual(parse_order(""), list(DEFAULT_ORDER))
        self.assertEqual(parse_order(None), list(DEFAULT_ORDER))

    def test_custom_order_first_rest_appended(self):
        order = parse_order("openrouter, bigmodel")
        self.assertEqual(order[:2], ["openrouter", "bigmodel"])
        self.assertEqual(sorted(order), sorted(DEFAULT_ORDER))

    def test_unknown_and_duplicate_ignored(self):
        order = parse_order("groq,unknown-xyz,groq,bigmodel")
        self.assertEqual(order[:2], ["groq", "bigmodel"])
        self.assertNotIn("unknown-xyz", order)
        self.assertEqual(len(order), len(DEFAULT_ORDER))

    def test_gateway_respects_env_order(self):
        env = {
            "XINYANG_PROVIDER_ORDER": "groq,bigmodel",
            "GROQ_API_KEY": "fake-groq",
            "BIGMODEL_API_KEY": "fake-bigmodel",
        }
        calls = []
        gateway = ModelGateway(env=env, transport=ok_transport(calls=calls))
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "groq")
        self.assertEqual(calls[0][0], "groq")


class ConfiguredTest(unittest.TestCase):
    def test_no_key_nothing_configured(self):
        gateway = ModelGateway(env={})
        self.assertEqual(gateway.configured_count, 0)
        self.assertFalse(gateway.is_configured)

    def test_cloudflare_needs_account_id(self):
        only_token = ModelGateway(env={"CLOUDFLARE_API_TOKEN": "fake"})
        self.assertEqual(only_token.configured_count, 0)
        both = ModelGateway(env={
            "CLOUDFLARE_API_TOKEN": "fake",
            "CLOUDFLARE_ACCOUNT_ID": "acct123",
        })
        self.assertEqual(both.configured_count, 1)
        provider = both.configured_providers()[0]
        self.assertEqual(
            provider.resolved_base_url(both.env),
            "https://api.cloudflare.com/client/v4/accounts/acct123/ai/v1",
        )
        # 状态里不能泄露账号 ID
        self.assertNotIn("acct123", json.dumps(both.status_list()))

    def test_model_env_required_providers(self):
        # ark 没有默认模型：只有 key 还不算配置好
        gateway = ModelGateway(env={"ARK_API_KEY": "fake"})
        self.assertEqual(gateway.configured_count, 0)
        gateway = ModelGateway(env={"ARK_API_KEY": "fake", "ARK_MODEL": "ep-123"})
        self.assertEqual(gateway.configured_count, 1)
        self.assertEqual(gateway.configured_providers()[0].model(gateway.env), "ep-123")

    def test_model_env_override(self):
        gateway = ModelGateway(env={
            "BIGMODEL_API_KEY": "fake", "BIGMODEL_MODEL": "glm-4.7-flash-custom",
        })
        self.assertEqual(
            gateway.configured_providers()[0].model(gateway.env),
            "glm-4.7-flash-custom",
        )

    def test_status_never_leaks_key(self):
        secret = "sk-super-secret-value-123"
        gateway = ModelGateway(env={"BIGMODEL_API_KEY": secret,
                                    "GROQ_API_KEY": secret})
        blob = json.dumps(gateway.status_list(), ensure_ascii=False)
        self.assertNotIn(secret, blob)
        self.assertEqual(gateway.configured_count, 2)


class FallbackTest(unittest.TestCase):
    ENV = {"BIGMODEL_API_KEY": "fake-1", "MODELSCOPE_API_KEY": "fake-2",
           "OPENROUTER_API_KEY": "fake-3"}

    def test_429_falls_back_to_next(self):
        calls = []

        def transport(provider, api_key, base_url, model, messages):
            calls.append(provider.id)
            if provider.id == "bigmodel":
                raise LLMError("LLM 接口返回 429：rate limited", status=429)
            return "第二家成功"

        gateway = ModelGateway(env=dict(self.ENV), transport=transport)
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "modelscope")
        self.assertEqual(result.reply, "第二家成功")
        self.assertEqual(calls, ["bigmodel", "modelscope"])
        self.assertEqual(result.attempts[0]["provider"], "bigmodel")

    def test_5xx_and_timeout_fall_back(self):
        def transport(provider, api_key, base_url, model, messages):
            if provider.id == "bigmodel":
                raise LLMError("LLM 接口返回 503", status=503)
            if provider.id == "modelscope":
                raise LLMError("无法连接 LLM 接口：timed out")  # status=None
            return "第三家成功"

        gateway = ModelGateway(env=dict(self.ENV), transport=transport)
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "openrouter")
        self.assertEqual(len(result.attempts), 2)

    def test_only_configured_are_tried(self):
        calls = []
        gateway = ModelGateway(
            env={"OPENROUTER_API_KEY": "fake"},
            transport=ok_transport(calls=calls),
        )
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "openrouter")
        self.assertEqual([c[0] for c in calls], ["openrouter"])

    def test_all_fail_raises_with_attempts(self):
        def transport(provider, api_key, base_url, model, messages):
            raise LLMError("LLM 接口返回 429", status=429)

        gateway = ModelGateway(env=dict(self.ENV), transport=transport)
        with self.assertRaises(GatewayError) as ctx:
            gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(len(ctx.exception.attempts), 3)

    def test_cooldown_skips_429_provider(self):
        now = [1000.0]
        calls = []

        def transport(provider, api_key, base_url, model, messages):
            calls.append(provider.id)
            if provider.id == "bigmodel":
                raise LLMError("LLM 接口返回 429", status=429)
            return "ok"

        gateway = ModelGateway(
            env=dict(self.ENV), transport=transport,
            cooldown_seconds=60, clock=lambda: now[0],
        )
        gateway.chat([{"role": "user", "content": "一"}])
        calls.clear()
        # 冷却期内：auto 直接跳过 bigmodel
        result = gateway.chat([{"role": "user", "content": "二"}])
        self.assertEqual(result.provider_id, "modelscope")
        self.assertNotIn("bigmodel", calls)
        status = {s["id"]: s for s in gateway.status_list()}
        self.assertTrue(status["bigmodel"]["cooling_down"])
        # 冷却结束后再试 bigmodel（仍 429，于是又切到 modelscope）
        now[0] += 61
        calls.clear()
        gateway.chat([{"role": "user", "content": "三"}])
        self.assertEqual(calls[0], "bigmodel")

    def test_explicit_provider_bypasses_cooldown_and_order(self):
        calls = []

        def transport(provider, api_key, base_url, model, messages):
            calls.append(provider.id)
            return "指定成功"

        gateway = ModelGateway(env=dict(self.ENV), transport=transport)
        result = gateway.chat(
            [{"role": "user", "content": "你好"}], provider_id="openrouter"
        )
        self.assertEqual(result.provider_id, "openrouter")
        self.assertEqual(calls, ["openrouter"])
        self.assertEqual(result.model, "openrouter/free")

    def test_explicit_unconfigured_provider_errors(self):
        gateway = ModelGateway(env={"BIGMODEL_API_KEY": "fake"},
                               transport=ok_transport())
        with self.assertRaises(GatewayError) as ctx:
            gateway.chat([{"role": "user", "content": "你好"}], provider_id="groq")
        self.assertIn("GROQ_API_KEY", str(ctx.exception))

    def test_no_key_raises_gateway_error(self):
        gateway = ModelGateway(env={}, transport=ok_transport())
        with self.assertRaises(GatewayError):
            gateway.chat([{"role": "user", "content": "你好"}])

    def test_trial_after_free_in_auto(self):
        # 同时配了试用（百炼）和真免费（智谱）：先试真免费
        calls = []
        gateway = ModelGateway(
            env={"DASHSCOPE_API_KEY": "fake", "BIGMODEL_API_KEY": "fake"},
            transport=ok_transport(calls=calls),
        )
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "bigmodel")


class CustomCompatTest(unittest.TestCase):
    def test_v01_custom_env_still_works_and_goes_first(self):
        env = {
            "XINYANG_LLM_API_KEY": "fake-custom",
            "XINYANG_LLM_BASE_URL": "https://example.com/v1",
            "XINYANG_LLM_MODEL": "my-model",
            "BIGMODEL_API_KEY": "fake",
        }
        calls = []
        gateway = ModelGateway(env=env, transport=ok_transport(calls=calls))
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "custom")
        self.assertEqual(result.model, "my-model")
        self.assertEqual(calls[0][2], "https://example.com/v1")

    def test_custom_not_in_free_registry(self):
        self.assertNotIn("custom", PROVIDERS_BY_ID)
        gateway = ModelGateway(env={})
        self.assertNotIn("custom", gateway.known_provider_ids())


class AgentGatewayTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(":memory:")

    def tearDown(self):
        self.memory.close()

    def test_no_key_degrades_to_mock_with_provider_field(self):
        agent = Agent(memory=self.memory, gateway=ModelGateway(env={}))
        result = agent.handle_message("随便聊聊宇宙的尽头")
        self.assertEqual(result["mode"], "mock")
        self.assertEqual(result["provider"], "mock")
        self.assertIsNone(result["model"])

    def test_chat_reports_actual_provider_and_model(self):
        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "fake"},
            transport=ok_transport(reply="智谱的回复"),
        )
        agent = Agent(memory=self.memory, gateway=gateway)
        result = agent.handle_message("帮我规划周末")
        self.assertEqual(result["mode"], "llm")
        self.assertEqual(result["provider"], "bigmodel")
        self.assertEqual(result["model"], "glm-4.7-flash")
        self.assertEqual(result["reply"], "智谱的回复")

    def test_chat_specified_provider_via_payload(self):
        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "fake", "GROQ_API_KEY": "fake"},
            transport=ok_transport(reply="Groq 的回复"),
        )
        agent = Agent(memory=self.memory, gateway=gateway)
        status, data = handle_chat_payload(
            agent, {"message": "你好呀", "provider": "groq"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["provider"], "groq")
        self.assertEqual(data["model"], "openai/gpt-oss-120b")

    def test_chat_mock_selection_skips_llm(self):
        calls = []
        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "fake"},
            transport=ok_transport(calls=calls),
        )
        agent = Agent(memory=self.memory, gateway=gateway)
        result = agent.handle_message("随便聊聊", provider="mock")
        self.assertEqual(result["mode"], "mock")
        self.assertEqual(calls, [])

    def test_chat_unknown_provider_is_400(self):
        agent = Agent(memory=self.memory, gateway=ModelGateway(env={}))
        status, data = handle_chat_payload(
            agent, {"message": "你好", "provider": "no-such-provider"}
        )
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_all_providers_fail_degrades_to_mock_with_reason(self):
        def transport(provider, api_key, base_url, model, messages):
            raise LLMError("LLM 接口返回 429", status=429)

        gateway = ModelGateway(env={"BIGMODEL_API_KEY": "fake"}, transport=transport)
        agent = Agent(memory=self.memory, gateway=gateway)
        result = agent.handle_message("你好")
        self.assertEqual(result["mode"], "mock")
        self.assertEqual(result["provider"], "mock")
        self.assertIn("大模型暂时连不上", result["reply"])

    def test_specified_unconfigured_degrades_with_reason(self):
        agent = Agent(memory=self.memory, gateway=ModelGateway(env={}))
        result = agent.handle_message("你好呀", provider="bigmodel")
        self.assertEqual(result["mode"], "mock")
        self.assertIn("BIGMODEL_API_KEY", result["reply"])

    def test_persona_system_prompt(self):
        seen = {}

        def transport(provider, api_key, base_url, model, messages):
            seen["messages"] = messages
            return "好"

        gateway = ModelGateway(env={"BIGMODEL_API_KEY": "fake"}, transport=transport)
        agent = Agent(memory=self.memory, gateway=gateway)
        agent.handle_message("记住：我喜欢喝乌龙茶")
        agent.handle_message("帮我规划周末")
        system = seen["messages"][0]["content"]
        self.assertIn("光枢", system)
        self.assertIn("lele", system)
        self.assertIn("乌龙茶", system)


if __name__ == "__main__":
    unittest.main()
