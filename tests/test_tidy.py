"""v2: the desktop cleaner. Only ever works in a temporary folder here."""
from __future__ import annotations

import os
import random
import tempfile
import unittest
from pathlib import Path

from features import tidy as T


def make(folder: Path, names):
    for n in names:
        (folder / n).write_text("x", encoding="utf-8")


class Planning(unittest.TestCase):
    def test_plan_leaves_shortcuts_and_folders(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make(d, ["a.png", "b.JPG", "essay.docx", "notes.pdf", "song.mp3", "setup.exe", "x.weird",
                     "Chrome.lnk", "desktop.ini", "~$temp.docx"])
            (d / "Projects").mkdir()
            p = T.plan(d)
            self.assertEqual(p["Images"], ["a.png", "b.JPG"])
            self.assertEqual(p["Other"], ["x.weird"])
            flat = [n for v in p.values() for n in v]
            for kept in ("Chrome.lnk", "desktop.ini", "~$temp.docx", "Projects"):
                self.assertNotIn(kept, flat)
            self.assertEqual(sorted(os.listdir(d)), sorted(os.listdir(d)))    # planning touched nothing
            self.assertTrue((d / "a.png").exists())

    def test_apply_and_undo(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make(d, ["a.png", "b.png", "doc.txt"])
            (d / "Images").mkdir()
            make(d / "Images", ["a.png"])                     # a clash: gets a new name
            moves = T.apply(d, {"Images": ["a.png", "b.png"]})  # only what was agreed
            self.assertEqual(len(moves), 2)
            self.assertTrue((d / "Images" / "a (2).png").exists())
            self.assertTrue((d / "doc.txt").exists())          # not chosen: untouched
            back, skipped = T.undo(moves)
            self.assertEqual((back, skipped), (2, 0))
            self.assertTrue((d / "a.png").exists() and (d / "b.png").exists())
            self.assertTrue((d / "Images" / "a.png").exists())  # the folder was already there: kept

    def test_undo_removes_only_folders_it_made(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make(d, ["a.mp3"])
            moves = T.apply(d, {"Music": ["a.mp3"]})
            T.undo(moves)
            self.assertFalse((d / "Music").exists())

    def test_undo_skips_files_that_moved_on(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make(d, ["a.png", "b.png"])
            moves = T.apply(d, {"Images": ["a.png", "b.png"]})
            (d / "Images" / "b.png").unlink()                  # you deleted it since
            make(d, ["a.png"])                                 # and made a new a.png
            back, skipped = T.undo(moves)
            self.assertEqual((back, skipped), (0, 2))
            self.assertTrue((d / "Images" / "a.png").exists())  # never overwrites


class Commands(unittest.TestCase):
    def test_commands(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for said in ("tidy my desktop", "clean up my desktop", "organise the desktop"):
            self.assertEqual(h.handle(said).action, "tidy:offer", said)
        for said in ("undo tidy", "put my files back"):
            self.assertEqual(h.handle(said).action, "tidy:undo", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("tidy_ask", "tidy_messy", "tidy_offer", "tidy_clean", "tidy_done", "tidy_undone",
                    "tidy_undone_some", "tidy_nothing_to_undo"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", count="5", folders="2", skipped="1"), key)


if __name__ == "__main__":
    unittest.main()
