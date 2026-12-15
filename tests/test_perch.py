"""v2: perching on windows."""
from __future__ import annotations

import random
import unittest


class Commands(unittest.TestCase):
    def action(self, text):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        return h.handle(text).action

    def test_perch_commands(self):
        for said in ("perch", "sit on my window", "get on the window", "climb up", "jump onto the window"):
            self.assertEqual(self.action(said), "perch:go", said)
        for said in ("get down", "come down", "hop down"):
            self.assertEqual(self.action(said), "perch:down", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("perch_go_ask", "perch_up", "perch_down", "perch_no_room", "perch_fall_moved", "perch_fall_gone"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"), key)


if __name__ == "__main__":
    unittest.main()
