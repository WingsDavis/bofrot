"""The rig: every value the renderer reads to pose Bofrot.

The Animator fills a Pose every frame (breathing, blinking, springs,
expressions); the renderer only reads it. Layout points are measured from
the cut-out artwork (see sprites.py), so the code-drawn eyes land exactly
where the reference sheet draws them.
"""
from __future__ import annotations

from dataclasses import dataclass

from character import sprites as S


@dataclass
class Pose:
    squash: float = 1.0      # vertical scale around the feet; width compensates
    lift: float = 0.0        # hop height in design units (shadow stays down)
    lean: float = 0.0        # whole-body tilt, degrees
    grow: float = 1.0        # overall size multiplier (reminders make him bigger)
    head_tilt: float = 0.0   # degrees, around the neck (puppet only)
    head_dy: float = 0.0     # head bob, design units (puppet only)
    look_x: float = 0.0      # -1..1, eyes left/right
    look_y: float = 0.0      # -1..1, eyes up/down
    blink: float = 0.0       # 0 open .. 1 closed
    antenna: float = 0.0     # antenna swing, degrees (spring physics, puppet only)
    arm_l: float = 0.0       # kept for timelines; the cut-out arms don't move
    arm_r: float = 0.0
    facing: int = 1          # 1 right, -1 left (mirrors the body)
    bars: tuple = ()         # ((fraction 0..1, label, higher_is_better), ...) for the "bars" face
    turn: float = 0.0        # 0..1, turned half away (sulking): narrower, visor to the side
    sprite: str = ""         # a whole pose from the sheet ("" = the neutral puppet)
    frame: str = ""          # AI idle-clip frame drawn instead of the puppet layers
                             # (eyes painted out; the code face goes on its visor)
    face: str = "oval"       # eye style, see faces.py (puppet only)
    mouth: str = ""          # mouth style, "" for none
    mouth_open: float = 0.0  # 0..1, for the talking mouth
    face_time: float = 0.0   # seconds, drives animated faces (spirals, dots)
    face_squash: float = 0.0 # 0..1, the blink that hides a face change (all faces)
    glow: float = 0.0        # 0..1 antenna tip glow (listening)


# Design-space layout. Origin is the centre point between Bofrot's feet,
# y grows downward, so everything above the ground is negative.
CHAR_HEIGHT = S.CHAR_HEIGHT
SHADOW_RY = 8.0

_N = S.META["neutral"]
_P = _N["puppet"]


def _d(x: float, y: float) -> tuple[float, float]:
    return S.to_design("neutral", x, y)


NECK = _d(*_P["neck"])                        # head tilts around this point
ANTENNA_BASE = _d(*_P["antenna_base"])        # antenna swings around this point
ANTENNA_TIP = _d(*_P["antenna_tip"])          # tip centre at rest (head space)
VISOR_C = _d(_N["visor"]["cx"], _N["visor"]["cy"])
VISOR_RX, VISOR_RY = _N["visor"]["hw"] * S.K, _N["visor"]["hh"] * S.K

_EYES = _N["eyes"]
EYE_POS = {-1: _d(_EYES[0]["cx"], _EYES[0]["cy"]), 1: _d(_EYES[1]["cx"], _EYES[1]["cy"])}
EYE_RX = sum(e["rx"] for e in _EYES) / 2 * S.K * 1.1
EYE_RY = sum(e["ry"] for e in _EYES) / 2 * S.K * 1.0
EYE_CY = (EYE_POS[-1][1] + EYE_POS[1][1]) / 2
FACE_X = (EYE_POS[-1][0] + EYE_POS[1][0]) / 2            # the face's centre line
EYE_LOOK_X, EYE_LOOK_Y = 11.0, 5.0
MOUTH_Y = EYE_CY + EYE_RY + 8.0
