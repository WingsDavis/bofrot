"""Improvised movement: he makes it up as he goes.

There is no list of finished animations here. There are small moves (lean, nod,
crouch, jump, glance...), each with its own size, speed and side, and they are
strung together on the spot into a Timeline:

  improvise()  invents a phrase to suit his temperament and mood
  parse()      reads a phrase the AI wrote ("crouch, look left, jump big, smug")
  perform()    plays either one on the Animator

With random sizes, speeds, pauses and order, he practically never does the same
thing twice.
"""
from __future__ import annotations

import math
import random
import re
from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from character.tween import Timeline, ease_in_out_sine, ease_out_back, ease_out_quad

if TYPE_CHECKING:
    from character.animator import Animator

MAX_STEPS = 10
MAX_SECONDS = 10.0


@dataclass
class Step:
    move: str                  # a key of MOVES, or "face"
    size: float = 1.0
    speed: float = 1.0
    side: int = 1              # -1 left, 1 right (as you see it)
    face: str = ""             # for "face": which expression

    def label(self) -> str:
        return self.face if self.move == "face" else f"{self.move}{'<' if self.side < 0 else '>'}"


def _bump(tl: Timeline, ch: str, t: float, up: float, hold: float, down: float, value: float) -> None:
    """Out to `value`, stay a moment, and back to 0."""
    tl.to(ch, t, t + up, 0, value, ease_out_quad)
    tl.to(ch, t + up, t + up + hold, value, value)
    tl.to(ch, t + up + hold, t + up + hold + down, value, 0, ease_in_out_sine)


def _shake(tl: Timeline, ch: str, t: float, dur: float, value: float, beats: float) -> None:
    tl.curve(ch, t, t + dur, lambda u: value * math.sin(u * beats * 2 * math.pi) * math.sin(math.pi * min(1, u)) ** .5)


# Each move adds itself to the timeline at `t` and returns how long it takes.
def _lean(tl, a, t, s) -> float:
    d = .9 / s.speed
    _bump(tl, "lean", t, d * .35, d * .25, d * .4, 11 * s.size * s.side)
    _bump(tl, "look_x", t, d * .25, d * .4, d * .35, .7 * s.side)
    return d


def _tilt(tl, a, t, s) -> float:
    d = 1.0 / s.speed
    _bump(tl, "head_tilt", t, d * .25, d * .45, d * .3, 11 * s.size * s.side)
    return d


def _nod(tl, a, t, s) -> float:
    d = .75 / s.speed
    _shake(tl, "head_dy", t, d, 5 * s.size, 2)
    _shake(tl, "look_y", t, d, .5, 2)
    return d


def _shake_head(tl, a, t, s) -> float:
    d = .8 / s.speed
    _shake(tl, "head_tilt", t, d, 8 * s.size * s.side, 2)
    _shake(tl, "look_x", t, d, .9 * s.side, 2)
    return d


def _look(x: float, y: float) -> Callable:
    def move(tl, a, t, s) -> float:
        d = 1.0 / s.speed
        if x:
            _bump(tl, "look_x", t, d * .2, d * .55, d * .25, s.side * x)
            _bump(tl, "head_tilt", t, d * .35, d * .35, d * .3, 4 * s.size * s.side)
        if y:
            _bump(tl, "look_y", t, d * .2, d * .55, d * .25, y)
            _bump(tl, "head_dy", t, d * .3, d * .4, d * .3, 4 * s.size * y)
        return d
    return move


def _double_take(tl, a, t, s) -> float:
    _bump(tl, "look_x", t, .15, .25, .12, .6 * s.side)                   # a glance... wait, what?
    _bump(tl, "look_x", t + .75, .06, .5, .25, 1.0 * s.side)
    _bump(tl, "head_tilt", t + .75, .07, .45, .3, 9 * s.size * s.side)
    tl.at(t + .78, lambda: a.squish(.6 * s.size))
    return 1.65


def _crouch(tl, a, t, s) -> float:
    d = .95 / s.speed
    _bump(tl, "squash", t, d * .3, d * .4, d * .3, -.12 * s.size)
    _bump(tl, "head_dy", t, d * .3, d * .4, d * .3, 5 * s.size)
    return d


