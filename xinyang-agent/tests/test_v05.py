"""v0.5 更多强大免费模型：新 provider、OVH 匿名、目录免费判定。假传输层。"""
import unittest

from xinyang_agent.catalog import is_free_model
from xinyang_agent.llm import LLMClient
from xinyang_agent.providers import PROVIDERS, PROVIDERS_BY_ID, ModelGateway, model_catalog

NEW_FREE = ("longcat", "spark", "ovh", "nous")
NEW_TRIAL = ("qianfan", "minimax", "scaleway", "cerebras")


class NewProvidersTest(unittest.TestCase):
    def test_registry_totals_and_tiers(self):
        self.assertEqual(len(PROVIDERS), 210)
        self.assertEqual(len(model_catalog()), 331)
        for pid in NEW_FREE:
            self.assertEqual(PROVIDERS_BY_ID[pid].tier, "free", pid)
        for pid in NEW_TRIAL:
            self.assertEqual(PROVIDERS_BY_ID[pid].tier, "trial", pid)
            self.assertEqual(PROVIDERS_BY_ID[pid].group, "试用额度", pid)

    def test_strong_models_present(self):
        catalog = {(e["provider"], e["model"]) for e in model_catalog()}
        for pair in [
            ("nvidia", "moonshotai/kimi-k3.1-pro"),
            ("nvidia", "z-ai/glm-5.3-flash"),
            ("ovh", "DeepSeek-V4.1-Flash-1017"),
            ("ovh", "Qwen3.5-397B-A17B"),
            ("longcat", "LongCat-Flash-Thinking-2601"),
            ("qianfan", "Qwen3-Coder-480B-A35B-Instruct"),
            ("minimax", "MiniMax-M3"),
            ("scaleway", "qwen3.5-397b-a17b"),
            ("cerebras", "gpt-oss-120b"),
            ("tokenhub", "hunyuan-lite"),
        ]:
            self.assertIn(pair, catalog)

    def test_card_and_billing_warnings(self):
        self.assertIn("绑卡", PROVIDERS_BY_ID["cerebras"].notes)
        self.assertIn("绑卡", PROVIDERS_BY_ID["scaleway"].notes)
        self.assertIn("anonymous", PROVIDERS_BY_ID["ovh"].notes)
        self.assertIn("按量计费", PROVIDERS_BY_ID["ovh"].notes)

    def test_ovh_anonymous_enable_and_no_auth(self):
        gateway = ModelGateway(env={"OVH_API_KEY": "anonymous"},
                               transport=lambda p, k, b, m, msgs: "ok")
        self.assertEqual(gateway.configured_count, 1)
        result = gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(result.provider_id, "ovh")
        client = LLMClient(api_key="anonymous", allow_anonymous=True)
        self.assertTrue(client.is_configured)

    def test_catalog_free_rules_new_providers(self):
        self.assertTrue(is_free_model(PROVIDERS_BY_ID["longcat"], "LongCat-Flash-Chat-9999"))
        self.assertTrue(is_free_model(PROVIDERS_BY_ID["ovh"], "SomeNewModel-70B"))
        self.assertTrue(is_free_model(PROVIDERS_BY_ID["nous"], "x/y:free"))
        self.assertFalse(is_free_model(PROVIDERS_BY_ID["nous"], "x/y-paid"))
        self.assertTrue(is_free_model(PROVIDERS_BY_ID["qianfan"], "ERNIE-5.5"))


if __name__ == "__main__":
    unittest.main()


class PremiumByokTest(unittest.TestCase):
    """顶级模型自备 Key：默认不自动调用，手动点选才用，绝不默认产生费用。"""

    def test_premium_group_and_no_free_claim(self):
        for pid in ("openai", "anthropic", "gemini-pro", "xai", "deepseek",
                    "qwen-max", "glm-flagship", "kimi-flagship", "minimax-flagship",
                    "doubao", "ernie-flagship", "hunyuan-flagship", "mistral", "llama"):
            p = PROVIDERS_BY_ID[pid]
            self.assertEqual(p.group, "顶级模型（自备 Key）", pid)
            self.assertIn("无免费", p.free_quota, pid)

    def test_auto_never_calls_premium_by_default(self):
        calls = []
        gateway = ModelGateway(
            env={"OPENAI_API_KEY": "sk-test"},
            transport=lambda p, k, b, m, msgs: calls.append(p.id) or "ok")
        with self.assertRaises(Exception):
            gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(calls, [])  # 自动选择没碰顶级付费模型

    def test_explicit_premium_selection_works(self):
        gateway = ModelGateway(env={"OPENAI_API_KEY": "sk-test"},
                               transport=lambda p, k, b, m, msgs: "顶级回复")
        result = gateway.chat([{"role": "user", "content": "hi"}],
                              provider_id="openai", model="gpt-6.3-astra")
        self.assertEqual(result.reply, "顶级回复")

    def test_premium_auto_only_when_explicitly_enabled(self):
        gateway = ModelGateway(
            env={"OPENAI_API_KEY": "sk-test", "XINYANG_PREMIUM_AUTO": "1"},
            transport=lambda p, k, b, m, msgs: "ok")
        self.assertTrue(gateway.premium_auto_enabled)
        self.assertEqual(gateway.chat([{"role": "user", "content": "hi"}]).provider_id,
                         "openai")

    def test_free_preferred_over_premium_in_auto(self):
        gateway = ModelGateway(
            env={"OPENAI_API_KEY": "sk-test", "BIGMODEL_API_KEY": "k",
                 "XINYANG_PREMIUM_AUTO": "1"},
            transport=lambda p, k, b, m, msgs: p.id)
        self.assertEqual(gateway.chat([{"role": "user", "content": "hi"}]).provider_id,
                         "bigmodel")
