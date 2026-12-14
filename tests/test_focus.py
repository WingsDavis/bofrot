"""Tests for the Pomodoro timer, the nudges and their commands."""
from __future__ import annotations

import random
import unittest
from datetime import datetime, timedelta

from brain.commands import CommandHandler
from data.memory import Memory
from features import pomodoro as P
from features.nudges import Nudges

T0 = datetime(2026, 12, 14, 15, 0)


class Timer(unittest.TestCase):
    def test_full_cycle(self):
        p = P.Pomodoro(autosave=False)
        p.start(T0)
        now, events = T0, []
        for _ in range(8):
            now += timedelta(seconds=p.remaining(now) + 1)
            events.append(p.tick(now))
        self.assertEqual(events, [P.FOCUS_DONE, P.BREAK_DONE] * 3 + [P.FOCUS_DONE_LONG, P.CYCLE_DONE])
        self.assertFalse(p.running)
        self.assertEqual(p.done_today(now.date()), 4)

    def test_lengths(self):
        p = P.Pomodoro(autosave=False)
        p.start(T0)
        self.assertEqual(p.remaining(T0), 25 * 60)
        p.tick(T0 + timedelta(minutes=25))
        self.assertEqual(p.phase, P.BREAK)
        self.assertEqual(p.remaining(T0 + timedelta(minutes=25)), 5 * 60)

    def test_nothing_happens_early(self):
        p = P.Pomodoro(autosave=False)
        p.start(T0)
        self.assertIsNone(p.tick(T0 + timedelta(minutes=24, seconds=59)))
        self.assertAlmostEqual(p.progress(T0 + timedelta(minutes=12.5)), 0.5)

    def test_pause_freezes_time(self):
        p = P.Pomodoro(autosave=False)
        p.start(T0)
        p.pause(T0 + timedelta(minutes=10))
        later = T0 + timedelta(hours=3)
        self.assertIsNone(p.tick(later))
        self.assertEqual(p.remaining(later), 15 * 60)
        p.resume(later)
        self.assertEqual(p.remaining(later + timedelta(minutes=5)), 10 * 60)

    def test_custom_length_repeats(self):
        p = P.Pomodoro(autosave=False)
        p.start(T0, 50)
        now = T0 + timedelta(minutes=50)
        p.tick(now)
        now += timedelta(minutes=5)
        self.assertEqual(p.tick(now), P.BREAK_DONE)
        self.assertEqual(p.remaining(now), 50 * 60)

    def test_clock(self):
        self.assertEqual(P.clock(25 * 60), "25:00")
        self.assertEqual(P.clock(65.4), "1:05")


class NudgeTimes(unittest.TestCase):
    def test_staggered_and_repeating(self):
        n = Nudges(now=T0)
        self.assertIsNone(n.due(T0 + timedelta(minutes=59)))
        self.assertEqual(n.due(T0 + timedelta(minutes=60)), "water")
        n.done("water", T0 + timedelta(minutes=60))
        self.assertIsNone(n.due(T0 + timedelta(minutes=89)))
        self.assertEqual(n.due(T0 + timedelta(minutes=90)), "stretch")

    def test_off_and_back_on_keeps_interval(self):
        saved = {}
        n = Nudges({"water": 45}, saved.update, now=T0)
        n.disable("water")
        n.disable("stretch")
        self.assertIsNone(n.due(T0 + timedelta(days=1)))
        self.assertLess(saved["water"], 0)
        self.assertEqual(n.enable("water", T0), 45)
        self.assertEqual(saved["water"], 45)

    def test_interval_limits(self):
        n = Nudges(now=T0)
        self.assertEqual(n.set_interval("stretch", 1, T0), 5)
        self.assertEqual(n.set_interval("stretch", 9999, T0), 600)


def make() -> tuple[CommandHandler, list]:
    now = [T0]
    h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(4), lambda: now[0])
    return h, now


class Commands(unittest.TestCase):
    def test_start_status_pause_stop(self):
        h, now = make()
        r = h.handle("start pomodoro")
        self.assertTrue(r.pomodoro_changed)
        self.assertIn("25 minutes", r.text)
        now[0] += timedelta(minutes=10)
        self.assertIn("15 minutes", h.handle("how long left").text)
        self.assertTrue(h.handle("pause").pomodoro_changed)
        self.assertTrue(h.features.pomodoro.paused)
        h.handle("resume")
        self.assertFalse(h.features.pomodoro.paused)
        h.handle("stop pomodoro")
        self.assertFalse(h.features.pomodoro.running)

    def test_custom_lengths(self):
        for text in ("start a 50 minute pomodoro", "pomodoro for 50 minutes", "focus for 50 minutes"):
            h, _ = make()
            self.assertIn("50 minutes", h.handle(text).text, text)

    def test_one_minute_is_singular(self):
        h, _ = make()
        text = h.handle("focus for 1 minute").text
        self.assertIn("1 minute", text)
        self.assertNotIn("1 minutes", text)

    def test_nothing_running(self):
        h, _ = make()
        for text in ("pause", "how long left", "stop pomodoro"):
            self.assertFalse(h.handle(text).pomodoro_changed, text)

    def test_nudge_commands(self):
        h, _ = make()
        self.assertIn("45 minutes", h.handle("remind me to drink water every 45 minutes").text)
        self.assertEqual(h.features.nudges.interval("water"), 45)
        self.assertIn("2 hours", h.handle("stretch every 2 hours").text)
        h.handle("turn off water reminders")
        self.assertFalse(h.features.nudges.enabled("water"))
        h.handle("stop nudging me")
        self.assertFalse(h.features.nudges.enabled("stretch"))
        h.handle("nudges on")
        self.assertEqual(h.features.nudges.interval("water"), 45)

    def test_one_off_reminder_is_not_a_nudge(self):
        h, _ = make()
        h.handle("remind me in 20 minutes to drink water")
        self.assertEqual(len(h.features.reminders), 1)
        self.assertEqual(h.features.nudges.interval("water"), 60)


if __name__ == "__main__":
    unittest.main()
