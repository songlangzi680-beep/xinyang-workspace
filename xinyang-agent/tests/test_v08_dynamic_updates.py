"""v0.8 动态自动接入更新 + 动态帖子逐条核对测试（假网络，不发真实请求）。"""
import json
import tempfile
import unittest
from pathlib import Path

from xinyang_agent.catalog import ModelCatalog
from xinyang_agent.llm import LLMClient
from xinyang_agent.providers import PROVIDERS, PROVIDERS_BY_ID, ModelGateway
from xinyang_agent.settings import SettingsStore
from xinyang_agent.updates import DynamicUpdates, classify_external


def make_updates(tmp, payloads):
    catalog = ModelCatalog(path=Path(tmp) / "catalog.json",
                           fetcher=lambda p, k, u: [])
    store = SettingsStore(Path(tmp) / "config.json")
    updates = DynamicUpdates(
        catalog, settings_store=store,
        state_path=Path(tmp) / "updates.json",
        json_fetcher=lambda url: payloads[url])
    return catalog, store, updates


OPENROUTER = "https://openrouter.ai/api/v1/models"
MODELS_DEV = "https://models.dev/api.json"


class DynamicCheckTests(unittest.TestCase):
    def test_public_sources_auto_add_free_pending_paid(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog, store, updates = make_updates(tmp, {
                OPENROUTER: {"data": [
                    {"id": "newco/super-900b:free",
                     "pricing": {"prompt": "0", "completion": "0"}},
                    {"id": "newco/paid-1",
                     "pricing": {"prompt": "0.001", "completion": "0.002"}},
                ]},
                MODELS_DEV: {
                    "groq": {"name": "Groq", "models": {
                        "llama-new-free": {"cost": {"input": 0, "output": 0}},
                        "llama-paid": {"cost": {"input": 1, "output": 2}},
                    }},
                    "unknown-co": {"name": "新渠道", "models": {
                        "mystery-free": {"cost": {"input": 0, "output": 0}},
                    }},
                },
            })
            gateway = ModelGateway(env={}, catalog=catalog,
                                   settings_store=store)
            result = updates.check_now(gateway)
            added = {(d["provider"], d["model"]) for d in result["added"]}
            self.assertIn(("openrouter", "newco/super-900b:free"), added)
            self.assertIn(("groq", "llama-new-free"), added)
            # 付费不接入；未知渠道只登记待核实、不自动调用
            self.assertNotIn("newco/paid-1",
                             catalog.models_for(PROVIDERS_BY_ID["openrouter"]))
            pending = {(d["provider"], d["model"]) for d in result["pending"]}
            self.assertIn(("unknown-co", "mystery-free"), pending)
            self.assertNotIn("unknown-co", PROVIDERS_BY_ID)
            # 新模型参与自动选择目录（强度排序）
            self.assertIn("newco/super-900b:free",
                          catalog.models_for(PROVIDERS_BY_ID["openrouter"]))
            # 没配 Key 时如实标注跳过
            self.assertGreater(
                result["source_status"]["provider-models"]
                ["skipped_unconfigured"], 0)
            # 重复检查不重复登记
            again = updates.check_now(gateway)
            self.assertEqual(again["added"], [])

    def test_classify_external_conservative(self):
        self.assertEqual(classify_external("a/b:free"), "free")
        self.assertEqual(classify_external(
            "a/b", {"prompt": "0", "completion": "0"}), "free")
        self.assertEqual(classify_external(
            "a/b", {"input": 1, "output": 0}), "paid")
        self.assertEqual(classify_external("a/b"), "pending")

    def test_settings_and_due(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, store, updates = make_updates(tmp, {})
            self.assertEqual(updates.settings(),
                             {"enabled": True, "interval_hours": 24})
            self.assertTrue(updates.due())
            updates.save_settings({"enabled": False, "interval_hours": 999})
            self.assertEqual(updates.settings(),
                             {"enabled": False, "interval_hours": 168})
            self.assertFalse(updates.due())


class FeedPostsTests(unittest.TestCase):
    """动态帖子逐条：已接入确认 / 缺的补上 / 过期标注。"""

    def test_dots_api_key_header(self):
        dots = PROVIDERS_BY_ID["dots"]
        self.assertEqual(dots.auth_header, "api-key")
        self.assertIn("dots3-note-prev", dots.catalog_models())
        self.assertEqual(PROVIDERS_BY_ID["dots-vision"].auth_header, "api-key")
        client = LLMClient(api_key="k", auth_header="api-key")
        self.assertEqual(client.auth_header, "api-key")

    def test_amd_backup_privacy_last(self):
        amd = PROVIDERS_BY_ID["amd-token-factory"]
        self.assertTrue(amd.backup_only)
        self.assertIn("记录", amd.privacy_note)
        env = {"AMD_TOKEN_FACTORY_API_KEY": "rc-x",
               "BIGMODEL_API_KEY": "k"}
        order = []

        def transport(provider, key, url, model, messages):
            order.append(provider.id)
            raise RuntimeError("down")

        gateway = ModelGateway(env=env, transport=transport)
        with self.assertRaises(Exception):
            gateway.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(order[-1], "amd-token-factory")

    def test_qiniu_tokenhub_scnet_e2b_hunyuan_openrouter(self):
        qiniu = PROVIDERS_BY_ID["qiniu"]
        self.assertIn("Conatus", qiniu.free_quota)
        self.assertIn("2026-12-31", qiniu.free_quota)
        self.assertIn("实名", qiniu.notes)
        tokenhub = PROVIDERS_BY_ID["tokenhub"]
        self.assertIn("不催领", tokenhub.notes)
        scnet = PROVIDERS_BY_ID["scnet"]
        self.assertEqual(scnet.tier, "trial")
        self.assertIn("自动扣现金余额", scnet.notes)
        e2b = PROVIDERS_BY_ID["e2b"]
        self.assertEqual((e2b.category, e2b.api_kind), ("代码", "media"))
        self.assertIn("不可退", e2b.notes)
        self.assertIn("Hunyuan3D 3.6",
                      PROVIDERS_BY_ID["hunyuan3d"].catalog_models())
        self.assertIn("50 次", PROVIDERS_BY_ID["openrouter"].free_quota)
        self.assertEqual(len(PROVIDERS), 210)


if __name__ == "__main__":
    unittest.main()
