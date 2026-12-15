"""v2: unplugged mode."""
from __future__ import annotations

import unittest

from features.stats import Battery, PlugWatch


def bat(plugged, pct=80):
    return Battery(pct, plugged, None)


class Plug(unittest.TestCase):
    def test_first_reading_is_quiet(self):
        w = PlugWatch()
        self.assertIsNone(w.update(bat(False)))
        self.assertTrue(w.on_battery)

    def test_unplug_and_plug_back(self):
        w = PlugWatch()
        w.update(bat(True))
        self.assertIsNone(w.update(bat(True)))
        self.assertEqual(w.update(bat(False)), "unplugged")
        self.assertIsNone(w.update(bat(False)))
        self.assertEqual(w.update(bat(True)), "plugged")
        self.assertFalse(w.on_battery)

    def test_desktop_without_battery(self):
        w = PlugWatch()
        self.assertIsNone(w.update(None))
        self.assertFalse(w.on_battery)

    def test_lines(self):
        from brain.lines import pick
        for key in ("unplugged", "plugged_back"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"))
