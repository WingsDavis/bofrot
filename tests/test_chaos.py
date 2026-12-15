"""v2: chaos mode."""
from __future__ import annotations

import random
import unittest

from character import chaos as C


class Commands(unittest.TestCase):
    def action(self, text):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        return h.handle(text).action

    def test_chaos_commands(self):
        self.assertEqual(self.action("chaos mode on"), "chaos:on")
        self.assertEqual(self.action("turn off chaos mode"), "chaos:off")
        self.assertEqual(self.action("surprise me"), "chaos:go")
        self.assertEqual(self.action("let's play hide and seek"), "chaos:hide")
        self.assertEqual(self.action("Do a dance!"), "chaos:dance")
        self.assertEqual(self.action("grab my cursor"), "chaos:grab_cursor")
        self.assertEqual(self.action("steal the mouse"), "chaos:grab_cursor")

    def test_every_event_exists(self):
        for name in C.EVENTS:
            self.assertTrue(callable(getattr(C.Chaos, f"_{name}", None)), name)

    def test_lines(self):
        from brain.lines import pick
        for key in ("chaos_on", "chaos_off", "chaos_go", "chaos_hide_ask", "chaos_dance_ask", "chaos_doze_start",
                    "chaos_doze_wake", "chaos_just_kidding", "chaos_hide_start", "chaos_found", "chaos_hide_give_up",
                    "chaos_cursor_caught", "chaos_cursor_laugh", "chaos_grab_ask"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"), key)

    def test_off_by_default(self):
        from data.settings import DEFAULTS
        self.assertFalse(DEFAULTS["chaos_mode"])


if __name__ == "__main__":
    unittest.main()
