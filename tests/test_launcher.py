"""v2: quick launcher (no apps are started here)."""
from __future__ import annotations

import random
import sys
import unittest
from unittest import mock

from features import launcher as Lc

APPS = {
    "visual studio code": r"C:\sm\Visual Studio Code.lnk",
    "google chrome": r"C:\sm\Google Chrome.lnk",
    "spotify": r"C:\sm\Spotify.lnk",
    "word": r"C:\sm\Word.lnk",
    "microsoft edge": r"C:\sm\Microsoft Edge.lnk",
    "obs studio": r"C:\sm\OBS Studio.lnk",
    "youtube": r"C:\sm\Chrome Apps\YouTube.lnk",
}


class Resolve(unittest.TestCase):
    def test_apps(self):
        self.assertEqual(Lc.find_app("VS Code", APPS)[0], "visual studio code")
        self.assertEqual(Lc.find_app("vscode", APPS)[0], "visual studio code")
        self.assertEqual(Lc.find_app("chrome", APPS)[0], "google chrome")
        self.assertEqual(Lc.find_app("the obs app", APPS)[0], "obs studio")
        self.assertIsNone(Lc.find_app("photoshop", APPS))

    @unittest.skipUnless(sys.platform == "win32", "about Windows")
    def test_folders_and_tools(self):
        kind, name, target = Lc.resolve("downloads", APPS)
        self.assertEqual(kind, "folder")
        self.assertTrue(target.lower().endswith("downloads"), target)
        self.assertEqual(Lc.resolve("calculator", APPS)[2], "calc.exe")
        self.assertEqual(Lc.resolve("task manager", APPS)[2], "taskmgr.exe")
        self.assertEqual(Lc.resolve("recycle bin", APPS)[2], "shell:RecycleBinFolder")

    def test_nothing(self):
        self.assertIsNone(Lc.resolve("zzqx", APPS))


class Commands(unittest.TestCase):
    def setUp(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        self.h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        self.h.ai_ready = lambda: True
        self.p = mock.patch.object(Lc, "shortcuts", return_value=APPS)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_open(self):
        r = self.h.handle("open vs code")
        self.assertEqual(r.launch, APPS["visual studio code"])
        self.assertIsNone(r.url)
        r = self.h.handle("open downloads")
        self.assertTrue(r.launch.lower().endswith("downloads"))
        self.assertIn("Downloads", r.text)

    @unittest.skipUnless(sys.platform == "win32", "about Windows")
    def test_sites_still_win_unless_exact_app(self):
        r = self.h.handle("open google")              # Chrome must not hijack google.com
        self.assertIsNone(r.launch)
        self.assertIn("google.com", r.url)
        r = self.h.handle("open spotify")             # the installed app, exactly named
        self.assertEqual(r.launch, APPS["spotify"])
        r = self.h.handle("open youtube")             # a Chrome web-app shortcut: the site instead
        self.assertIsNone(r.launch)
        self.assertIn("youtube.com", r.url)

    def test_lines(self):
        from brain.lines import pick
        for key in ("launch_app", "launch_folder", "launch_failed"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="VS Code"))


if __name__ == "__main__":
    unittest.main()
