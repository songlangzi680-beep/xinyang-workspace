"""v0.7 更多强大免费模型：新渠道注册、分组、自动选择隔离、保守免费判定。

全部假传输层，不发真实请求；额度/型号核查于 2026-12-31，未真连验证。
"""
import unittest
from collections import Counter

from xinyang_agent.catalog import is_free_model
from xinyang_agent.providers import (
    PROVIDERS, PROVIDERS_BY_ID, ModelGateway, model_catalog,
)

CN_FREE = ("amd-token-factory", "dots", "sensenova", "ant-ling",
           "unisound", "moark", "streamlake")
INTL_FREE = ("zai", "kilo", "vercel", "requesty", "llm7")
TRIAL = ("baichuan", "baidu-aistudio", "mimo", "huawei-maas",
         "kingsoft-starflow", "qiniu", "ppio", "opencsg",
         "inception", "lightning", "fireworks", "telnyx", "ai21",
         "byteplus")
EXTRA = ("dots-vision", "sensenova-vision", "sensenova-image",
         "aistudio-image", "pollinations-image", "unisound-speech",
         "unisound-doc", "baichuan-medical", "streamlake-code",
         "kilo-code")


class V07RegistryTest(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(PROVIDERS), 208)
        self.assertEqual(len(model_catalog()), 328)
        chat = [p for p in PROVIDERS if p.category == "聊天"]
        self.assertEqual(len(chat), 62)
        self.assertEqual(sum(len(p.catalog_models()) for p in chat), 158)
        self.assertEqual(Counter(p.tier for p in chat),
                         Counter({"free": 26, "trial": 22, "premium": 14}))
        ids = [p.id for p in PROVIDERS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_new_providers_groups(self):
        for pid in CN_FREE:
            p = PROVIDERS_BY_ID[pid]
            self.assertEqual((p.region, p.tier, p.group, p.category),
                             ("CN", "free", "国内免费", "聊天"), pid)
        for pid in INTL_FREE:
            p = PROVIDERS_BY_ID[pid]
            self.assertEqual((p.region, p.tier, p.group),
                             ("INTL", "free", "国际免费"), pid)
        for pid in TRIAL:
            p = PROVIDERS_BY_ID[pid]
            self.assertEqual((p.tier, p.group), ("trial", "试用额度"), pid)
        for pid in EXTRA:
            self.assertIn(pid, PROVIDERS_BY_ID)
            self.assertNotEqual(PROVIDERS_BY_ID[pid].category, "聊天", pid)

    def test_strong_models_present(self):
        catalog = {(e["provider"], e["model"]) for e in model_catalog()}
        for pair in [
                ("dots", "dots3-note-preview"),
                ("amd-token-factory", "DeepSeek-V4-Flash"),
                ("kilo", "nvidia/nemotron-3-ultra-550b-a55b:free"),
                ("requesty", "nvidia/nemotron-3-ultra-550b-a55b"),
                ("mimo", "mimo-v2.6-pro"),
                ("inception", "mercury-3"),
                ("lightning", "glm-5.3"),
                ("qiniu", "moonshotai/kimi-k3.1-pro"),
                ("streamlake", "kat-coder-air-v1"),
                ("pollinations-image", "black-forest-labs/flux.1-schnell")]:
            self.assertIn(pair, catalog)

    def test_order_free_before_trial_before_premium(self):
        order = [p.id for p in PROVIDERS if p.category == "聊天"]
        self.assertLess(order.index("dots"), order.index("baichuan"))
        self.assertLess(order.index("kilo"), order.index("inception"))
        self.assertLess(order.index("byteplus"), order.index("openai"))

    def test_console_chosen_model_providers(self):
        # 无固定免费型号的几家：默认模型为空，需在设置里填控制台 ID
        for pid in ("moark", "kingsoft-starflow", "byteplus"):
            p = PROVIDERS_BY_ID[pid]
            self.assertEqual(p.default_model, "", pid)
            self.assertFalse(p.is_configured({p.api_key_env: "k"}), pid)
            self.assertTrue(p.is_configured(
                {p.api_key_env: "k", p.model_env: "some-model"}), pid)

    def test_shared_key_across_categories(self):
        self.assertEqual(PROVIDERS_BY_ID["dots-vision"].api_key_env,
                         PROVIDERS_BY_ID["dots"].api_key_env)
        self.assertEqual(PROVIDERS_BY_ID["sensenova-image"].api_key_env,
                         "SENSENOVA_API_KEY")
        self.assertTrue(PROVIDERS_BY_ID["pollinations-image"].key_optional)

    def test_settings_status_covers_all(self):
        gateway = ModelGateway(env={}, transport=lambda *a: "ok")
        status = gateway.settings_status()
        self.assertEqual(len(status), 208)
        by_id = {s["id"]: s for s in status}
        for pid in CN_FREE + INTL_FREE + TRIAL + EXTRA:
            self.assertIn(pid, by_id)
            self.assertTrue(by_id[pid]["signup_url"], pid)
            self.assertTrue(by_id[pid]["free_quota"], pid)


class V07GatewayTest(unittest.TestCase):
    def test_auto_prefers_new_cn_free_and_never_premium(self):
        called = []

        def transport(p, k, b, m, msgs):
            called.append(p.id)
            return "ok"

        gateway = ModelGateway(
            env={"DOTS_API_KEY": "k", "OPENAI_API_KEY": "k2",
                 "INCEPTION_API_KEY": "k3"},
            transport=transport)
        result = gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(result.provider_id, "dots")
        self.assertEqual(result.model, "dots3-note-preview")
        self.assertNotIn("openai", called)
        self.assertNotIn("dots-vision", called)

    def test_auto_fallback_to_trial_after_free_fails(self):
        def transport(p, k, b, m, msgs):
            if p.id == "kilo":
                raise RuntimeError("429")
            return f"{p.id}:{m}"

        gateway = ModelGateway(
            env={"KILO_API_KEY": "k", "INCEPTION_API_KEY": "k2"},
            transport=transport)
        result = gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(result.provider_id, "inception")
        self.assertTrue(result.fallback)

    def test_conservative_free_discovery_rules(self):
        kilo = PROVIDERS_BY_ID["kilo"]
        self.assertTrue(is_free_model(kilo, "x/y-model:free"))
        self.assertFalse(is_free_model(kilo, "openai/gpt-6.3-astra"))
        zai = PROVIDERS_BY_ID["zai"]
        self.assertTrue(is_free_model(zai, "glm-4.7-flash"))
        self.assertFalse(is_free_model(zai, "glm-5.4"))
        streamlake = PROVIDERS_BY_ID["streamlake"]
        self.assertFalse(is_free_model(streamlake, "kat-coder-pro-v9"))
        for pid in ("amd-token-factory", "sensenova", "vercel", "llm7"):
            self.assertFalse(
                is_free_model(PROVIDERS_BY_ID[pid], "unknown-paid-model"),
                pid)
        # 内置已核查名单永远算免费
        self.assertTrue(is_free_model(
            PROVIDERS_BY_ID["amd-token-factory"], "DeepSeek-V4-Flash"))


if __name__ == "__main__":
    unittest.main()
