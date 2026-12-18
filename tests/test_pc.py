"""Doing things on the PC when asked: what's understood, and that he never claims what didn't happen."""
from __future__ import annotations

import tempfile
import sys
import unittest
from pathlib import Path

from brain import pc_cmds
from brain.ai import asked_for, parse_answer
from brain.commands import CommandHandler
from data.memory import Memory
from features import launcher, pc


def make(ai: bool = False) -> CommandHandler:
    h = CommandHandler(Memory(autosave=False), lambda: "sass")
    h.ai_ready = lambda: ai
    return h


class Understanding(unittest.TestCase):
    def test_actions(self):
        for said, action in (
                ("turn the volume up", "volume:+10"), ("turn it down a bit", "volume:-10"), ("volume 40", "volume:40"),
                ("set the volume to 35%", "volume:35"), ("mute my laptop", "volume:mute"), ("unmute the pc", "volume:unmute"),
                ("turn off the sound", "volume:mute"), ("set brightness to 60", "brightness:60"), ("dim the screen", "brightness:-20"),
                ("take a screenshot", "shot:"), ("lock my pc", "lock:"), ("minimise everything", "desktop:"),
                ("show my desktop", "desktop:"), ("bring my windows back", "undesktop:"), ("close Chrome", "close:Chrome"),
                ("close this window", "close:this"), ("shut the notepad window", "close:notepad window"),
                ("minimize Spotify", "min:Spotify"), ("maximise word", "max:word"),
                ("Could you make me a folder called Exam Notes please", "folder:Exam Notes"), ("create a new folder", "folder:New folder"),
                ("hey can you close chrome for me", "close:chrome"), ("I want you to take a screenshot now", "shot:")):
            self.assertEqual(make().handle(said).action, "pc:" + action, said)

    def test_not_these(self):
        for said in ("mute", "turn off my pc", "close your diary", "close it", "switch to sass mode", "open youtube", "stop"):
            self.assertFalse((make().handle(said).action or "").startswith("pc:"), said)

    def test_timer_is_a_reminder(self):
        h = make()
        self.assertTrue(h.handle("set a timer for 10 minutes").reminders_changed)
        self.assertTrue(h.handle("start a 5 minute timer").reminders_changed)

    def test_polite_requests_work(self):
        self.assertIn("youtube", make(True).handle("could you please open youtube for me").url or "")
        self.assertTrue(make().handle("can you remind me in 10 minutes to stretch please").reminders_changed)

    def test_two_jobs_go_to_the_ai(self):
        self.assertTrue(make(True).handle("open youtube and turn the volume up").ai_query)
        self.assertFalse(pc_cmds.two_things("remind me at 5pm to call mum and close the door"))

    def test_steal_this_one(self):
        self.assertEqual(make().handle("steal my Essay folder").action, "icon:steal:Essay")
        self.assertEqual(make().handle("steal an icon").action, "chaos:steal")


class Honest(unittest.TestCase):
    def test_promises_without_doing(self):
        for said, answer in (("open my downloads", "Sure thing."), ("hmm can you help", "On it!"), ("yes", "Opening it now.")):
            self.assertTrue(pc_cmds.empty_promise(said, answer), said)
        self.assertFalse(pc_cmds.empty_promise("how was your day", "Long. I counted pixels."))

    def test_ai_needs_you_to_ask(self):
        self.assertFalse(asked_for("close chrome", "chrome is so slow today"))
        self.assertTrue(asked_for("close chrome", "get chrome out of here, close it"))
        self.assertFalse(asked_for("take a screenshot", "I'm bored"))

    def test_no_dashes(self):
        self.assertEqual(parse_answer("[smug] Bold — but fine.").text, "Bold, but fine.")


class Doing(unittest.TestCase):
    def test_picks_the_right_windows(self):
        W = pc.Window
        open_ = [W(1, "Inbox - Google Chrome", "chrome"), W(2, "essay.docx - Word", "winword"), W(3, "YouTube", "chrome")]
        self.assertEqual([w.hwnd for w in pc.pick("chrome", open_)], [1, 3])
        self.assertEqual([w.hwnd for w in pc.pick("word", open_)], [2])
        self.assertEqual([w.hwnd for w in pc.pick("the youtube window", open_)], [3])
        for vague in ("everything", "it", "", "spotify"):
            self.assertEqual(pc.pick(vague, open_), [])

    def test_folder_names(self):
        self.assertEqual(pc.folder_name('a/b:c*  d.'), "a b c d")
        self.assertEqual(pc.folder_name("..\\..\\evil"), "evil")
        self.assertEqual(pc.folder_name("CON"), "")

    @unittest.skipUnless(sys.platform == "win32", "about Windows")
    def test_new_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, launcher.known_folder = launcher.known_folder, lambda guid: tmp
            try:
                self.assertEqual(pc.do("folder:Plans")[:2], (True, "pc_folder"))
                self.assertTrue((Path(tmp) / "Plans").is_dir())
                self.assertEqual(pc.do("folder:Plans")[:2], (False, "pc_folder_exists"))
            finally:
                launcher.known_folder = old

    def test_never_touches_your_files(self):
        source = Path(pc.__file__).read_text(encoding="utf-8")
        for risky in ("unlink", "shutil", "os.remove", "rename", "rmdir", "TerminateProcess", "taskkill"):
            self.assertNotIn(risky, source)

    def test_things_on_the_desktop(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("Essay final.docx", "virus.exe", "run.bat"):
                (Path(tmp) / name).touch()
            (Path(tmp) / "Games").mkdir()
            find = lambda q: (launcher.on_desktop(q, [Path(tmp)]) or (None,))[0]
            self.assertEqual((find("my essay"), find("games folder"), find("virus"), find("run")), ("Essay final", "Games", None, None))


if __name__ == "__main__":
    unittest.main()
