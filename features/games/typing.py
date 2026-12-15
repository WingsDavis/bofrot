"""v2 mini game: a typing race against Bofrot. He types at a speed that adapts to you:
beat him and he gets faster next time, lose and he eases off a little."""
from __future__ import annotations

import random

SENTENCES = (
    "Bofrot the robot loves warm doughnuts and cold batteries.",
    "A tiny robot lives on my desktop and watches me type.",
    "The quick brown fox jumps over the lazy dog.",
    "Never trust a robot who says he is not hungry.",
    "My code works and I have no idea why.",
    "Please do not feed the robot after midnight.",
    "Today I will drink water and close some tabs.",
    "The best way to fix a bug is to take a short walk.",
    "He climbed the screen, slid down and did a little dance.",
    "Five more minutes, said everyone who stayed up all night.",
    "Robots do not sleep, they just dream in binary.",
    "Every keyboard has a secret favourite key.",
    "Save your work early and save it often.",
    "A clean desktop is a sign of a busy recycle bin.",
    "I typed this faster than a robot could ever hope to.",
    "Sometimes the answer is just turning it off and on again.",
    "The little robot hid behind the window and waited.",
    "Snacks are the fuel of every great idea.",
)
START_WPM = 35
MIN_WPM, MAX_WPM = 20, 130


def wpm(chars: int, seconds: float) -> int:
    """Standard words per minute (a word is 5 characters)."""
    if seconds <= 0:
        return 0
    return round(chars / 5 / (seconds / 60))


def correct_prefix(target: str, typed: str) -> int:
    """How many characters of `typed` match the start of `target`."""
    n = 0
    for a, b in zip(target, typed):
        if a != b:
            break
        n += 1
    return n


def next_speed(his_wpm: int, you_won: bool) -> int:
    return max(MIN_WPM, min(MAX_WPM, his_wpm + (5 if you_won else -3)))


def pick_sentence(rng: random.Random, last: str | None = None) -> str:
    options = [s for s in SENTENCES if s != last]
    return rng.choice(options)
