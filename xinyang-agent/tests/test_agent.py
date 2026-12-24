import unittest

from xinyang_agent.agent import Agent
from xinyang_agent.llm import LLMClient
from xinyang_agent.memory import Memory


class FakeLLM(LLMClient):
    """不发网络请求的假 LLM，用来测 Agent 的 LLM 分支。"""

    def __init__(self, reply="假大模型的回复", fail=False):
        super().__init__(api_key="test-key")
        self.reply = reply
        self.fail = fail
        self.seen_messages = None

    def chat(self, messages):
        self.seen_messages = messages
        if self.fail:
            from xinyang_agent.llm import LLMError
            raise LLMError("模拟故障")
        return self.reply


class AgentMockIntentTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(":memory:")
        self.agent = Agent(memory=self.memory, llm=LLMClient())  # 未配置 -> mock

    def tearDown(self):
        self.memory.close()

    def test_save_and_list_note(self):
        result = self.agent.handle_message("记一下：明天去看日出")
        self.assertEqual(result["tool"], "save_note")
        self.assertIn("明天去看日出", result["reply"])

        result = self.agent.handle_message("我的笔记")
        self.assertEqual(result["tool"], "list_notes")
        self.assertIn("明天去看日出", result["reply"])

    def test_add_and_list_todo(self):
        result = self.agent.handle_message("提醒我晚上给妈妈打电话")
        self.assertEqual(result["tool"], "add_todo")
        self.assertIn("晚上给妈妈打电话", result["reply"])

        result = self.agent.handle_message("待办：买牛奶")
        self.assertEqual(result["tool"], "add_todo")

        result = self.agent.handle_message("我的待办")
        self.assertEqual(result["tool"], "list_todos")
        self.assertIn("买牛奶", result["reply"])
        self.assertIn("打电话", result["reply"])

    def test_current_time_intent(self):
        result = self.agent.handle_message("现在几点")
        self.assertEqual(result["tool"], "current_time")
        self.assertIn("现在是", result["reply"])

    def test_remember_and_recall(self):
        result = self.agent.handle_message("记住：我喜欢喝乌龙茶")
        self.assertEqual(result["tool"], "save_memory")

        result = self.agent.handle_message("你记得什么")
        self.assertIn("乌龙茶", result["reply"])

    def test_mock_conversation(self):
        result = self.agent.handle_message("你好")
        self.assertEqual(result["mode"], "mock")
        self.assertIn("信仰 Agent", result["reply"])

        result = self.agent.handle_message("你能做什么")
        self.assertIn("记一下", result["reply"])

        result = self.agent.handle_message("随便聊聊宇宙的尽头")
        self.assertEqual(result["mode"], "mock")
        self.assertIsNone(result["tool"])

    def test_empty_message_rejected(self):
        with self.assertRaises(ValueError):
            self.agent.handle_message("   ")

    def test_conversation_is_stored(self):
        self.agent.handle_message("你好")
        messages = self.memory.recent_messages()
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")


class AgentLLMTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(":memory:")

    def tearDown(self):
        self.memory.close()

    def test_llm_branch_with_memory_injected(self):
        fake = FakeLLM(reply="好的，我来帮你规划。")
        agent = Agent(memory=self.memory, llm=fake)
        agent.handle_message("记住：我喜欢看日出")
        result = agent.handle_message("帮我规划周末")
        self.assertEqual(result["mode"], "llm")
        self.assertEqual(result["reply"], "好的，我来帮你规划。")
        system = fake.seen_messages[0]["content"]
        self.assertIn("我喜欢看日出", system)

    def test_tool_intent_wins_over_llm(self):
        fake = FakeLLM()
        agent = Agent(memory=self.memory, llm=fake)
        result = agent.handle_message("记一下：工具优先")
        self.assertEqual(result["tool"], "save_note")
        self.assertIsNone(fake.seen_messages)

    def test_llm_failure_falls_back_to_mock(self):
        agent = Agent(memory=self.memory, llm=FakeLLM(fail=True))
        result = agent.handle_message("你好")
        self.assertEqual(result["mode"], "mock")
        self.assertIn("大模型暂时连不上", result["reply"])


if __name__ == "__main__":
    unittest.main()
