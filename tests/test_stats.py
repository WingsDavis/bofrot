"""Tests for system stats: watchers and the "how's my PC" commands (fake readings)."""
from __future__ import annotations

import random
import unittest
from datetime import datetime

from brain.commands import CommandHandler
from data.memory import Memory
from features import stats as S


def snap(cpu=20.0, ram=50.0, battery=(80, False, 7200)):
    b = S.Battery(*battery) if battery else None
    return S.Snapshot(cpu, ram, 8.0, 16.0, b)


class BatteryWatchTests(unittest.TestCase):
    def test_low_then_critical_then_saved(self):
        w = S.BatteryWatch()
        seq = [w.update(S.Battery(p, False, None)) for p in (50, 25, 19, 18, 15, 9, 8)]
        self.assertEqual(seq, [None, None, "low", None, None, "critical", None])
        self.assertEqual(w.state, "critical")
        self.assertEqual(w.update(S.Battery(8, True, None)), "saved")
        self.assertIsNone(w.state)
        self.assertIsNone(w.update(S.Battery(9, True, None)))

    def test_straight_to_critical(self):
        w = S.BatteryWatch()
        self.assertEqual(w.update(S.Battery(5, False, None)), "critical")

    def test_no_battery(self):
        self.assertIsNone(S.BatteryWatch().update(None))


class CpuWatchTests(unittest.TestCase):
    def test_hot_after_a_minute_then_cool(self):
        w = S.CpuWatch(5)
        events = [w.update(95) for _ in range(12)]
        self.assertEqual(events[-1], "hot")
        self.assertEqual(events.count("hot"), 1)
        self.assertTrue(w.hot)
        events = [w.update(30) for _ in range(6)]
        self.assertEqual(events[-1], "cool")
        self.assertFalse(w.hot)

    def test_short_spike_is_not_hot(self):
        w = S.CpuWatch(5)
        for cpu in [100] * 5 + [20] * 20:
            self.assertIsNone(w.update(cpu))

    def test_time_left(self):
        self.assertEqual(S.time_left(5400), "1 hour 30 min")
        self.assertEqual(S.time_left(60), "1 minute")
        self.assertEqual(S.time_left(None), "")


class Commands(unittest.TestCase):
    def make(self, s):
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(2), lambda: datetime(2026, 12, 14))
        h.system = lambda: s
        return h

    def test_hows_my_pc(self):
        for q in ("how's my pc", "how is my laptop doing?", "system stats", "check my computer", "stats"):
            r = self.make(snap()).handle(q)
            self.assertEqual(r.action, "stats", q)
            self.assertIn("20%", r.text)
            self.assertIn("80%", r.text)

    def test_desktop_has_no_battery_part(self):
        r = self.make(snap(battery=None)).handle("how's my pc")
        self.assertNotIn("Battery", r.text)
        self.assertIn("doesn't seem to have a battery", self.make(snap(battery=None)).handle("battery").text)

    def test_battery_variants(self):
        self.assertIn("2 hours", self.make(snap()).handle("how much battery do i have").text)
        self.assertIn("charging", self.make(snap(battery=(60, True, None))).handle("battery level").text)
        self.assertEqual(self.make(snap(battery=(15, False, 900))).handle("battery").expression, "tired")

    def test_cpu_and_ram(self):
        self.assertIn("95%", self.make(snap(cpu=95)).handle("cpu usage").text)
        r = self.make(snap(ram=92)).handle("how much memory")
        self.assertIn("92%", r.text)
        self.assertIn("8 of 16 GB", r.text)

    def test_not_ready(self):
        self.assertEqual(self.make(None).handle("how's my pc").action, None)

    def test_doesnt_steal_other_commands(self):
        h = self.make(snap())
        self.assertNotEqual(h.handle("what time is it").action, "stats")
        self.assertNotEqual(h.handle("note: buy milk").action, "stats")


class RealReadings(unittest.TestCase):
    def test_sampler_reads_this_pc(self):
        s = S.Sampler().sample()
        self.assertTrue(0 <= s.cpu <= 100)
        self.assertTrue(0 < s.ram <= 100)
        self.assertGreater(s.ram_total_gb, 0)


if __name__ == "__main__":
    unittest.main()
