import json
import threading
import unittest
import urllib.error
import urllib.request

from xinyang_agent.agent import Agent
from xinyang_agent.llm import LLMClient
from xinyang_agent.memory import Memory
from xinyang_agent.providers import ModelGateway
from xinyang_agent.server import create_server, handle_chat_payload


class ChatPayloadTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(":memory:")
        self.agent = Agent(memory=self.memory, llm=LLMClient())

    def tearDown(self):
        self.memory.close()

    def test_valid_payload(self):
        status, data = handle_chat_payload(self.agent, {"message": "现在几点"})
        self.assertEqual(status, 200)
        self.assertEqual(data["tool"], "current_time")
        self.assertIn("reply", data)

    def test_missing_message(self):
        status, data = handle_chat_payload(self.agent, {})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_non_object_payload(self):
        status, _ = handle_chat_payload(self.agent, "不是对象")
        self.assertEqual(status, 400)


class HttpApiTest(unittest.TestCase):
    """起一个真实的本地服务（随机端口）测 HTTP 接口。"""

    @classmethod
    def setUpClass(cls):
        cls.memory = Memory(":memory:")
        agent = Agent(memory=cls.memory, llm=LLMClient())
        cls.server = create_server("127.0.0.1", 0, agent)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.memory.close()

    def _get(self, path):
        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}{path}", timeout=5
        ) as resp:
            return resp.status, resp.headers.get_content_type(), resp.read().decode("utf-8")

    def test_health(self):
        status, content_type, body = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "application/json")
        data = json.loads(body)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["name"], "光枢 Agent")
        self.assertEqual(data["version"], "0.8.0")
        self.assertFalse(data["llm_configured"])
        self.assertEqual(data["providers_configured"], 0)
        self.assertEqual(data["mode"], "mock")

    def test_index_page_is_chinese_chat(self):
        status, content_type, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "text/html")
        self.assertIn("光枢 Agent", body)

    def test_chat_round_trip_utf8(self):
        payload = json.dumps(
            {"message": "记一下：平安夜建了仓库"}, ensure_ascii=False
        ).encode("utf-8")
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/chat",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with urllib.request.urlopen(request, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data["tool"], "save_note")
        self.assertIn("平安夜建了仓库", data["reply"])
        self.assertIn("provider", data)
        self.assertIn("model", data)

    def test_chat_bad_json_returns_400(self):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/chat",
            data=b"not-json",
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_providers_endpoint_lists_free_models_without_keys(self):
        status, content_type, body = self._get("/api/providers")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["configured_count"], 0)
        ids = [p["id"] for p in data["providers"]]
        self.assertIn("bigmodel", ids)      # 国内真免费
        self.assertIn("openrouter", ids)    # 国际真免费
        self.assertIn("dashscope", ids)     # 试用额度
        self.assertIn("deepseek", ids)      # 顶级自备 Key 分组（非免费）
        self.assertEqual(len(data["categories"]), 31)
        for provider in data["providers"]:
            if provider["api_kind"] != "local":  # 开源本地类无需 Key
                self.assertFalse(provider["configured"])
            self.assertIn(provider["tier"], ("free", "trial", "premium"))
            self.assertNotIn("api_key", provider)

    def test_unknown_path_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