def _stretch(tl, a, t, s) -> float:
    d = 1.3 / s.speed
    tl.to("squash", t, t + d * .2, 0, -.05, ease_out_quad)
    tl.to("squash", t + d * .2, t + d * .5, -.05, .1 * s.size, ease_out_back)
    tl.to("squash", t + d * .5, t + d * .75, .1 * s.size, .1 * s.size)
    tl.to("squash", t + d * .75, t + d, .1 * s.size, 0, ease_in_out_sine)
    _bump(tl, "look_y", t, d * .3, d * .4, d * .3, -.7)
    return d


def _jump(tl, a, t, s) -> float:
    prep, air = .16 / s.speed, .42 * max(.75, s.size ** .5)
    height = 36 * s.size
    tl.to("squash", t, t + prep, 0, -.15, ease_out_quad)
    tl.to("squash", t + prep, t + prep + .07, -.15, .12, ease_out_quad)
    tl.to("squash", t + prep + .07, t + prep + air, .12, 0, ease_in_out_sine)
    tl.curve("lift", t + prep, t + prep + air, lambda u: height * 4 * u * (1 - u))
    _bump(tl, "lean", t + prep, air * .4, air * .1, air * .5, 4 * s.side * s.size)
    tl.at(t + prep + air, lambda: a.squish(1.1 * s.size))
    return prep + air + .2


def _bounce(tl, a, t, s) -> float:
    d = 1.1 / s.speed
    tl.curve("lift", t, t + d, lambda u: 9 * s.size * abs(math.sin(u * 3 * math.pi)) * (1 - u * .4))
    tl.curve("squash", t, t + d, lambda u: -.05 * s.size * abs(math.cos(u * 3 * math.pi)) * math.sin(math.pi * u))
    return d


def _wiggle(tl, a, t, s) -> float:
    d = .9 / s.speed
    _shake(tl, "lean", t, d, 7 * s.size * s.side, 3)
    _shake(tl, "head_tilt", t, d, -5 * s.size * s.side, 3)
    return d


def _sway(tl, a, t, s) -> float:
    d = 2.0 / s.speed
    _shake(tl, "lean", t, d, 8 * s.size * s.side, 1.5)
    _shake(tl, "head_tilt", t, d, 6 * s.size * s.side, 1.5)
    return d


def _shiver(tl, a, t, s) -> float:
    d = .7 / s.speed
    _shake(tl, "lean", t, d, 2.2 * s.size, 8)
    _bump(tl, "squash", t, d * .2, d * .5, d * .3, -.04 * s.size)
    return d


def _spin(tl, a, t, s) -> float:
    beat = .17 / s.speed
    turns = 4 if s.size > 1.1 else 2
    for i in range(turns):
        tl.at(t + i * beat, lambda f=(-1 if i % 2 == 0 else 1): a.set_facing(f))
    _bump(tl, "lift", t, turns * beat * .4, 0.01, turns * beat * .6, 7 * s.size)
    tl.at(t + turns * beat, lambda: (a.set_facing(1), a.squish(.7)))
    return turns * beat + .2


def _stomp(tl, a, t, s) -> float:
    gap = .3 / s.speed
    for i in range(3):
        when, side = t + i * gap, s.side if i % 2 == 0 else -s.side
        _bump(tl, "lean", when, gap * .3, gap * .1, gap * .6, 5 * s.size * side)
        tl.at(when + gap * .4, lambda: a.squish(.55 * s.size))
    return 3 * gap + .15


def _sneak(tl, a, t, s) -> float:
    """Low and slow, eyes to the side: up to something."""
    d = 1.6 / s.speed
    _bump(tl, "squash", t, d * .25, d * .5, d * .25, -.1 * s.size)
    tl.curve("look_x", t, t + d, lambda u: s.side * math.sin(u * 3 * math.pi) * min(1, 5 * u, 5 * (1 - u)))
    _shake(tl, "lean", t, d, 4 * s.size * s.side, 1.5)
    return d


def _droop(tl, a, t, s) -> float:
    d = 1.5 / s.speed
    _bump(tl, "head_dy", t, d * .35, d * .35, d * .3, 7 * s.size)
    _bump(tl, "squash", t, d * .35, d * .35, d * .3, -.06 * s.size)
    _bump(tl, "look_y", t, d * .35, d * .35, d * .3, .7)
    return d


