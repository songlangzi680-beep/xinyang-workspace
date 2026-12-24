import tempfile
import unittest
from pathlib import Path

from xinyang_agent.memory import Memory


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.memory = Memory(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.memory.close()
        self.tmp.cleanup()

    def test_messages_round_trip_in_order(self):
        self.memory.add_message("user", "你好")
        self.memory.add_message("assistant", "你好，lele")
        messages = self.memory.recent_messages()
        self.assertEqual([m["role"] for m in messages], ["user", "assistant"])
        self.assertEqual(messages[1]["content"], "你好，lele")

    def test_long_term_memory(self):
        self.memory.add_memory("lele 喜欢看日出")
        memories = self.memory.list_memories()
        self.assertEqual(len(memories), 1)
        self.assertEqual(memories[0]["content"], "lele 喜欢看日出")

    def test_notes(self):
        self.memory.add_note("第一条笔记")
        self.memory.add_note("第二条笔记")
        notes = self.memory.list_notes()
        self.assertEqual(len(notes), 2)
        self.assertEqual(notes[0]["content"], "第二条笔记")  # 最新的在前

    def test_todos_and_complete(self):
        todo_id = self.memory.add_todo("买牛奶")
        self.assertEqual(len(self.memory.list_todos()), 1)
        self.assertTrue(self.memory.complete_todo(todo_id))
        self.assertEqual(self.memory.list_todos(), [])
        self.assertEqual(len(self.memory.list_todos(include_done=True)), 1)

    def test_empty_content_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add_note("   ")
        with self.assertRaises(ValueError):
            self.memory.add_todo("")

    def test_persistence_across_reopen(self):
        path = Path(self.tmp.name) / "persist.db"
        first = Memory(path)
        first.add_note("重启后还在")
        first.close()
        second = Memory(path)
        try:
            self.assertEqual(second.list_notes()[0]["content"], "重启后还在")
        finally:
            second.close()


if __name__ == "__main__":
    unittest.main()
