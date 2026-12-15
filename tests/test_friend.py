"""v2: Bofrot's friend Pip."""
from __future__ import annotations

import random
import unittest

from features import friend as F


class Chats(unittest.TestCase):
    def test_scripts(self):
        for chat in F.CHATS:
            self.assertGreaterEqual(len(chat), 3)
            self.assertEqual(chat[0][0], "P")                       # Pip always opens
            for who, line in chat:
                self.assertIn(who, ("P", "B"))
                self.assertTrue(line.format(name="Sam").isascii())

    def test_gap(self):
        rng = random.Random(1)
        for _ in range(50):
            self.assertTrue(3 * 3600 <= F.next_gap(rng) <= 6 * 3600)


class Recolour(unittest.TestCase):
    def test_orange_turns_teal_and_black_stays(self):
        from PySide6.QtGui import QColor, QImage
        img = QImage(3, 1, QImage.Format.Format_ARGB32)
        img.setPixelColor(0, 0, QColor("#F7913D"))       # orange trim
        img.setPixelColor(1, 0, QColor("#1A1A1A"))       # outline
        img.setPixelColor(2, 0, QColor(0, 0, 0, 0))      # transparent
        out = F.recolor()(img)
        teal = out.pixelColor(0, 0)
        self.assertTrue(160 <= teal.hsvHue() <= 185, teal.name())
        self.assertEqual(out.pixelColor(1, 0).name(), "#1a1a1a")
        self.assertEqual(out.pixelColor(2, 0).alpha(), 0)


class Commands(unittest.TestCase):
    def test_call(self):
        from brain.commands import CommandHandler
        from brain.lines import pick
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for text in ("call your friend", "invite pip", "where's pip?", "do you have any friends?"):
            self.assertEqual(h.handle(text).action, "friend:call", text)
        for key in ("friend_call", "friend_bye", "friend_poked"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"))


if __name__ == "__main__":
    unittest.main()