def _flinch(tl, a, t, s) -> float:
    _bump(tl, "lean", t, .07, .3, .35, -12 * s.size * s.side)
    _bump(tl, "look_x", t, .05, .35, .3, s.side)
    tl.at(t, lambda: a.squish(.9 * s.size))
    return .75


def _wait(tl, a, t, s) -> float:
    d = .5 * s.size / s.speed
    tl.to("look_x", t, t + d, 0, 0)
    return d


MOVES: dict[str, Callable] = {
    "lean": _lean, "tilt": _tilt, "nod": _nod, "shake": _shake_head, "look": _look(.95, 0),
    "look up": _look(0, -.85), "look down": _look(0, .8), "double take": _double_take, "crouch": _crouch,
    "stretch": _stretch, "jump": _jump, "bounce": _bounce, "wiggle": _wiggle, "sway": _sway,
    "shiver": _shiver, "spin": _spin, "stomp": _stomp, "sneak": _sneak, "droop": _droop,
    "flinch": _flinch, "wait": _wait,
}
# Faces that can be part of a phrase.
FACES = ("happy", "excited", "smug", "surprised", "confused", "love", "dizzy", "sad", "angry", "content",
         "grumpy", "tired", "thinking", "celebrating", "panic", "shh")
MOVE_NAMES = ", ".join(MOVES) + "; and faces: " + ", ".join(FACES)

ALIASES = {
    "hop": "jump", "leap": "jump", "twirl": "spin", "turn": "spin", "turn around": "spin", "glance": "look",
    "peek": "look", "dance": "sway", "duck": "crouch", "squat": "crouch", "tremble": "shiver", "shudder": "shiver",
    "shake head": "shake", "tiptoe": "sneak", "creep": "sneak", "pause": "wait", "freeze": "wait", "slump": "droop",
    "sigh": "droop", "recoil": "flinch", "jump back": "flinch", "wobble": "wiggle", "shimmy": "wiggle",
    "head tilt": "tilt", "tilt head": "tilt", "look left": "look", "look right": "look",
}
_BIG = re.compile(r"\b(?:big|high|huge|hard|deep|wide|very|large)\b")
_SMALL = re.compile(r"\b(?:small|little|tiny|soft|softly|slight|slightly|gentle|gently)\b")
_FAST = re.compile(r"\b(?:fast|quick|quickly|sudden|suddenly|sharp)\b")
_SLOW = re.compile(r"\b(?:slow|slowly|long|lazy|lazily)\b")


def parse(text: str) -> list[Step]:
    """Read a phrase like "crouch, look left, jump big, smug". Unknown words are skipped."""
    steps: list[Step] = []
    for part in re.split(r"[,;.>|]+|\bthen\b|\band\b", text.lower()):
        part = part.strip()
        if not part or len(steps) >= MAX_STEPS:
            continue
        names = sorted([*MOVES, *ALIASES], key=len, reverse=True)
        found = next((n for n in names if re.search(rf"\b{n}(?:s|ing)?\b", part)), None)
        if found is None:
            face = next((f for f in FACES if re.search(rf"\b{f}\b", part)), None)
            if face:
                steps.append(Step("face", face=face))
            continue
        size = 1.45 if _BIG.search(part) else .6 if _SMALL.search(part) else 1.0
        speed = 1.6 if _FAST.search(part) else .6 if _SLOW.search(part) else 1.0
        side = -1 if "left" in part else 1 if "right" in part else random.choice((-1, 1))
        steps.append(Step(ALIASES.get(found, found), size, speed, side))
    return steps


