"""Stage 13: walking about."""
from __future__ import annotations

import random
import unittest

from character import walker as W


class Picking(unittest.TestCase):
    def test_every_mood_has_routines_with_plans(self):
        for level, weights in W.WEIGHTS.items():
            self.assertIn(level, W.GAPS)
            for name in weights:
                self.assertTrue(hasattr(W.Walker, f"_plan_{name}"), name)

    def test_grumpy_only_strolls_and_great_gets_zoomies(self):
        rng = random.Random(3)
        self.assertEqual({W.pick("grumpy", rng) for _ in range(30)}, {"stroll"})
        self.assertIn("zoomies", {W.pick("great", rng) for _ in range(200)})


class Commands(unittest.TestCase):
    def action(self, text):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        return h.handle(text).action

    def test_walk_commands(self):
        for said in ("go for a walk", "walk around", "play around", "go explore", "zoomies", "take a walk"):
            self.assertEqual(self.action(said), "walk:go", said)
        for said in ("stay", "stay put", "stop walking", "don't move", "sit still"):
            self.assertEqual(self.action(said), "walk:stay", said)
        for said in ("you can walk around again", "free roam"):
            self.assertEqual(self.action(said), "walk:free", said)
        self.assertEqual(self.action("stop"), "voice:stop")              # not a walk command

    def test_robot_and_convo_reach_the_voice(self):
        self.assertEqual(self.action("robot voice off"), "robot:off")
        self.assertEqual(self.action("keep listening"), "convo:on")


if __name__ == "__main__":
    unittest.main()
