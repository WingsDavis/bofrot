"""v2: weather mood (no network here)."""
from __future__ import annotations

import random
import unittest

from features import weather as W


class Mood(unittest.TestCase):
    def test_feel(self):
        self.assertEqual(W.feel(33), "hot")
        self.assertEqual(W.feel(5), "cold")
        self.assertEqual(W.feel(20), "nice")
        self.assertEqual(W.feel(None), "nice")
        self.assertEqual(W.describe(61), "rainy")

    def test_reacts_on_change_only(self):
        m = W.WeatherMood()
        self.assertEqual(m.update({"temp": 34, "code": 0}), "hot")
        self.assertIsNone(m.update({"temp": 35, "code": 0}))        # still hot: no repeat
        self.assertIsNone(m.update({"temp": 22, "code": 2}))        # nice: no line
        self.assertEqual(m.update({"temp": 3, "code": 71}), "cold")
        self.assertIsNone(m.update(None))                           # a failed fetch changes nothing
        self.assertEqual(m.state, "cold")


class Commands(unittest.TestCase):
    def setUp(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        self.h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        self.h.ai_ready = lambda: True
        self.asked = []
        self.h.locate_city = self.asked.append

    def test_set_city(self):
        r = self.h.handle("my city is Accra")
        self.assertEqual(self.asked, ["Accra"])
        self.assertIn("Accra", r.text)

    def test_ask_weather(self):
        self.assertIn("my city is", self.h.handle("what's the weather like?").text)
        self.h.weather_now = lambda: {"place": "Oslo, Norway", "temp": -4.2, "code": 71, "feel": "cold"}
        r = self.h.handle("how's the weather")
        self.assertIn("-4°C", r.text)
        self.assertEqual(r.expression, "cold")

    def test_lines(self):
        from brain.lines import pick
        for key in ("weather_looking", "weather_city_set", "weather_no_city", "weather_need_city",
                    "weather_unknown", "weather_now_hot", "weather_now_cold", "weather_now_nice",
                    "weather_hot", "weather_cold"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", city="Oslo", temp="5°C", sky="snowy"))


if __name__ == "__main__":
    unittest.main()
