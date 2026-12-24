import unittest

from xinyang_agent.memory import Memory
from xinyang_agent.tools import Tool, ToolRegistry, create_default_tools


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(":memory:")
        self.tools = create_default_tools(self.memory)

    def tearDown(self):
        self.memory.close()

    def test_default_tools_registered(self):
        names = {t["name"] for t in self.tools.list()}
        self.assertEqual(
            names,
            {"current_time", "save_note", "list_notes", "add_todo", "list_todos"},
        )

    def test_current_time(self):
        info = self.tools.call("current_time")
        self.assertIn("text", info)
        self.assertRegex(info["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertRegex(info["time"], r"^\d{2}:\d{2}:\d{2}$")

    def test_note_and_todo_tools(self):
        saved = self.tools.call("save_note", content="工具保存的笔记")
        self.assertEqual(saved["content"], "工具保存的笔记")
        self.assertEqual(len(self.tools.call("list_notes")), 1)

        todo = self.tools.call("add_todo", content="工具添加的待办")
        self.assertFalse(todo["done"])
        self.assertEqual(len(self.tools.call("list_todos")), 1)

    def test_unknown_tool_raises(self):
        with self.assertRaises(KeyError):
            self.tools.call("不存在的工具")

    def test_registry_custom_tool(self):
        registry = ToolRegistry()
        registry.register(Tool("echo", "原样返回", lambda text: text))
        self.assertIn("echo", registry)
        self.assertEqual(registry.call("echo", text="信仰"), "信仰")


if __name__ == "__main__":
    unittest.main()
