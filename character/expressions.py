"""Bofrot's expressions: face, mouth, body pose and effects for each mood.

`body` values are offsets the Animator springs toward (so every change
overshoots a little and settles). Arms: positive raises the hand outward;
around 120 brings the hands up beside the face, 150 is straight up.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Expression:
    name: str
    face: str = "oval"
    mouth: str = ""
    body: dict[str, float] = field(default_factory=dict)
    effects: tuple[str, ...] = ()
    arms_front: tuple[bool, bool] = (False, False)
    look: tuple[float, float] | None = None   # lock the eyes here instead of tracking
    glow: bool = False                         # antenna tip glows
    breath: float = 1.0                        # breathing period multiplier
    talk: bool = False                         # animate the mouth
    wobble: bool = False                       # head keeps swaying (not cacheable)


_LIST = [
    Expression("neutral"),
    Expression("happy", mouth="open",
               body={"arm_l": 12, "arm_r": 12, "squash": 0.02}, effects=("sparks",)),
    Expression("excited", face="squint", mouth="open",
               body={"arm_l": 48, "arm_r": 48, "squash": 0.04}, effects=("sparks_loop",)),
    Expression("smug", face="half", mouth="smirk",
               body={"head_tilt": -7, "lean": -3, "arm_l": 6, "arm_r": 6}, effects=("sparkle",)),
    Expression("chill", face="closed", mouth="smile",
               body={"head_tilt": 5, "squash": -0.02, "arm_l": -3, "arm_r": -3}, breath=1.35),
    Expression("talking", mouth="talk", talk=True),
    Expression("listening", face="wide",
               body={"head_dy": 5, "squash": -0.03, "head_tilt": -5, "arm_l": 8, "arm_r": 8},
               effects=("soundwave",), glow=True),
    Expression("sleeping", face="closed", body={"lie": 1.0, "head_tilt": 70, "arm_l": -6, "arm_r": -6},
               effects=("zzz",), look=(0.0, 0.0), breath=1.8),
    Expression("angry", face="angry", mouth="frown",
               body={"arm_l": -9, "arm_r": -9, "squash": -0.03}, effects=("anger", "steam")),
    Expression("surprised", face="wide", mouth="o",
               body={"arm_l": 122, "arm_r": 122, "squash": 0.05},
               arms_front=(True, True), effects=("exclaim",)),
    Expression("confused", body={"head_tilt": -11, "arm_l": 118},
               arms_front=(True, False), effects=("question",)),
    Expression("love", face="happy", mouth="smile",
               body={"head_tilt": 6, "squash": 0.02}, effects=("hearts",)),
    Expression("celebrating", face="squint", mouth="open",
               body={"arm_l": 100, "arm_r": 100, "squash": 0.05},
               arms_front=(True, True), effects=("stars",)),
    Expression("dizzy", face="spiral", effects=("orbit_stars",), wobble=True, look=(0.0, 0.0)),
    Expression("thinking", face="dots", body={"head_tilt": 5}, look=(0.0, 0.0)),
    Expression("sad", face="sad", mouth="frown",
               body={"head_dy": 4, "squash": -0.04, "arm_l": -5, "arm_r": -5, "head_tilt": 4}),
    Expression("tired", face="tired",
               body={"head_dy": 5, "squash": -0.05, "head_tilt": 6, "arm_l": -4, "arm_r": -4},
               effects=("sweat",), breath=1.5),
]

EXPRESSIONS: dict[str, Expression] = {e.name: e for e in _LIST}
NAMES = [e.name for e in _LIST]
