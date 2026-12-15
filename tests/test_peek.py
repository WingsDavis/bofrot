"""v2: peekaboo behind window edges."""
from __future__ import annotations

import random
import unittest


class Commands(unittest.TestCase):
    def test_peek_commands(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for said in ("peekaboo", "play peekaboo", "hide behind my window", "peek"):
            self.assertEqual(h.handle(said).action, "peek:go", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("peek_ask", "peek_boo", "peek_spotted", "peek_done", "peek_no_room"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"), key)


if __name__ == "__main__":
    unittest.main()


class Climbing(unittest.TestCase):
    def test_climb_commands(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for said in ("climb the wall", "go climbing", "climb"):
            self.assertEqual(h.handle(said).action, "climb:go", said)
        for said in ("hang from the top", "go hang"):
            self.assertEqual(h.handle(said).action, "climb:top", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("climb_ask", "climb_cling", "climb_hang", "climb_land"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"), key)


class Dreams(unittest.TestCase):
    def test_dream_answer(self):
        from brain.commands import CommandHandler
        from character.effects import Dream
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        Dream.last = None
        self.assertIn("haven't dreamt", h.handle("what were you dreaming about?").text)
        for what in Dream.DREAMS:
            Dream.last = what
            r = h.handle("what did you dream about")
            self.assertIsNone(r.ai_query)
            self.assertTrue(r.text)
        Dream.last = None

    def test_cycle(self):
        from character.effects import Dream
        d = Dream(0.0)
        seen = {d.dream_at(t * Dream.PERIOD) for t in range(len(Dream.DREAMS))}
        self.assertEqual(seen, set(Dream.DREAMS))
