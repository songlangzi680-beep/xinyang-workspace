"""v0.4 测试：光枢品牌、模型目录自动更新/更换、代码工作台、本地自研模型。

全部假传输层/假 fetcher + 临时目录，不发真实请求、不留真实 key。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "training"))

from xinyang_agent.brand import BRAND
from xinyang_agent.catalog import ModelCatalog, is_free_model, strength_score
from xinyang_agent.codebench import CodeBench, LANGUAGES, extract_code
from xinyang_agent.providers import PROVIDERS_BY_ID, ModelGateway


class BrandTest(unittest.TestCase):
    def test_brand_is_guangshu_not_old_name(self):
        self.assertEqual(BRAND["name"], "光枢 Agent")
        self.assertEqual(BRAND["model_name"], "光枢大模型")
        self.assertTrue((Path(__file__).parent.parent
                         / "xinyang_agent/web/logo.png").exists())


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "catalog.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_free_filter_is_conservative(self):
        big = PROVIDERS_BY_ID["bigmodel"]
        self.assertTrue(is_free_model(big, "glm-5-flash"))
        self.assertFalse(is_free_model(big, "glm-5-pro"))  # 付费不加入
        orouter = PROVIDERS_BY_ID["openrouter"]
        self.assertTrue(is_free_model(orouter, "qwen/qwen3-max:free"))
        self.assertFalse(is_free_model(orouter, "openai/gpt-5"))
        sf = PROVIDERS_BY_ID["siliconflow"]
        self.assertFalse(is_free_model(sf, "deepseek-ai/DeepSeek-V4"))

    def test_strength_score_orders_bigger_newer_first(self):
        self.assertGreater(strength_score("qwen3-235b"),
                           strength_score("qwen3-8b"))
        self.assertGreater(strength_score("glm-5-flash"),
                           strength_score("glm-4-flash"))

    def test_refresh_discovers_new_and_replaces_best(self):
        provider = PROVIDERS_BY_ID["bigmodel"]
        catalog = ModelCatalog(self.path, fetcher=lambda p, k, u: [
            "glm-4.7-flash", "glm-5.2-flash", "glm-5-pro"])
        result = catalog.refresh_provider(provider, "fake-key", "https://x")
        self.assertTrue(result["ok"])
        self.assertEqual(result["added"], ["glm-5.2-flash"])
        self.assertEqual(result["best"], "glm-5.2-flash")  # 自动更换首选
        kinds = [e["kind"] for e in catalog.changelog()]
        self.assertIn("added", kinds)
        # 第二次刷新：新模型消失 → 下线降级，首选换回
        catalog.fetcher = lambda p, k, u: ["glm-4.7-flash"]
        result2 = catalog.refresh_provider(provider, "fake-key", "https://x")
        self.assertEqual(result2["removed"], ["glm-5.2-flash"])
        self.assertEqual(result2["replaced"],
                         {"from": "glm-5.2-flash", "to": "glm-4.7-flash"})
        self.assertNotIn("glm-5.2-flash", catalog.models_for(provider))

    def test_refresh_failure_keeps_old_catalog(self):
        def boom(p, k, u):
            raise RuntimeError("网络不通")
        catalog = ModelCatalog(self.path, fetcher=boom)
        result = catalog.refresh_provider(
            PROVIDERS_BY_ID["groq"], "fake", "https://x")
        self.assertFalse(result["ok"])
        self.assertTrue(catalog.models_for(PROVIDERS_BY_ID["groq"]))

    def test_gateway_auto_uses_discovered_best(self):
        catalog = ModelCatalog(self.path, fetcher=lambda p, k, u: [
            "glm-9-flash"])
        catalog.refresh_provider(PROVIDERS_BY_ID["bigmodel"], "k", "https://x")
        calls = []
        gateway = ModelGateway(
            env={"BIGMODEL_API_KEY": "fake-key"}, catalog=catalog,
            transport=lambda p, k, u, m, msgs: calls.append(m) or "好")
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(calls, ["glm-9-flash"])  # 新强大模型自动被选
        self.assertEqual(result.model, "glm-9-flash")

    def test_refresh_all_skips_unconfigured(self):
        catalog = ModelCatalog(self.path, fetcher=lambda p, k, u: [])
        gateway = ModelGateway(env={}, catalog=catalog)
        result = catalog.refresh_all(gateway)
        self.assertEqual(len(result["skipped_unconfigured"]), 172)
        self.assertGreaterEqual(result["total_models"], 251)


class LocalModelTest(unittest.TestCase):
    def test_local_guangshu_model_first_in_auto(self):
        calls = []
        gateway = ModelGateway(
            env={"GUANGSHU_LOCAL_BASE_URL": "http://127.0.0.1:11434/v1",
                 "BIGMODEL_API_KEY": "fake"},
            transport=lambda p, k, u, m, msgs: calls.append(p.id) or "好")
        self.assertEqual(gateway.order[0], "guangshu-local")
        result = gateway.chat([{"role": "user", "content": "你好"}])
        self.assertEqual(result.provider_id, "guangshu-local")
        self.assertEqual(result.provider_name, "光枢大模型（本地自研）")


class CodeBenchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bench = CodeBench(Path(self.tmp.name) / "projects")

    def tearDown(self):
        self.tmp.cleanup()

    def test_languages_cover_required(self):
        for lang in ("python", "javascript", "typescript", "java", "c",
                     "cpp", "go", "rust", "php", "html", "css", "sql"):
            self.assertIn(lang, LANGUAGES)

    def test_scaffold_generate_and_run_python(self):
        result = self.bench.develop("python", "写个打招呼程序", "测试项目")
        self.assertIn("脚手架", result["source"])  # 无 Key 诚实标注
        self.assertTrue(result["run"]["ok"])
        self.assertIn("光枢", result["run"]["stdout"])

    def test_run_timeout_and_error(self):
        self.bench.save_file("p", "main.py", "raise SystemExit(3)\n")
        result = self.bench.run("p", "main.py", "python")
        self.assertFalse(result["ok"])
        self.assertEqual(result["exit_code"], 3)

    def test_path_traversal_blocked(self):
        with self.assertRaises(ValueError):
            self.bench.save_file("p", "../evil.py", "x")
        with self.assertRaises(ValueError):
            self.bench.read_file("..", "x.py")

    def test_extract_code_block(self):
        self.assertEqual(extract_code("说明\n```python\nprint(1)\n```\n"),
                         "print(1)\n")

    def test_model_generation_and_fix_loop(self):
        replies = iter(["```python\nprint(undefined)\n```",
                        "```python\nprint('修好了')\n```"])

        class FakeGateway:
            is_configured = True

            def chat(self, messages, provider_id=None):
                class R:
                    reply = next(replies)
                    provider_name = "假模型"
                    model = "fake-1"
                return R()
        bench = CodeBench(Path(self.tmp.name) / "p2", gateway=FakeGateway())
        result = bench.develop("python", "打印一句话", "修复项目")
        self.assertTrue(result["run"]["ok"])
        self.assertIn("修好了", result["run"]["stdout"])
        self.assertEqual(len(result["rounds"]), 2)


class TrainingExportTest(unittest.TestCase):
    def test_export_cleans_and_dedupes(self):
        import export_dataset
        from xinyang_agent.memory import Memory
        with tempfile.TemporaryDirectory() as tmp:
            memory = Memory(Path(tmp) / "t.db")
            memory.add_message("user", "你好")
            memory.add_message("assistant", "你好，我是光枢")
            memory.add_message("user", "你好")
            memory.add_message("assistant", "你好，我是光枢")  # 重复
            memory.add_message("user", "我的 key 是 sk-1234567890abcdef")
            memory.add_message("assistant", "记下了 ***")
            memory.add_memory("lele 喜欢看日出")
            memory.close()
            samples = export_dataset.export(Path(tmp) / "t.db")
            text = json.dumps(samples, ensure_ascii=False)
            self.assertEqual(len(samples), 3)  # 去重后 2 对话 + 1 记忆
            self.assertNotIn("sk-1234567890abcdef", text)


if __name__ == "__main__":
    unittest.main()