# ----- making it up ----------------------------------------------------------------------------
# What sort of thing he's in the mood for: which moves and faces it draws on.
STYLES: dict[str, tuple[dict[str, float], tuple[str, ...]]] = {
    "curious": ({"look": 5, "look up": 3, "look down": 2, "lean": 3, "tilt": 4, "double take": 2, "wait": 2,
                 "crouch": 1, "jump": .5}, ("confused", "surprised", "content")),
    "playful": ({"jump": 4, "bounce": 4, "wiggle": 4, "spin": 3, "sway": 2, "crouch": 2, "look": 1, "nod": 1},
                ("happy", "excited", "content")),
    "sly": ({"sneak": 5, "look": 4, "crouch": 3, "wait": 3, "lean": 2, "double take": 1, "wiggle": 1},
            ("smug", "shh", "smug")),
    "restless": ({"stomp": 4, "look": 3, "sway": 2, "bounce": 2, "stretch": 2, "lean": 2, "shake": 1},
                 ("grumpy", "tired", "content")),
    "lazy": ({"stretch": 4, "droop": 4, "sway": 2, "look up": 2, "wait": 3, "tilt": 2}, ("tired", "content")),
    "jumpy": ({"flinch": 4, "double take": 4, "look": 3, "shiver": 3, "crouch": 2, "wait": 1},
              ("surprised", "content")),
    "proud": ({"stretch": 3, "nod": 3, "jump": 2, "spin": 2, "sway": 1, "tilt": 1}, ("smug", "happy")),
}


def style_weights(traits: dict[str, float], level: str) -> dict[str, float]:
    t = lambda k: traits.get(k, .5)
    w = {
        "curious": .4 + 2 * t("curiosity"),
        "playful": .2 + 2 * t("energy"),
        "sly": .1 + 2 * t("mischief"),
        "restless": .3 + .8 * t("energy"),
        "lazy": .2 + 1.6 * (1 - t("energy")),
        "jumpy": .1 + 1.2 * (1 - t("courage")),
        "proud": .2 + .9 * t("courage"),
    }
    if level == "great":
        w["playful"] *= 2
        w["lazy"] *= .4
    elif level in ("low", "grumpy"):
        w["playful"] *= .1
        w["proud"] *= .2
        w["lazy" if level == "low" else "restless"] *= 2.5
    return w


_recent: deque[str] = deque(maxlen=40)


def improvise(traits: dict[str, float], level: str = "good", rng: random.Random | None = None,
              style: str | None = None) -> list[Step]:
    """Invent a phrase he hasn't done lately."""
    rng = rng or random.Random()
    weights = style_weights(traits, level)
    steps: list[Step] = []
    for _try in range(8):
        name = style or rng.choices(list(weights), list(weights.values()))[0]
        moves, faces = STYLES[name]
        energy = traits.get("energy", .5)
        steps, last = [], ""
        side = rng.choice((-1, 1))
        for _ in range(rng.randint(2, 5)):
            pool = {m: w for m, w in moves.items() if m != last}
            last = rng.choices(list(pool), list(pool.values()))[0]
            if rng.random() < .6:
                side = -side                                # things happen on both sides
            size = min(1.6, max(.45, rng.gauss(.75 + .5 * energy, .25)))
            speed = min(1.8, max(.5, rng.gauss(.75 + .5 * energy, .2)))
            steps.append(Step(last, size, speed, side))
            if rng.random() < .15 and last not in ("wait", "stretch", "droop"):
                steps.append(Step(last, size * .6, speed * 1.15, -side))        # an echo of it
        if rng.random() < .65:
            steps.insert(rng.randint(len(steps) // 2, len(steps)), Step("face", face=rng.choice(faces)))
        key = " ".join(s.label() for s in steps)
        if key not in _recent:
            _recent.append(key)
            break
    return steps


# ----- doing it ---------------------------------------------------------------------------------
def build(a: "Animator", steps: list[Step], faces: bool = True) -> tuple[Timeline, float]:
    tl, t = Timeline(), 0.0
    serial = a.antic_serial
    for step in steps[:MAX_STEPS + 4]:
        if t > MAX_SECONDS:
            break
        if step.move == "face":
            if faces:
                tl.at(t, lambda f=step.face: a.antic_serial == serial and a.express(f, hold=2.0))
            continue
        t += MOVES[step.move](tl, a, t, step)
    return tl, t


def perform(a: "Animator", steps: list[Step], faces: bool = True) -> float:
    """Play a phrase now. `faces=False` moves his body only (he's talking). Returns seconds."""
    if not steps:
        return 0.0
    tl, took = build(a, steps, faces)
    a.play(tl)
    if faces and any(s.move == "face" for s in steps):
        took = max(took, 2.0)
    return took + .2
