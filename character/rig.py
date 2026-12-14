"""The rig: every value the renderer reads to pose Bofrot.

The Animator fills a Pose every frame (breathing, blinking, springs,
expressions); the renderer only reads it. Proportions below were measured
from assets/references (about 0.7 design units per reference pixel).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Pose:
    squash: float = 1.0      # vertical scale around the feet; width compensates
    lift: float = 0.0        # hop height in design units (shadow stays down)
    lean: float = 0.0        # whole-body tilt, degrees
    head_tilt: float = 0.0   # degrees, around the neck
    head_dy: float = 0.0     # head bob, design units
    look_x: float = 0.0      # -1..1, eyes left/right
    look_y: float = 0.0      # -1..1, eyes up/down
    blink: float = 0.0       # 0 open .. 1 closed
    antenna: float = 0.0     # extra antenna angle, degrees (spring physics)
    arm_l: float = 0.0       # degrees, positive raises the arm outward
    arm_r: float = 0.0
    facing: int = 1          # 1 right, -1 left (mirrors the body)
    lie: float = 0.0         # 0 standing .. 1 lying on his side (sleeping)
    arms_front: tuple[bool, bool] = (False, False)  # draw arm over the head (hands to face)
    face: str = "oval"       # eye style, see faces.py
    mouth: str = ""          # mouth style, "" for none
    mouth_open: float = 0.0  # 0..1, for the talking mouth
    face_time: float = 0.0   # seconds, drives animated faces (spirals, dots)
    face_squash: float = 0.0 # 0..1, the blink that hides a face change (all faces)
    glow: float = 0.0        # 0..1 antenna tip glow (listening)


# Design-space layout. Origin is the centre point between Bofrot's feet,
# y grows downward, so everything above the ground is negative.
CHAR_HEIGHT = 225.0          # antenna tip to feet

SHADOW_RX, SHADOW_RY = 66.0, 8.0

# Short, thick legs that nearly touch (the reference has just a line between them).
LEG_X, LEG_TOP, LEG_BOTTOM, LEG_W = 20.0, -42.0, -1.0, 36.0

# Chunky arms hanging slightly outward from the shoulders.
SHOULDER_X, SHOULDER_Y = 36.0, -70.0
HAND_X, HAND_Y = 47.0, -39.0
ARM_R = 12.5

NECK_Y = -78.0
HEAD_CY, HEAD_RX, HEAD_RY, HEAD_K = -133.0, 78.0, 64.0, 0.6
VISOR_CY, VISOR_RX, VISOR_RY, VISOR_K = -128.0, 60.0, 39.0, 0.74
EYE_X, EYE_CY, EYE_RX, EYE_RY = 26.0, -128.0, 8.5, 16.0
EYE_LOOK_X, EYE_LOOK_Y = 12.0, 6.0
MOUTH_Y = -100.0             # between the eyes' bottom and the visor's bottom edge
# Tall rings sitting on the head's side edge.
EAR_X, EAR_CY, EAR_RX, EAR_RY = 73.0, -128.0, 9.0, 21.0

ANTENNA_BASE = (36.0, -184.0)
ANTENNA_TILT = 42.0          # degrees right of vertical, at rest
ANTENNA_LEN = 20.0
ANTENNA_TIP_W, ANTENNA_TIP_H = 30.0, 23.0
ANTENNA_STICK = 6.0

STROKE = 4.2

# Lying down (sleeping): the body turns flat about a point in the belly and
# drops onto the ground; the head counter-tilts (expression head_tilt 70) and
# shifts down-left to rest on the ground beside it, as in the reference.
# DROP and HEAD_DY were measured so both rest exactly on the ground line.
LIE_PIVOT_Y = -96.0
LIE_ANGLE = 90.0             # degrees, head goes to the left
LIE_DROP = 35.5
LIE_DX = 3.5                 # keeps the lying pose centred in the window
LIE_HEAD_DX, LIE_HEAD_DY = -26.0, 44.2
