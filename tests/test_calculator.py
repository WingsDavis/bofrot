"""Tests for features.calculator."""
from __future__ import annotations

import unittest

from features.calculator import CalcError, calculate, evaluate


class Calculator(unittest.TestCase):
    def ans(self, text):
        r = calculate(text)
        return r[1] if r else None

    def test_basic(self):
        self.assertEqual(self.ans("what's 45 * 12"), "540")
        self.assertEqual(self.ans("45 times 12"), "540")
        self.assertEqual(self.ans("3 x 4"), "12")
        self.assertEqual(self.ans("what is 10 / 4"), "2.5")
        self.assertEqual(self.ans("calculate (2+3)*4"), "20")
        self.assertEqual(self.ans("1,000 + 2,500"), "3,500")
        self.assertEqual(self.ans("-5 + 3"), "-2")
        self.assertEqual(self.ans("0.1 + 0.2"), "0.3")

    def test_words_and_functions(self):
        self.assertEqual(self.ans("15% of 200"), "30")
        self.assertEqual(self.ans("20 percent of 50"), "10")
        self.assertEqual(self.ans("50 + 10%"), "55")
        self.assertEqual(self.ans("square root of 81"), "9")
        self.assertEqual(self.ans("5 squared"), "25")
        self.assertEqual(self.ans("2^10"), "1,024")
        self.assertEqual(self.ans("2 to the power of 8"), "256")

    def test_not_maths(self):
        for text in ("what time is it", "I have 3 cats", "what is 7", "roll 2d20", "hello"):
            self.assertIsNone(calculate(text), text)

    def test_errors(self):
        with self.assertRaises(ZeroDivisionError):
            calculate("10/0")
        with self.assertRaises(CalcError):
            calculate("9**9**9")
        with self.assertRaises(CalcError):
            calculate("sqrt -4")

    def test_never_runs_code(self):
        for bad in ("__import__('os').system('echo hi')", "().__class__", "open('x')", "[1,2]", "1 if 1 else 2"):
            with self.assertRaises(CalcError):
                evaluate(bad)


if __name__ == "__main__":
    unittest.main()
