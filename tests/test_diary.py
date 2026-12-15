"""v2: the nightly diary."""
from __future__ import annotations

import random
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from features.diary import Diary, compose, new_log, nice_name


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def busy_log():
    log = new_log(datetime(2026, 12, 15).date())
    log["opens"] = {"chrome.exe": 47, "code.exe": 12}
    log["kind_s"] = {"code": 3 * 3600, "youtube": 70 * 60}
    log["counts"] = {"task": 3, "pomodoro": 2, "fed": 1, "fell": 1}
    log["active_s"] = 6 * 3600
    log["first"], log["last"] = 9 * 60, 22 * 60
    return log


class Compose(unittest.TestCase):
    def test_funny_entry(self):
        lines = compose(busy_log(), "sass", "Sam", random.Random(3))
        self.assertTrue(lines[0].startswith("Dear diary"))
        self.assertLessEqual(len(lines), 6)
        self.assertTrue(any("Chrome" in l and "47" in l for l in lines), lines)

    def test_quiet_day(self):
        lines = compose(new_log(datetime(2026, 12, 15).date()), "chill", "Sam", random.Random(1))
        self.assertEqual(len(lines), 3)

    def test_every_fact_has_both_modes(self):
        log = busy_log()
        log["counts"].update(pat=4, annoyed=3, chat=6, found=1, walks=4, hungry=1)
        log["opens"].update({f"app{i}.exe": 1 for i in range(12)})
        log["last"] = 25 * 60
        log["active_s"] = 10 * 3600
        for mode in ("chill", "sass"):
            for seed in range(5):
                self.assertTrue(all(compose(log, mode, "Sam", random.Random(seed))))

    def test_names(self):
        self.assertEqual(nice_name("CHROME.EXE"), "Chrome")
        self.assertEqual(nice_name("obscure.exe"), "Obscure")


class Logging(unittest.TestCase):
    def test_counts_visits_and_time(self):
        d = Diary(clock=Clock(datetime(2026, 12, 15, 10, 0)))
        for exe in ("chrome.exe", "chrome.exe", "code.exe", "chrome.exe"):
            d.saw(exe, None if exe == "chrome.exe" else "code", 3.0, True)
        self.assertEqual(d.log["opens"], {"chrome.exe": 2, "code.exe": 1})
        self.assertEqual(d.log["kind_s"], {"code": 3.0})
        self.assertEqual(d.log["active_s"], 12.0)
        self.assertEqual(d.log["first"], 600)

    def test_due_in_the_evening_once(self):
        c = Clock(datetime(2026, 12, 15, 18, 0))
        saved = {}
        d = Diary(save=saved.update, clock=c)
        d.active(10 * 60)
        self.assertFalse(d.due())
        c.t = datetime(2026, 12, 15, 21, 30)
        self.assertTrue(d.due())
        d.write("chill", "Sam")
        self.assertFalse(d.due())
        self.assertEqual(Diary(saved, clock=c).latest()["day"], "2026-12-15")   # survives a restart
        c.t = datetime(2026, 12, 16, 1, 0)                  # 1am is still the same diary day
        self.assertFalse(d.due())

    def test_missed_day_written_late(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = Clock(datetime(2026, 12, 15, 14, 0))
            txt = Path(tmp) / "diary.txt"
            d = Diary(clock=c, txt_path=txt)
            d.active(2 * 3600)
            d.note("task", 2)
            c.t = datetime(2026, 12, 16, 9, 0)
            late = d.roll_over("chill", "Sam")
            self.assertEqual(late["day"], "2026-12-15")
            self.assertEqual(d.log["day"], "2026-12-16")
            self.assertIn("Tuesday 15 December 2026", txt.read_text(encoding="utf-8"))

    def test_tiny_day_not_written(self):
        c = Clock(datetime(2026, 12, 15, 14, 0))
        d = Diary(clock=c)
        d.active(60)
        c.t += timedelta(days=1)
        self.assertIsNone(d.roll_over("chill", "Sam"))
        self.assertIsNone(d.latest())


class Commands(unittest.TestCase):
    def test_read_diary(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for said in ("read your diary", "show me your diary", "diary", "can i see your diary?"):
            self.assertEqual(h.handle(said).action, "diary:show", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("diary_written", "diary_show", "diary_empty", "diary_late"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"))


if __name__ == "__main__":
    unittest.main()
