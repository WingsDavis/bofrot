"""Easing curves and timelines for scripted moves (hops, waves, ...).

A Timeline is a list of tracks, each animating one named channel (squash,
lift, arm_l, ...) between two times, plus one-shot events. The Player runs
any number of timelines at once and sums their channel values, so a hop
and a wave can overlap. Timelines should end every channel at 0.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

Ease = Callable[[float], float]


def linear(t: float) -> float:
    return t


def ease_in_quad(t: float) -> float:
    return t * t


def ease_out_quad(t: float) -> float:
    return 1 - (1 - t) * (1 - t)


def ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def ease_in_out_sine(t: float) -> float:
    return -(math.cos(math.pi * t) - 1) / 2


def ease_out_back(t: float, s: float = 1.70158) -> float:
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_elastic(t: float) -> float:
    if t in (0.0, 1.0):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1


@dataclass
class Track:
    channel: str
    start: float
    end: float
    v0: float = 0.0
    v1: float = 0.0
    ease: Ease = ease_in_out_sine
    fn: Callable[[float], float] | None = None  # custom curve over u in 0..1

    def value(self, t: float) -> float:
        span = self.end - self.start
        u = 1.0 if span <= 0 else min(1.0, max(0.0, (t - self.start) / span))
        if self.fn is not None:
            return self.fn(u)
        return self.v0 + (self.v1 - self.v0) * self.ease(u)


@dataclass
class Timeline:
    tracks: list[Track] = field(default_factory=list)
    events: list[tuple[float, Callable[[], None]]] = field(default_factory=list)

    def to(self, channel: str, start: float, end: float, v0: float, v1: float,
           ease: Ease = ease_in_out_sine) -> "Timeline":
        self.tracks.append(Track(channel, start, end, v0, v1, ease))
        return self

    def curve(self, channel: str, start: float, end: float,
              fn: Callable[[float], float]) -> "Timeline":
        self.tracks.append(Track(channel, start, end, fn=fn))
        return self

    def at(self, time: float, fn: Callable[[], None]) -> "Timeline":
        self.events.append((time, fn))
        return self

    @property
    def duration(self) -> float:
        ends = [t.end for t in self.tracks] + [e[0] for e in self.events]
        return max(ends, default=0.0)


class _Playing:
    def __init__(self, tl: Timeline, t0: float) -> None:
        self.tl = tl
        self.t0 = t0
        self.fired: set[int] = set()


class Player:
    def __init__(self) -> None:
        self._playing: list[_Playing] = []

    def play(self, tl: Timeline, now: float) -> None:
        self._playing.append(_Playing(tl, now))

    def stop_all(self) -> None:
        self._playing.clear()

    @property
    def busy(self) -> bool:
        return bool(self._playing)

    def update(self, now: float) -> dict[str, float]:
        out: dict[str, float] = {}
        still: list[_Playing] = []
        for p in self._playing:
            t = now - p.t0
            for i, (when, fn) in enumerate(p.tl.events):
                if i not in p.fired and t >= when:
                    p.fired.add(i)
                    fn()
            # Per channel, the most recently started track wins.
            latest: dict[str, Track] = {}
            for tr in p.tl.tracks:
                if tr.start <= t and (tr.channel not in latest
                                      or tr.start >= latest[tr.channel].start):
                    latest[tr.channel] = tr
            for ch, tr in latest.items():
                out[ch] = out.get(ch, 0.0) + tr.value(t)
            if t <= p.tl.duration:
                still.append(p)
        self._playing = still
        return out
