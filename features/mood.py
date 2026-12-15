"""Bofrot's mood: one number from -100 (grumpy) to 100 (over the moon).

Pure logic (no Qt), driven by the app:
  - attention lifts it: pats (clicks), chatting, compliments
  - getting things done lifts it a lot: tasks ticked off, Pomodoros finished
  - poking him over and over sours it (annoyed, then angry)
  - being ignored while you're at the PC slowly sinks it, and he sulks
  - otherwise it drifts gently back toward a content resting point

The level picks his resting face, his random lines and how bouncy he is.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Callable

REST = 15.0                  # where it drifts back to
DRIFT_PER_MIN = 0.04         # fraction of the gap closed per minute
IGNORED_AFTER = 20 * 60      # s without attention (while you're at the PC) before it sinks
SINK_PER_MIN = 0.6
SULK_AFTER = 45 * 60         # s ignored before he sulks (sooner when already low)
CLICK_WINDOW = 12.0          # s: clicks inside this count as "a lot"
ANNOYED_CLICKS = 4
ANGRY_CLICKS = 7

LEVELS = ((55, "great"), (20, "good"), (-15, "okay"), (-50, "low"))   # else "grumpy"

EVENTS = {                   # mood change for each kind of event
    "pat": 2.5, "chat": 2.0, "compliment": 8.0, "thanks": 5.0, "sorry": 6.0, "insult": -12.0,
    "task": 8.0, "all_tasks": 14.0, "pomodoro": 10.0, "pomodoro_cycle": 18.0,
    "reminder": 2.0, "annoyed": -3.0, "angry": -8.0, "dizzy": -4.0,
    "unsulk": 12.0, "woken": -2.0,
    "fed": 10.0, "fed_starving": 16.0, "hungry": -5.0,           # v2: feed him a bofrot
}


def _clamp(v: float) -> float:
    return max(-100.0, min(100.0, v))


class Mood:
    def __init__(self, value: float = REST, clock: Callable[[], float] = time.monotonic) -> None:
        self.value = _clamp(float(value))
        self._clock = clock
        self._last_attention = clock()
        self._last_tick = clock()
        self._clicks: deque[float] = deque()

    # ----- reading ---------------------------------------------------------------
    @property
    def level(self) -> str:
        for floor, name in LEVELS:
            if self.value >= floor:
                return name
        return "grumpy"

    @property
    def bounce(self) -> float:
        """Hop height and squish multiplier: 0.75 (grumpy) .. 1.3 (great)."""
        return 0.75 + 0.55 * (self.value + 100) / 200

    @property
    def antic_gap(self) -> tuple[float, float]:
        """Seconds between idle antics (spec: 2-5 min; a happy Bofrot fidgets more)."""
        if self.value >= 55:
            return 120.0, 220.0
        if self.value < -15:
            return 200.0, 300.0
        return 150.0, 280.0

    def ignored_for(self) -> float:
        return self._clock() - self._last_attention

    def should_sulk(self) -> bool:
        limit = SULK_AFTER if self.value > -15 else SULK_AFTER * 0.6
        return self.ignored_for() >= limit

    # ----- events ---------------------------------------------------------------------
    def attention(self) -> None:
        """You did something with him (any interaction)."""
        self._last_attention = self._clock()

    def event(self, kind: str) -> None:
        self.value = _clamp(self.value + EVENTS.get(kind, 0.0))
        if kind not in ("dizzy",):
            self.attention()

    def click(self) -> str:
        """A poke. Returns "pat", "annoyed" or "angry" depending on how many came just now."""
        now = self._clock()
        self._clicks.append(now)
        while self._clicks and now - self._clicks[0] > CLICK_WINDOW:
            self._clicks.popleft()
        n = len(self._clicks)
        kind = "angry" if n >= ANGRY_CLICKS else "annoyed" if n >= ANNOYED_CLICKS else "pat"
        self.event(kind)
        return kind

    def tick(self, user_active: bool) -> None:
        """Call now and then. Being ignored only counts while you're actually at the PC."""
        now = self._clock()
        minutes = max(0.0, now - self._last_tick) / 60
        self._last_tick = now
        if user_active and self.ignored_for() > IGNORED_AFTER:
            self.value = _clamp(self.value - SINK_PER_MIN * minutes)
        else:
            self.value += (REST - self.value) * min(1.0, DRIFT_PER_MIN * minutes)
        if not user_active:
            # Time away from the PC isn't ignoring him: don't let it count.
            self._last_attention += max(0.0, minutes * 60)
