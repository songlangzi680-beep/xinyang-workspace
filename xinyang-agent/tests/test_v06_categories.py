"""v0.6 全类别接入：31 类注册表、自动选择隔离、非聊天类友好报错。假传输层。"""
import unittest
from collections import Counter

from xinyang_agent.catalog import is_free_model
from xinyang_agent.providers import (
    CATEGORIES, PROVIDERS, PROVIDERS_BY_ID, GatewayError, ModelGateway,
    model_catalog,
)


class CategoriesTest(unittest.TestCase):
    def test_all_categories_present(self):
        counts = Counter(p.category for p in PROVIDERS)
        self.assertEqual(len(CATEGORIES), 31)
        for cat in CATEGORIES:
            self.assertGreaterEqual(counts[cat], 1, cat)
        self.assertEqual(len(PROVIDERS), 210)
        self.assertEqual(len(model_catalog()), 331)
        # 每类都有免费/开源或如实标注暂无公开 API
        for cat in CATEGORIES:
            entries = [p for p in PROVIDERS if p.category == cat]
            self.assertTrue(
                any(p.tier == "free" for p in entries)
                or any(p.api_kind == "info" for p in entries), cat)

    def test_catalog_carries_category(self):
        for entry in model_catalog():
            self.assertIn(entry["category"], CATEGORIES)
            self.assertIn(entry["api_kind"],
                          ("chat", "media", "local", "info"))

    def test_auto_never_calls_premium_or_non_chat(self):
        called = []

        def transport(p, k, b, m, msgs):
            called.append(p.id)
            return "ok"

        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "k", "OPENAI_API_KEY": "k2"},
            transport=transport)
        result = gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(result.provider_id, "bigmodel")
        self.assertNotIn("openai", called)
        self.assertNotIn("bigmodel-image", called)
        # 共用 Key 的多模态/推理 chat 类已配置，但排在聊天类之后
        configured = {p.id for p in gateway.configured_providers()}
        self.assertIn("bigmodel-vision", configured)
        self.assertNotIn("bigmodel-video", configured)

    def test_explicit_non_chat_friendly_error(self):
        gateway = ModelGateway(env={"BIGMODEL_API_KEY": "k"},
                               transport=lambda *a: "ok")
        for pid in ("bigmodel-image", "ondevice-qwen", "suno-music"):
            with self.assertRaises(GatewayError) as ctx:
                gateway.chat([{"role": "user", "content": "hi"}],
                             provider_id=pid)
            self.assertIn("类", str(ctx.exception))

    def test_explicit_chat_category_works(self):
        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "k"},
            transport=lambda p, k, b, m, msgs: f"{p.id}:{m}")
        result = gateway.chat([{"role": "user", "content": "看图"}],
                              provider_id="bigmodel-vision",
                              model="glm-4.6v-flash")
        self.assertEqual(result.reply, "bigmodel-vision:glm-4.6v-flash")

    def test_local_configured_and_info_labeled(self):
        gateway = ModelGateway(env={}, transport=lambda *a: "ok")
        status = {i["id"]: i for i in gateway.status_list()}
        self.assertTrue(status["ondevice-qwen"]["configured"])
        self.assertEqual(status["suno-music"]["api_kind"], "info")
        self.assertIn("暂无公开", status["suno-music"]["free_quota"])
        self.assertEqual(len(gateway.settings_status()), 210)

    def test_test_provider_non_chat_no_request(self):
        def boom(*a):
            raise AssertionError("不应发请求")

        gateway = ModelGateway(env={"BIGMODEL_API_KEY": "k"}, transport=boom)
        result = gateway.test_provider("bigmodel-video")
        self.assertFalse(result["ok"])
        self.assertIn("不做聊天连通测试", result["error"])

    def test_catalog_free_rules_non_chat(self):
        self.assertFalse(is_free_model(
            PROVIDERS_BY_ID["bigmodel-image"], "cogview-3-flash"))
        self.assertTrue(is_free_model(
            PROVIDERS_BY_ID["bigmodel"], "glm-4.7-flash"))


if __name__ == "__main__":
    unittest.main()
