"""v2: window awareness."""
from __future__ import annotations

import unittest

from features import windows as W


class Classify(unittest.TestCase):
    def test_kinds(self):
        c = W.classify
        self.assertEqual(c("Code.exe", "app.py - bofrot - Visual Studio Code"), "code")
        self.assertEqual(c("chrome.exe", "lofi beats - YouTube - Google Chrome"), "youtube")
        self.assertEqual(c("msedge.exe", "notes.pdf - Microsoft Edge"), "pdf")
        self.assertEqual(c("AcroRd32.exe", "Adobe Acrobat"), "pdf")
        self.assertEqual(c("Spotify.exe", "Spotify Premium"), "music")
        self.assertEqual(c("WINWORD.EXE", "Essay - Word"), "word")
        self.assertEqual(c("steam.exe", "Steam"), "game")
        self.assertEqual(c("WindowsTerminal.exe", "PowerShell"), "terminal")
        self.assertEqual(c("chrome.exe", "Netflix - Google Chrome"), "video")
        self.assertIsNone(c("chrome.exe", "Google - Google Chrome"))
        self.assertIsNone(c("notepad.exe", "Untitled - Notepad"))
        self.assertEqual(c("someGame.exe", "", fullscreen=True), "game")


class Watch(unittest.TestCase):
    def test_reacts_after_staying_a_while(self):
        w = W.WindowWatch()
        self.assertIsNone(w.update(0, "code"))
        self.assertIsNone(w.update(5, "code"))
        self.assertEqual(w.update(9, "code"), "code")
        self.assertIsNone(w.update(12, "code"))                        # once per visit

    def test_switching_resets_and_cooldowns(self):
        w = W.WindowWatch()
        w.update(0, "code")
        w.update(9, "code")                                             # reacted at 9
        w.update(10, "youtube")
        self.assertIsNone(w.update(20, "youtube"))                     # any-cooldown (4 min)
        w.update(300, "pdf")
        self.assertEqual(w.update(310, "pdf"), "pdf")
        w.update(320, "code")
        self.assertIsNone(w.update(800, "code"))                       # code again too soon (25 min)

    def test_busy_means_try_again(self):
        w = W.WindowWatch()
        w.update(0, "code")
        self.assertEqual(w.update(9, "code"), "code")
        w.not_now()
        self.assertEqual(w.update(12, "code"), "code")

    def test_lines(self):
        from brain.lines import pick
        for kind in ("code", "terminal", "youtube", "video", "pdf", "music", "word", "excel", "slides", "chat", "game"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(f"app_{kind}", mode, name="Sam"), kind)


if __name__ == "__main__":
    unittest.main()
