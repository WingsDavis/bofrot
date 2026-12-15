"""The cute robot voice filter."""
from __future__ import annotations

import unittest

import numpy as np

from voice.robot import cute, speedup


class Cute(unittest.TestCase):
    def test_speeds_back_up(self):
        x = (np.sin(np.arange(22050 * 2) / 10) * 8000).astype(np.int16)
        y = cute(x, 22050, drop=3)
        self.assertEqual(y.dtype, np.int16)
        self.assertAlmostEqual(len(y), len(x) / speedup(3), delta=2)
        self.assertLess(int(np.abs(y.astype(np.int32)).max()), 32767)

    def test_no_drop_keeps_length(self):
        x = (np.sin(np.arange(4000) / 7) * 5000).astype(np.int16)
        self.assertEqual(len(cute(x, 22050, drop=0)), len(x))

    def test_silence_and_empty(self):
        self.assertEqual(cute(np.zeros(0, np.int16), 22050).size, 0)
        self.assertFalse(cute(np.zeros(1000, np.int16), 22050).any())


if __name__ == "__main__":
    unittest.main()
