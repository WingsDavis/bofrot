"""Idle antics: little things Bofrot does when nothing is happening.

Each antic plays timelines and effects on the Animator and returns how long
it takes. Eye movement uses the timeline's look_x/look_y channels (head
space), so the eyes are scripted while an antic runs, then go back to
following the cursor.
"""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Callable

from PySide6.QtCore import QTimer

from character import rig as R
from character.effects import fly_point
from character.tween import Timeline, ease_in_out_sine, ease_out_back, ease_out_quad

if TYPE_CHECKING:
    from character.animator import Animator


def _bump(tl: Timeline, channel: str, start: float, peak: float, hold: float, end: float,
          value: float) -> None:
    """Ease a channel to `value`, hold it, ease back to 0."""
    tl.to(channel, start, peak, 0, value, ease_in_out_sine)
    if hold > peak:
        tl.to(channel, peak, hold, value, value)
    tl.to(channel, hold, end, value, 0, ease_in_out_sine)


def _later(a: "Animator", ms: int, name: str, hold: float) -> None:
    """A later step of an antic, skipped if something else has taken over since."""
    serial = a.antic_serial
    QTimer.singleShot(int(ms), lambda: a.antic_serial == serial and a.express(name, hold=hold))


def look_around(a: "Animator") -> float:
    tl = Timeline()
    spots = [(-0.9, 0.0, -5), (0.9, -0.1, 5), (0.1, -0.85, -3)]
    random.shuffle(spots)
    t, x0, y0, tilt0 = 0.0, 0.0, 0.0, 0.0
    for x, y, tilt in spots + [(0.0, 0.0, 0)]:
        tl.to("look_x", t, t + 0.25, x0, x, ease_out_quad)
        tl.to("look_y", t, t + 0.25, y0, y, ease_out_quad)
        tl.to("head_tilt", t, t + 0.45, tilt0, tilt)
        tl.to("look_x", t + 0.25, t + 1.0, x, x)
        tl.to("look_y", t + 0.25, t + 1.0, y, y)
        x0, y0, tilt0 = x, y, tilt
        t += 1.0
    a.play(tl)
    return t


def stretch(a: "Animator") -> float:
    """A big stretch up on his toes, a wiggle, then a satisfied sigh."""
    tl = Timeline()
    tl.to("squash", 0.0, 0.25, 0, -0.06, ease_out_quad)                # crouch
    tl.to("squash", 0.25, 0.9, -0.06, 0.13, ease_out_back)             # reach up
    tl.to("squash", 0.9, 1.9, 0.13, 0.13)
    tl.to("squash", 1.9, 2.4, 0.13, -0.05, ease_in_out_sine)           # flop
    tl.to("squash", 2.4, 2.9, -0.05, 0, ease_in_out_sine)
    tl.curve("lean", 0.9, 1.9, lambda u: 6 * math.sin(u * 2 * math.pi))
    tl.to("look_y", 0.2, 0.6, 0, -0.8)
    tl.to("look_y", 0.6, 1.9, -0.8, -0.8)
    tl.to("look_y", 1.9, 2.3, -0.8, 0)
    a.play(tl)
    _later(a, 1900, "content", 1.6)
    return 3.4


# ----- veteran habits (v2: after 30 days together) -------------------------------------------
def back_crack(a: "Animator") -> float:
    """An old-timer's stretch: up... *crack!*... ooh... ahh, that's better."""
    tl = Timeline()
    tl.to("squash", 0.0, 0.3, 0, -0.05, ease_out_quad)
    tl.to("squash", 0.3, 1.0, -0.05, 0.1, ease_out_back)
    tl.curve("lean", 1.0, 1.3, lambda u: -7 * math.sin(u * math.pi))
    tl.to("squash", 1.0, 1.4, 0.1, 0.1)
    tl.to("squash", 1.4, 2.0, 0.1, 0, ease_in_out_sine)
    a.play(tl)
    QTimer.singleShot(1000, lambda: (a.effects.add("crack", a.now()), a.squish(0.7)))
    a.express("surprised", hold=0.9)
    _later(a, 1100, "too_loud", 0.8)                                   # a wince
    _later(a, 2000, "content", 1.6)
    return 3.6


def salute(a: "Animator") -> float:
    a.express("smug", hold=2.0)
    a.effects.add("salute", a.now())
    return 2.4


def wave(a: "Animator") -> float:
    a.express("happy", hold=2.0)
    return 2.2


def juggle(a: "Animator") -> float:
    tl = Timeline()
    tl.to("look_y", 0.0, 0.3, 0, -0.75)
    tl.curve("look_x", 0.3, 3.4, lambda u: 0.45 * math.sin(u * 3.25 / 0.95 * math.pi))
    tl.to("look_y", 0.3, 3.4, -0.75, -0.75)
    tl.to("look_y", 3.4, 3.7, -0.75, 0)
    tl.curve("head_dy", 0.0, 3.6, lambda u: -2.5 * abs(math.sin(u * 3.6 / 0.475 * math.pi)))
    a.play(tl)
    a.effects.add("juggle", a.now())
    a.express("content", hold=3.8)
    return 3.9


