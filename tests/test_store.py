import tempfile
import unittest
from pathlib import Path

from mctl.store import SessionStore


class TestSessionStore(unittest.TestCase):
    def test_append_get_and_clear_turns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SessionStore(Path(tmp) / "m.db")
            store.append_turn("s1", "user", "Hello")
            store.append_turn("s1", "assistant", "Hi there!")
            turns = store.get_recent_turns("s1", limit=10)
            self.assertEqual(len(turns), 2)
            self.assertEqual(turns[0]["role"], "user")
            self.assertEqual(turns[1]["content"], "Hi there!")
            self.assertEqual(store.list_sessions(), ["s1"])
            store.clear_session("s1")
            self.assertEqual(store.get_recent_turns("s1"), [])


if __name__ == "__main__":
    unittest.main()
