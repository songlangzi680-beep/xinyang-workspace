"""v0.3 聚合前台测试：模型目录、网页一键配置、指定模型、fallback 信息、
光枢人设。全部假传输层 + 临时目录，不发真实请求、不留真实 key。"""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from xinyang_agent.agent import Agent
from xinyang_agent.llm import LLMError
from xinyang_agent.memory import Memory
from xinyang_agent.persona import DEFAULT_PERSONA, build_system_prompt, merge_persona
from xinyang_agent.providers import (
    MODEL_GROUPS,
    PROVIDERS,
    PROVIDERS_BY_ID,
    ModelGateway,
    model_catalog,
)
from xinyang_agent.server import (
    handle_chat_payload,
    handle_settings_clear_payload,
    handle_settings_key_payload,
    handle_settings_persona_payload,
    handle_settings_test_payload,
)
from xinyang_agent.settings import SettingsStore

FAKE_KEY = "sk-fake-key-for-tests-only-000"


def ok_transport(reply="好的", calls=None):
    def transport(provider, api_key, base_url, model, messages):
        if calls is not None:
            calls.append((provider.id, model, api_key))
        return reply
    return transport


class CatalogTest(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(MODEL_GROUPS, ("国内免费", "国际免费", "试用额度", "顶级模型（自备 Key）"))
        for pid in ("bigmodel", "longcat", "modelscope", "siliconflow", "spark"):
            self.assertEqual(PROVIDERS_BY_ID[pid].group, "国内免费", pid)
        for pid in ("openrouter", "groq", "cloudflare", "sambanova",
                    "cohere", "nvidia", "ovh", "nous", "gemini"):
            self.assertEqual(PROVIDERS_BY_ID[pid].group, "国际免费", pid)
        for pid in ("dashscope", "ark", "tokenhub", "moonshot", "qianfan", "minimax", "scaleway", "cerebras"):
            self.assertEqual(PROVIDERS_BY_ID[pid].group, "试用额度", pid)

    def test_catalog_models_per_provider(self):
        expected = {
            "bigmodel": ["glm-4.7-flash", "glm-4-flash-250414", "glm-4.6v-flash"],
            "modelscope": ["Qwen/Qwen3.8-27B", "ZhipuAI/GLM-5.2",
                           "deepseek-ai/DeepSeek-V4.1-Flash", "MiniMax/MiniMax-M3",
                           "nex-agi/Nex-N2.5-Pro", "PaddlePaddle/ERNIE-4.5-300B-A47B-PT",
                           "meituan-longcat/LongCat-Flash-Lite"],
            "siliconflow": ["Qwen/Qwen3-8B", "Qwen/Qwen2.5-7B-Instruct",
                            "Qwen/Qwen3.5-4B", "deepseek-ai/DeepSeek-R1-0528-Qwen3-8B",
                            "THUDM/GLM-4-9B-0414"],
            "groq": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"],
            "cloudflare": ["@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b",
                           "@cf/zai-org/glm-4.7-flash", "@cf/google/gemma-4-26b-a4b-it"],
            "sambanova": ["gpt-oss-120b", "gemma-4-31B-it"],
            "gemini": ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite"],
        }
        for pid, models in expected.items():
            self.assertEqual(PROVIDERS_BY_ID[pid].catalog_models(), models, pid)
        self.assertIn("openrouter/free", PROVIDERS_BY_ID["openrouter"].catalog_models())
        self.assertTrue(any(m.endswith(":free")
                            for m in PROVIDERS_BY_ID["openrouter"].catalog_models()))
        # 需控制台选模型的家目录为空（前台提示在设置里填）
        for pid in ("ark",):
            self.assertEqual(PROVIDERS_BY_ID[pid].catalog_models(), [], pid)

    def test_catalog_total_and_free_classification(self):
        catalog = model_catalog()
        self.assertEqual(len(catalog), 328)
        for entry in catalog:
            self.assertIn(entry["group"], MODEL_GROUPS)
            # 免费组必须是真免费；顶级组必须标注 premium
            if entry["group"] in ("国内免费", "国际免费"):
                self.assertEqual(entry["tier"], "free", entry)
            if entry["group"] == "顶级模型（自备 Key）":
                self.assertEqual(entry["tier"], "premium", entry)
        self.assertEqual(len(PROVIDERS), 208)

    def test_status_includes_models_and_group_without_key(self):
        gateway = ModelGateway(env={"BIGMODEL_API_KEY": FAKE_KEY})
        status = {s["id"]: s for s in gateway.status_list()}
        self.assertEqual(status["bigmodel"]["group"], "国内免费")
        self.assertIn("glm-4.7-flash", status["bigmodel"]["models"])
        self.assertEqual(status["bigmodel"]["key_source"], "env")
        self.assertNotIn(FAKE_KEY, json.dumps(status, ensure_ascii=False))


class SettingsStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data" / "config.json"
        self.store = SettingsStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_load_clear_and_permissions(self):
        self.store.save_key("bigmodel", FAKE_KEY)
        self.assertTrue(self.path.exists())
        self.assertEqual(self.store.get("bigmodel")["api_key"], FAKE_KEY)
        mode = stat.S_IMODE(os.stat(self.path).st_mode)
        self.assertEqual(mode, 0o600)
        self.assertTrue(self.store.clear("bigmodel"))
        self.assertEqual(self.store.get("bigmodel"), {})
        self.assertFalse(self.store.clear("bigmodel"))

    def test_empty_key_rejected(self):
        with self.assertRaises(ValueError):
            self.store.save_key("bigmodel", "   ")

    def test_corrupt_file_treated_as_empty(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("not json", encoding="utf-8")
        self.assertEqual(self.store.load(), {"providers": {}})

    def test_as_env_mapping(self):
        self.store.save_key("cloudflare", FAKE_KEY,
                            extra={"CLOUDFLARE_ACCOUNT_ID": "acct-1",
                                   "EVIL_ENV": "nope"})
        env = self.store.as_env(PROVIDERS_BY_ID)
        self.assertEqual(env["CLOUDFLARE_API_TOKEN"], FAKE_KEY)
        self.assertEqual(env["CLOUDFLARE_ACCOUNT_ID"], "acct-1")
        self.assertNotIn("EVIL_ENV", env)


class GatewaySettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SettingsStore(Path(self.tmp.name) / "config.json")
        self.memory = Memory(":memory:")

    def tearDown(self):
        self.memory.close()
        self.tmp.cleanup()

    def make_gateway(self, env=None, transport=None):
        return ModelGateway(env=env or {}, transport=transport or ok_transport(),
                            settings_store=self.store)

    def test_saved_key_takes_effect_without_restart(self):
        gateway = self.make_gateway()
        self.assertEqual(gateway.configured_count, 0)
        item = gateway.save_key("bigmodel", FAKE_KEY)
        self.assertTrue(item["configured"])
        self.assertEqual(item["key_source"], "file")
        self.assertTrue(item["has_file_key"])
        self.assertEqual(gateway.configured_count, 1)
        self.assertNotIn(FAKE_KEY, json.dumps(item, ensure_ascii=False))
        item = gateway.clear_key("bigmodel")
        self.assertFalse(item["configured"])
        self.assertEqual(gateway.configured_count, 0)

    def test_env_key_wins_over_file(self):
        calls = []
        gateway = self.make_gateway(
            env={"BIGMODEL_API_KEY": "env-key-wins"},
            transport=ok_transport(calls=calls),
        )
        gateway.save_key("bigmodel", FAKE_KEY)
        result = gateway.chat([{"role": "user", "content": "你好"}],
                              provider_id="bigmodel")
        self.assertEqual(result.provider_id, "bigmodel")
        self.assertEqual(calls[0][2], "env-key-wins")  # 实际用的是 env 的 key
        status = {s["id"]: s for s in gateway.settings_status()}
        self.assertEqual(status["bigmodel"]["key_source"], "env")
        # 清除网页 key 不影响 env 配置
        gateway.clear_key("bigmodel")
        self.assertTrue(
            {s["id"]: s for s in gateway.settings_status()}["bigmodel"]["configured"])

    def test_save_unknown_provider_rejected(self):
        gateway = self.make_gateway()
        with self.assertRaises(ValueError):
            gateway.save_key("not-a-provider", FAKE_KEY)

    def test_settings_status_never_leaks_key(self):
        gateway = self.make_gateway(env={"GROQ_API_KEY": FAKE_KEY})
        gateway.save_key("bigmodel", FAKE_KEY)
        blob = json.dumps(gateway.settings_status(), ensure_ascii=False)
        self.assertNotIn(FAKE_KEY, blob)
        self.assertEqual(len(gateway.settings_status()), 208)

    def test_specified_model_chat(self):
        calls = []
        gateway = self.make_gateway(
            env={"SILICONFLOW_API_KEY": FAKE_KEY},
            transport=ok_transport(calls=calls),
        )
        agent = Agent(memory=self.memory, gateway=gateway)
        status, data = handle_chat_payload(agent, {
            "message": "帮我写首诗", "provider": "siliconflow",
            "model": "THUDM/GLM-4-9B-0414",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["provider"], "siliconflow")
        self.assertEqual(data["model"], "THUDM/GLM-4-9B-0414")
        self.assertEqual(calls[0][1], "THUDM/GLM-4-9B-0414")
        self.assertFalse(data["fallback"])
        self.assertEqual(data["attempts"], [])

    def test_fallback_info_in_chat_response(self):
        def transport(provider, api_key, base_url, model, messages):
            if provider.id == "bigmodel":
                raise LLMError("LLM 接口返回 429", status=429)
            return "第二家的回复"

        gateway = self.make_gateway(
            env={"BIGMODEL_API_KEY": FAKE_KEY, "MODELSCOPE_API_KEY": FAKE_KEY},
            transport=transport,
        )
        agent = Agent(memory=self.memory, gateway=gateway)
        result = agent.handle_message("帮我规划周末")
        self.assertEqual(result["provider"], "modelscope")
        self.assertTrue(result["fallback"])
        self.assertEqual(len(result["attempts"]), 1)
        self.assertEqual(result["attempts"][0]["provider"], "bigmodel")
        self.assertEqual(result["attempts"][0]["provider_name"], "智谱 BigModel")

    def test_settings_payloads_round_trip(self):
        gateway = self.make_gateway()
        agent = Agent(memory=self.memory, gateway=gateway)
        status, data = handle_settings_key_payload(
            agent, {"provider": "bigmodel", "key": FAKE_KEY})
        self.assertEqual(status, 200)
        self.assertTrue(data["provider"]["configured"])
        self.assertEqual(data["configured_count"], 1)
        self.assertNotIn(FAKE_KEY, json.dumps(data, ensure_ascii=False))

        status, data = handle_settings_clear_payload(
            agent, {"provider": "bigmodel"})
        self.assertEqual(status, 200)
        self.assertFalse(data["provider"]["configured"])
        self.assertEqual(data["configured_count"], 0)

        status, _ = handle_settings_key_payload(
            agent, {"provider": "bigmodel", "key": "  "})
        self.assertEqual(status, 400)
        status, _ = handle_settings_key_payload(
            agent, {"provider": "nope", "key": FAKE_KEY})
        self.assertEqual(status, 400)

    def test_test_provider_fake_transport(self):
        gateway = self.make_gateway(env={"BIGMODEL_API_KEY": FAKE_KEY},
                                    transport=ok_transport(reply="OK"))
        agent = Agent(memory=self.memory, gateway=gateway)
        status, data = handle_settings_test_payload(agent, {"provider": "bigmodel"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["model"], "glm-4.7-flash")
        self.assertNotIn(FAKE_KEY, json.dumps(data, ensure_ascii=False))

    def test_test_provider_failure_and_unconfigured(self):
        def transport(provider, api_key, base_url, model, messages):
            raise LLMError(f"LLM 接口返回 401：bad key {api_key}", status=401)

        gateway = self.make_gateway(env={"BIGMODEL_API_KEY": FAKE_KEY},
                                    transport=transport)
        result = gateway.test_provider("bigmodel")
        self.assertFalse(result["ok"])
        self.assertIn("401", result["error"])
        self.assertNotIn(FAKE_KEY, result["error"])  # key 被抹掉

        result = gateway.test_provider("groq")
        self.assertFalse(result["ok"])
        self.assertIn("还没配置", result["error"])


class PersonaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SettingsStore(Path(self.tmp.name) / "config.json")
        self.memory = Memory(":memory:")

    def tearDown(self):
        self.memory.close()
        self.tmp.cleanup()

    def test_default_persona_is_xinyang_for_lele(self):
        self.assertEqual(DEFAULT_PERSONA["name"], "光枢")
        self.assertEqual(DEFAULT_PERSONA["owner"], "lele")
        prompt = build_system_prompt()
        self.assertIn("光枢", prompt)
        self.assertIn("lele", prompt)
        self.assertIn("先做事再汇报", prompt)
        self.assertIn("免费大模型网关", prompt)
        self.assertIn("不要声称自己是任何其他公司的产品或本体", prompt)

    def test_persona_injected_into_system_prompt(self):
        seen = {}

        def transport(provider, api_key, base_url, model, messages):
            seen["messages"] = messages
            return "好"

        gateway = ModelGateway(env={"BIGMODEL_API_KEY": FAKE_KEY},
                               transport=transport, settings_store=self.store)
        agent = Agent(memory=self.memory, gateway=gateway)
        agent.handle_message("记住：我喜欢喝乌龙茶")
        agent.handle_message("帮我规划周末")
        system = seen["messages"][0]["content"]
        self.assertIn("你是「光枢」", system)
        self.assertIn("乌龙茶", system)

    def test_persona_save_read_and_effective_immediately(self):
        gateway = ModelGateway(env={"BIGMODEL_API_KEY": FAKE_KEY},
                               transport=ok_transport(),
                               settings_store=self.store)
        agent = Agent(memory=self.memory, gateway=gateway)
        self.assertEqual(agent.persona["name"], "光枢")
        status, data = handle_settings_persona_payload(agent, {
            "name": "小信", "owner": "lele", "style": "更活泼一点，多用短句。",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["persona"]["name"], "小信")
        self.assertEqual(agent.persona["name"], "小信")  # 立即生效
        # 重新读文件也一致
        self.assertEqual(self.store.get_persona()["name"], "小信")
        # mock 回复也用新名字
        result = agent.handle_message("你好", provider="mock")
        self.assertIn("我是小信", result["reply"])
        # 保存 key 不会冲掉人设，反之亦然
        gateway.save_key("groq", FAKE_KEY)
        self.assertEqual(agent.persona["name"], "小信")

    def test_merge_persona_ignores_blank_and_unknown(self):
        merged = merge_persona({"name": "  ", "evil": "x", "style": "新风格"})
        self.assertEqual(merged["name"], "光枢")
        self.assertEqual(merged["style"], "新风格")
        self.assertNotIn("evil", merged)


if __name__ == "__main__":
    unittest.main()