def sneeze(a: "Animator", achoo: Callable[[], None] | None = None) -> float:
    """Head tips back... back... ACHOO! (a jolt forward), then a little shake."""
    tl = Timeline()
    tl.to("head_tilt", 0.0, 1.1, 0, -9, ease_in_out_sine)
    tl.to("head_dy", 0.0, 1.1, 0, -4, ease_in_out_sine)
    tl.to("squash", 0.0, 1.1, 0, 0.07, ease_in_out_sine)
    tl.to("look_y", 0.0, 1.1, 0, -0.6)
    tl.to("head_tilt", 1.1, 1.22, -9, 12, ease_out_quad)                # ACHOO
    tl.to("head_dy", 1.1, 1.22, -4, 5, ease_out_quad)
    tl.to("squash", 1.1, 1.22, 0.07, -0.12, ease_out_quad)
    tl.to("look_y", 1.1, 1.22, -0.6, 0.3)
    tl.to("head_tilt", 1.22, 2.0, 12, 0, ease_out_back)
    tl.to("head_dy", 1.22, 2.0, 5, 0, ease_out_back)
    tl.to("squash", 1.22, 2.0, -0.12, 0, ease_out_back)
    tl.to("look_y", 1.22, 2.0, 0.3, 0)
    tl.curve("lean", 2.0, 2.6, lambda u: 4 * math.sin(u * 6 * math.pi) * (1 - u))
    tl.at(1.1, lambda: (a.effects.add("sneeze", a.now()), a.squish(0.8), achoo and achoo()))
    a.play(tl)
    a.express("tired", hold=1.3)
    _later(a, 1300, "surprised", 0.9)
    return 2.8


def chase_fly(a: "Animator") -> float:
    """A fly buzzes about; his eyes chase it, then he snaps at it. Got it!"""
    dur = 4.6
    ex, ey = R.FACE_X, R.EYE_POS[1][1]

    def look(axis: int) -> Callable[[float], float]:
        def f(u: float) -> float:
            fx, fy = fly_point(u * dur)
            dx, dy = fx - ex, fy - ey
            d = math.hypot(dx, dy) or 1.0
            reach = min(1.0, d / 70)
            return (dx if axis == 0 else dy) / d * reach
        return f

    tl = Timeline()
    tl.curve("look_x", 0.0, dur, look(0))
    tl.curve("look_y", 0.0, dur, look(1))
    tl.curve("head_tilt", 0.0, dur, lambda u: 6 * math.sin(1.35 * u * dur))
    tl.to("squash", dur - 0.35, dur - 0.15, 0, -0.1, ease_out_quad)     # snap!
    tl.to("squash", dur - 0.15, dur + 0.4, -0.1, 0, ease_out_back)
    tl.at(dur - 0.2, lambda: a.squish(0.9))
    a.play(tl)
    a.effects.add("fly", a.now())
    _later(a, int((dur - 0.1) * 1000), "smug", 1.8)
    return dur + 2.0


def tap_visor(a: "Animator") -> float:
    """Tap, tap, tap on his own visor... it glitches, reboots (loading dots), all good."""
    tl = Timeline()
    for i, when in enumerate((0.0, 0.38, 0.76)):
        tl.to("head_tilt", when, when + 0.08, 0, -5, ease_out_quad)
        tl.to("head_tilt", when + 0.08, when + 0.3, -5, 0, ease_out_back)
        tl.at(when, lambda: a.head.kick(25))
    tl.to("look_x", 0.0, 0.2, 0, 0.8)
    tl.to("look_x", 0.2, 1.1, 0.8, 0.8)
    tl.to("look_x", 1.1, 1.3, 0.8, 0)
    a.play(tl)
    a.effects.add("tap", a.now())
    _later(a, 1150, "loading", 1.3)
    _later(a, 2450, "surprised", 0.5)
    return 3.2


ANTICS: dict[str, Callable[["Animator"], float]] = {
    "look_around": look_around,
    "stretch": stretch,
    "wave": wave,
    "juggle": juggle,
    "sneeze": sneeze,
    "chase_fly": chase_fly,
    "tap_visor": tap_visor,
    "back_crack": back_crack,
    "salute": salute,
}

# How likely each antic is for each mood level.
WEIGHTS = {
    "great":  {"look_around": 2, "stretch": 1, "wave": 3, "juggle": 4, "sneeze": 1, "chase_fly": 3, "tap_visor": 1},
    "good":   {"look_around": 3, "stretch": 2, "wave": 2, "juggle": 3, "sneeze": 1, "chase_fly": 2, "tap_visor": 2},
    "okay":   {"look_around": 4, "stretch": 3, "wave": 1, "juggle": 1, "sneeze": 1, "chase_fly": 2, "tap_visor": 2},
    "low":    {"look_around": 4, "stretch": 3, "wave": 0, "juggle": 0, "sneeze": 1, "chase_fly": 1, "tap_visor": 2},
    "grumpy": {"look_around": 3, "stretch": 2, "wave": 0, "juggle": 0, "sneeze": 1, "chase_fly": 0, "tap_visor": 3},
}


VETERAN = ("back_crack", "salute")          # v2: habits he picks up after 30 days


def pick(level: str, rng: random.Random, last: str | None = None, veteran: bool = False) -> str:
    if veteran and level not in ("low", "grumpy") and rng.random() < 0.3:
        options = [n for n in VETERAN if n != last] or list(VETERAN)
        return rng.choice(options)
    weights = dict(WEIGHTS.get(level, WEIGHTS["okay"]))
    if last in weights and sum(weights.values()) > weights[last]:
        weights[last] = 0                                   # never the same one twice in a row
    names = [n for n, w in weights.items() if w > 0]
    return rng.choices(names, [weights[n] for n in names])[0]
