"""The rig: every value the renderer reads to pose Bofrot.

Stage 1 only draws the default (neutral) pose. Later stages animate these
fields (breathing, blinking, squash and stretch, antenna spring) and add
an expression layer on top.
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


# Design-space layout. Origin is the centre point between Bofrot's feet,
# y grows downward, so everything above the ground is negative.
CHAR_HEIGHT = 225.0          # antenna tip to feet

SHADOW_RX, SHADOW_RY = 52.0, 7.0

LEG_X, LEG_TOP, LEG_BOTTOM, LEG_W = 16.0, -34.0, -1.0, 24.0

SHOULDER_X, SHOULDER_Y = 30.0, -70.0
HAND_X, HAND_Y = 43.0, -47.0
ARM_R = 11.5

NECK_Y = -76.0
HEAD_CY, HEAD_RX, HEAD_RY, HEAD_K = -128.0, 72.0, 62.0, 0.6
VISOR_CY, VISOR_RX, VISOR_RY, VISOR_K = -121.0, 53.0, 36.0, 0.68
EYE_X, EYE_CY, EYE_RX, EYE_RY = 21.0, -121.0, 9.0, 15.0
EYE_LOOK_X, EYE_LOOK_Y = 11.0, 6.0
EAR_X, EAR_CY, EAR_RX, EAR_RY = 70.0, -121.0, 9.0, 15.0

ANTENNA_BASE = (10.0, -184.0)
ANTENNA_TILT = 20.0          # degrees right of vertical, at rest
ANTENNA_LEN = 30.0
ANTENNA_TIP_W, ANTENNA_TIP_H = 24.0, 18.0

STROKE = 5.0
