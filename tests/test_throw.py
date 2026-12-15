"""v2: throwing him."""
from __future__ import annotations

import unittest

from character.throw import Box, Flight


def fly(f: Flight, seconds: float = 20.0):
    hits = []
    t = 0.0
    while not f.done and t < seconds:
        hits += f.step(1 / 60)
        t += 1 / 60
    return hits, t


class Physics(unittest.TestCase):
    BOX = Box(left=100, right=1800, top=300, floor=1000)

    def test_lands_and_stays_inside(self):
        f = Flight(900, 800, 3000, -2500, self.BOX)
        hits, t = fly(f)
        self.assertTrue(f.done, "he settles")
        self.assertLess(t, 20)
        self.assertEqual(f.y, 1000)
        self.assertTrue(100 <= f.x <= 1800)
        self.assertIn("wall", hits)
        self.assertIn("floor", hits)

    def test_ceiling_bounce(self):
        f = Flight(900, 800, 0, -4000, self.BOX)
        hits, _ = fly(f)
        self.assertIn("ceiling", hits)

    def test_speed_is_capped(self):
        f = Flight(900, 800, 99999, 0, self.BOX)
        self.assertLessEqual(abs(f.vx), 4200.1)

    def test_drop_from_height_just_falls(self):
        f = Flight(500, 400, 0, 0, self.BOX)
        hits, _ = fly(f)
        self.assertNotIn("wall", hits)
        self.assertEqual(f.x, 500)


class Lines(unittest.TestCase):
    def test_lines(self):
        from brain.lines import pick
        for key in ("throw_wheee", "throw_land", "throw_dizzy"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam"))


if __name__ == "__main__":
    unittest.main()
