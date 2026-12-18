"""The parts of the Mac version that are plain logic. (packaging/mac_live.py tries the rest, on a real Mac.)"""
from __future__ import annotations

import re
import sys
import unittest

from brain.lines import LINES
from data import computer


class Words(unittest.TestCase):
    def test_lines_say_mac_things_on_a_mac(self):
        was, computer.MAC = computer.MAC, True
        try:
            lines = [computer.words(v) for modes in LINES.values() for vs in modes.values() for v in vs]
        finally:
            computer.MAC = was
        left = [v for v in lines if re.search(r"Ctrl\+Space|Recycle Bin|Windows (?:settings|privacy|said)|your PC", v)]
        self.assertEqual(left, [])


@unittest.skipUnless(sys.platform == "darwin", "needs a Mac")
class Reading(unittest.TestCase):
    def test_battery(self):
        from mac.system import parse_battery
        b = parse_battery("Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t82%; discharging; 4:30 remaining present: true")
        self.assertEqual((b.percent, b.plugged, b.seconds_left), (82, False, 16200))
        self.assertTrue(parse_battery("Now drawing from 'AC Power'\n -InternalBattery-0\t100%; charged; 0:00 remaining").plugged)
        self.assertIsNone(parse_battery("Now drawing from 'AC Power'"))

    def test_icons(self):
        from mac.icons import parse
        self.assertEqual(parse("100,20,My, odd: name.txt\n-3,44,B\n\n"), [("My, odd: name.txt", 100, 20), ("B", -3, 44)])

    def test_names_cannot_escape_the_script(self):
        from mac.system import quoted, script
        for name in ('a" & (do shell script "x") & "', "back\\slash", "new\nline"):
            self.assertEqual(script(f"return {quoted(name)}"), name.replace("\n", " "))

    def test_voices(self):
        from mac.voice import parse_voices
        text = "Daniel              en_GB    # Hello!\nBad News            en_US    # Hi\nThomas              fr_FR    # Bonjour\n"
        self.assertEqual(parse_voices(text), [("Daniel", "en_GB")])


if __name__ == "__main__":
    unittest.main()
