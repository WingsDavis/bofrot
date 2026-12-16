"""Bofrot's expressions: pose, face, mouth and effects for each mood.

An expression either uses `sprite`, a whole pose from the reference sheet
drawn exactly as the artist drew it (face included), or the neutral puppet
with code-drawn eyes and mouth (`face`, `mouth`) so he can look around,
blink and talk.

`body` values are offsets the Animator springs toward (so every change
overshoots a little and settles): squash, lean, and for the puppet only,
head_tilt and head_dy.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Expression:
    name: str
    face: str = "oval"
    mouth: str = ""
    sprite: str = ""                           # a pose from the sheet ("" = puppet)
    clip: str = ""                             # an AI-animated clip played once (falls back to sprite)
    body: dict[str, float] = field(default_factory=dict)
    effects: tuple[str, ...] = ()
    look: tuple[float, float] | None = None   # lock the eyes here instead of tracking
    glow: bool = False                         # antenna tip glows
    breath: float = 1.0                        # breathing period multiplier
    talk: bool = False                         # animate the mouth
    wobble: bool = False                       # head keeps swaying (not cacheable)
    look_local: bool = False                   # `look` is relative to where he faces


_LIST = [
    Expression("neutral"),
    # Poses straight from the sticker sheet.
    Expression("happy", sprite="happy", clip="wave", effects=("sparks",)),   # waving
    Expression("excited", sprite="excited", body={"squash": 0.03}, effects=("sparks_loop",)),
    Expression("smug", sprite="smug", effects=("sparkle",)),
    Expression("chill", sprite="sitting", mouth="smile", breath=1.35),  # sitting, wide awake
    Expression("sleeping", sprite="sleeping", effects=("zzz", "dream"), look=(0.0, 0.0), breath=1.8),
    Expression("angry", sprite="angry", effects=("anger", "steam")),
    Expression("surprised", sprite="surprised", body={"squash": 0.04}, effects=("exclaim",)),
    Expression("confused", sprite="confused", effects=("question",)),
    Expression("celebrating", sprite="celebrating", body={"squash": 0.04}, effects=("stars",)),
    # The puppet, with code-drawn faces.
    Expression("talking", mouth="talk", talk=True),
    Expression("eating", face="happy", mouth="talk", talk=True, effects=("crumbs",)),   # v2: munching a bofrot
    Expression("listening", face="wide",
               body={"head_dy": 4, "squash": -0.03, "head_tilt": -6},
               effects=("soundwave",), glow=True),
    Expression("love", face="happy", mouth="smile",
               body={"head_tilt": 6, "squash": 0.02}, effects=("hearts",)),
    Expression("dizzy", face="spiral", effects=("orbit_stars",), wobble=True, look=(0.0, 0.0)),
    Expression("thinking", face="dots", body={"head_tilt": 5}, look=(0.0, 0.0)),
    Expression("loading", face="dots", look=(0.0, 0.0)),            # visor rebooting (antic)
    Expression("sad", face="sad", mouth="frown",
               body={"head_dy": 4, "squash": -0.04, "head_tilt": 4}),
    # Resting faces picked by his mood.
    Expression("content", mouth="smile", breath=1.1),
    Expression("glum", face="tired", body={"head_dy": 3, "squash": -0.02}, breath=1.3),
    Expression("grumpy", face="angry", mouth="frown", body={"head_tilt": -3, "squash": -0.02}),
    # Ignored for ages: sat down, half turned away, looking off to the side.
    Expression("sulk", face="sad", mouth="frown",
               body={"squash": -0.08, "head_dy": 6, "head_tilt": 5, "turn": 1.0},
               effects=("grumble",), look=(0.95, 0.4), look_local=True, breath=1.5),
    # System stats (stage 11).
    Expression("stats", face="bars", look=(0.0, 0.0)),
    Expression("hot", face="tired", mouth="o", body={"head_dy": 3, "squash": -0.03},
               effects=("sweat", "fan"), breath=0.7),
    Expression("panic", face="wide", mouth="o", body={"squash": 0.03},
               effects=("exclaim", "sweat"), wobble=True),
    # v2: Wi-Fi dropped: antenna droops, head sways about hunting for a signal.
    Expression("no_signal", face="sad", body={"antenna": 44, "head_dy": 3, "squash": -0.02},
               effects=("question",), wobble=True),
    # v2: disk nearly full: puffed out wide and short, cheeks full, a bead of sweat.
    Expression("stuffed", face="squint", mouth="o", body={"squash": -0.11, "head_dy": 5},
               effects=("sweat",), breath=0.8),
    # v2: the volume is far too loud: eyes squeezed shut, ducking, noise battering him.
    Expression("too_loud", face="squint", mouth="frown", body={"squash": -0.06, "head_dy": 6, "head_tilt": -4},
               effects=("noise",), wobble=True),
    # v2: weather mood: cold out: hunched up, shivering, breath puffs and snowflakes.
    Expression("cold", face="squint", mouth="frown", body={"squash": -0.05, "head_dy": 5},
               effects=("frost",), wobble=True, breath=0.5),
    # v2: typing race: eyes down on the keys, tongue-out concentration, a keyboard to hammer.
    Expression("typing", face="squint", mouth="o", body={"head_dy": 4, "look_y": 0.6},
               effects=("keyboard",)),
    # v2: meeting mode: finger to his lips, eyes soft.
    Expression("shh", face="squint", mouth="o", body={"head_dy": 2}, effects=("shh",)),
    Expression("tired", face="tired",
               body={"head_dy": 5, "squash": -0.05, "head_tilt": 6},
               effects=("sweat",), breath=1.5),
]

EXPRESSIONS: dict[str, Expression] = {e.name: e for e in _LIST}
NAMES = [e.name for e in _LIST]
