"""Bofrot, fully drawn: an articulated, painted vector rig (prototype).

Every part is its own shape, so he can move into any pose: rubber-hose arms
and legs that bend, a head that tilts and turns (the visor slides round and
the ears swing, a fake 3/4 view), a squashy pear body, a springy antenna.
Painted look to match the reference sheets: soft warm gradients, a glossy
visor, rim shading, a shadow under the chin and a thick sticker outline.

Coordinates: design units, origin between his feet, y down (so up is
negative). He's about 225 units tall, like the cut-out version.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient, QTransform)

from character import faces
from character import rig as R

# ----- palette (sampled from the reference) ---------------------------------------------
INK = QColor("#241D18")
CREAM_LIGHT = QColor("#FFFCF6")
CREAM = QColor("#FFF3E3")
CREAM_SHADE = QColor("#EFD6BC")
CREAM_DEEP = QColor("#E2C3A3")
VISOR_TOP = QColor("#2E2824")
VISOR_BOTTOM = QColor("#120F0D")
ORANGE = QColor("#F7913D")
ORANGE_LIGHT = QColor("#FFB066")
ORANGE_DARK = QColor("#DD6A1E")
EAR_INNER = QColor("#FFE6CC")
STICK = QColor("#3A302A")

OUTLINE_W = 3.6

# ----- proportions ------------------------------------------------------------------------
HEAD_CY, HEAD_RX, HEAD_RY = -146.0, 78.0, 61.0
VISOR_CY, VISOR_RX, VISOR_RY = -140.0, 58.0, 37.0
EAR_X, EAR_Y, EAR_RY, EAR_RX = 74.0, -138.0, 20.0, 9.0
NECK = (0.0, -92.0)
BODY_TOP, BODY_BOTTOM = -98.0, -20.0
SHOULDER = (35.0, -74.0)
HIP = (17.0, -28.0)
ARM_LEN, LEG_LEN = 22.0, 13.0
LEG_R = 15.0


@dataclass
class DPose:
    # whole body
    squash: float = 1.0          # vertical scale about the feet (1 = rest)
    lift: float = 0.0            # off the ground
    lean: float = 0.0            # degrees, about the feet
    lie: float = 0.0             # 0..1 tipping over onto his belly (sleeping)
    sit: float = 0.0             # 0..1 sat down, legs forward
    facing: int = 1
    grow: float = 1.0
    # head
    head_tilt: float = 0.0       # degrees
    head_yaw: float = 0.0        # -1..1, turned to his left/right (3/4 view)
    head_pitch: float = 0.0      # -1..1, looking down/up (visor slides)
    head_dy: float = 0.0
    antenna: float = 0.0         # degrees of swing
    # limbs: angle from hanging straight down, degrees (positive = raised outward/up)
    arm_l: float = 0.0
    arm_r: float = 0.0
    arm_l_bend: float = 0.0      # elbow bend, degrees (positive curls the hand inward)
    arm_r_bend: float = 0.0
    arm_l_len: float = 1.0       # rubber-hose stretch
    arm_r_len: float = 1.0
    leg_l: float = 0.0           # positive swings the foot forward/out
    leg_r: float = 0.0
    leg_l_bend: float = 0.0
    leg_r_bend: float = 0.0
    # face (same meaning as rig.Pose, drawn by faces.py)
    face: str = "oval"
    mouth: str = ""
    look_x: float = 0.0
    look_y: float = 0.0
    blink: float = 0.0
    mouth_open: float = 0.0
    face_time: float = 0.0
    face_squash: float = 0.0
    bars: tuple = ()
    glow: float = 0.0


# ----- geometry helpers ----------------------------------------------------------------------

def _rot(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def _blob(cx: float, cy: float, rx: float, ry: float, n: float = 2.5, bottom: float = 1.0,
          steps: int = 72) -> QPainterPath:
    """A soft rounded-square shape (superellipse); `bottom` flattens the lower half."""
    path = QPainterPath()
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        x = cx + rx * math.copysign(abs(c) ** (2 / n), c)
        y = cy + ry * math.copysign(abs(s) ** (2 / n), s) * (bottom if s > 0 else 1.0)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    path.closeSubpath()
    return path


def _limb(p0: tuple[float, float], angle: float, bend: float, length: float,
          r0: float, r1: float, side: int) -> tuple[QPainterPath, tuple[float, float]]:
    """A rubber-hose limb: a tapered tube along a curve, rounded at both ends.

    angle: direction from straight down, degrees (towards `side` when positive)
    bend: how much the far end curls (degrees)
    """
    a = math.radians(angle) * side
    d = (math.sin(a), math.cos(a))                       # unit direction, y down
    mid = (p0[0] + d[0] * length * 0.5, p0[1] + d[1] * length * 0.5)
    b = math.radians(angle + bend) * side
    end = (mid[0] + math.sin(b) * length * 0.5, mid[1] + math.cos(b) * length * 0.5)
    ctrl = (2 * mid[0] - 0.5 * (p0[0] + end[0]), 2 * mid[1] - 0.5 * (p0[1] + end[1]))

    def pt(t: float) -> tuple[float, float]:
        u = 1 - t
        return (u * u * p0[0] + 2 * u * t * ctrl[0] + t * t * end[0],
                u * u * p0[1] + 2 * u * t * ctrl[1] + t * t * end[1])

    n = 12
    pts = [pt(i / n) for i in range(n + 1)]
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        x0, y0 = pts[max(0, i - 1)]
        x1, y1 = pts[min(n, i + 1)]
        tx, ty = x1 - x0, y1 - y0
        ln = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / ln, tx / ln
        r = r0 + (r1 - r0) * (i / n)
        left.append((x + nx * r, y + ny * r))
        right.append((x - nx * r, y - ny * r))
    path = QPainterPath(QPointF(*left[0]))
    for q in left[1:]:
        path.lineTo(*q)
    # round end
    ex, ey = pts[-1]
    tx, ty = ex - pts[-2][0], ey - pts[-2][1]
    ang = math.degrees(math.atan2(ty, tx))
    for k in range(1, 12):
        th = math.radians(ang + 90 - 180 * k / 12)
        path.lineTo(ex + r1 * math.cos(th), ey + r1 * math.sin(th))
    for q in reversed(right):
        path.lineTo(*q)
    sx, sy = pts[0]
    for k in range(1, 12):
        th = math.radians(ang - 90 - 180 * k / 12)
        path.lineTo(sx + r0 * math.cos(th), sy + r0 * math.sin(th))
    path.closeSubpath()
    return path, pts[-1]


def _limb_line(p0: tuple[float, float], angle: float, bend: float,
               length: float, side: int) -> list[tuple[float, float]]:
    """Points along a limb's centre: straight out at `angle`, curling by `bend` toward the end."""
    pts = [p0]
    n = 8
    x, y = p0
    for i in range(n):
        a = math.radians(angle + bend * (i + 0.5) / n) * side
        x += math.sin(a) * length / n
        y += math.cos(a) * length / n
        pts.append((x, y))
    return pts


def _paint_limb(p: QPainter, pts: list[tuple[float, float]], r: float, r_end: float,
                light: tuple[float, float] = (0.35, 0.3)) -> None:
    """A rubber-hose limb as two strokes (ink, then cream) so bends never tangle the outline."""
    path = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        path.lineTo(*q)
    ex, ey = pts[-1]
    box = path.boundingRect().adjusted(-r_end, -r_end, r_end, r_end)
    cap, join = Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
    p.setBrush(INK)
    p.setPen(QPen(INK, 2 * r + 2 * OUTLINE_W, Qt.PenStyle.SolidLine, cap, join))
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(ex, ey), r_end + OUTLINE_W, r_end + OUTLINE_W)
    brush = _cream_brush(box, light)
    p.setPen(QPen(brush, 2 * r, Qt.PenStyle.SolidLine, cap, join))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawEllipse(QPointF(ex, ey), r_end, r_end)


def _body_path(squash: float) -> QPainterPath:
    """Pear-shaped body: narrow at the neck, round belly, flat-ish bottom."""
    top, bot = BODY_TOP, BODY_BOTTOM
    h = bot - top
    wn, wb, wl = 30.0, 46.0, 40.0                       # half widths: neck, belly, bottom
    path = QPainterPath(QPointF(0, top))
    path.cubicTo(wn * 0.7, top, wn, top + h * 0.05, wn + 2, top + h * 0.22)
    path.cubicTo(wb, top + h * 0.45, wb + 1, top + h * 0.75, wl, bot - 2)
    path.cubicTo(wl * 0.7, bot + 1, 6, bot + 1, 0, bot - 1)
    path.cubicTo(-6, bot + 1, -wl * 0.7, bot + 1, -wl, bot - 2)
    path.cubicTo(-wb - 1, top + h * 0.75, -wb, top + h * 0.45, -wn - 2, top + h * 0.22)
    path.cubicTo(-wn, top + h * 0.05, -wn * 0.7, top, 0, top)
    path.closeSubpath()
    return path


# Points on his outline used to rest him on the ground when he lies down.
_LIE_PROBE = [(x, HEAD_CY + y) for x, y in ((-78, 0), (-70, 30), (-50, 52), (0, 58), (50, 52), (70, 30), (78, 0),
                                              (-60, -40), (0, -61), (60, -40))] + [(-46, -60), (46, -60), (-38, -10),
                                                                                     (38, -10)]

# ----- painting helpers --------------------------------------------------------------------------

_PEN = QPen(INK, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _cream_brush(rect: QRectF, light: tuple[float, float] = (0.36, 0.28)) -> QBrush:
    """Soft painted shading: lit from the top left, warm shade toward the lower right."""
    c = QPointF(rect.x() + rect.width() * light[0], rect.y() + rect.height() * light[1])
    g = QRadialGradient(c, max(rect.width(), rect.height()) * 0.95)
    g.setColorAt(0.0, CREAM_LIGHT)
    g.setColorAt(0.45, CREAM)
    g.setColorAt(0.82, CREAM_SHADE)
    g.setColorAt(1.0, CREAM_DEEP)
    return QBrush(g)


def _paint_part(p: QPainter, path: QPainterPath, brush: QBrush | None = None) -> None:
    p.setPen(_PEN)
    p.setBrush(brush or _cream_brush(path.boundingRect()))
    p.drawPath(path)


class DrawnBofrot:
    """Paints a DPose. The painter must be in design space (origin between the feet)."""

    def paint(self, p: QPainter, pose: DPose) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        base = p.transform()
        self._shadow(p, pose)
        p.setTransform(self.body_transform(pose) * base)
        self._paint_figure(p, pose, base)
        p.setTransform(base)

    # ----- transforms ------------------------------------------------------------------------
    @staticmethod
    def body_transform(pose: DPose) -> QTransform:
        t = QTransform()
        t.translate(0, -pose.lift)
        if pose.lie:
            # Flop onto his belly, head down to one side, then sit on the ground.
            ang = -82 * pose.lie
            pivot = (0.0, -80.0)
            r = QTransform()
            r.translate(*pivot)
            r.rotate(ang)
            r.translate(-pivot[0], -pivot[1])
            low = max(r.map(QPointF(x, y)).y() for x, y in _LIE_PROBE)
            t.translate(25 * pose.lie, -low * pose.lie)
            t = r * t
        t.rotate(pose.lean)
        t.scale(pose.grow, pose.grow)
        t.translate(0, 14 * pose.sit)                    # sat down: bottom on the floor
        sq = max(0.5, pose.squash)
        t.scale(pose.facing / math.sqrt(sq), sq)
        return t

    def head_transform(self, pose: DPose) -> QTransform:
        nx, ny = NECK
        t = QTransform()
        t.translate(nx, ny + pose.head_dy + 6 * pose.sit)
        t.rotate(pose.head_tilt)
        t.translate(-nx, -ny)
        return t

    # ----- the figure ------------------------------------------------------------------------
    def _paint_figure(self, p: QPainter, pose: DPose, base: QTransform) -> None:
        body_t = p.transform()
        # Legs first (behind the body), then the far arm, body, near arm, head.
        front = {s: self._arm_in_front(pose, s) for s in (-1, 1)}
        self._legs(p, pose)
        if not front[-1]:
            self._arm(p, pose, -1)
        body = _body_path(pose.squash)
        _paint_part(p, body, _cream_brush(body.boundingRect(), (0.4, 0.25)))
        self._belly_shading(p, body, pose)
        if not front[1]:
            self._arm(p, pose, 1)
        p.setTransform(self.head_transform(pose) * body_t)
        self._head(p, pose)
        p.setTransform(body_t)
        for s in (-1, 1):
            if front[s]:
                self._arm(p, pose, s)

    @staticmethod
    def _arm_in_front(pose: DPose, side: int) -> bool:
        """A hand curled up toward the face (chin, cheeks) is drawn over the head."""
        ang = pose.arm_l if side < 0 else pose.arm_r
        bend = pose.arm_l_bend if side < 0 else pose.arm_r_bend
        return (ang > 60 and bend > 45) or ang > 100

    def _legs(self, p: QPainter, pose: DPose) -> None:
        for side, ang, bend in ((-1, pose.leg_l, pose.leg_l_bend), (1, pose.leg_r, pose.leg_r_bend)):
            hip = (HIP[0] * side, HIP[1])
            a = ang + 62 * pose.sit                     # sitting: feet poke out to the sides
            pts = _limb_line(hip, a, bend - 40 * pose.sit, LEG_LEN, side)
            _paint_limb(p, pts, LEG_R - 1, LEG_R, (0.4, 0.3))

    def _arm(self, p: QPainter, pose: DPose, side: int) -> None:
        ang = (pose.arm_l if side < 0 else pose.arm_r) + 28      # rest: a little out from the body
        bend = pose.arm_l_bend if side < 0 else pose.arm_r_bend
        stretch = pose.arm_l_len if side < 0 else pose.arm_r_len
        sh = (SHOULDER[0] * side, SHOULDER[1])
        pts = _limb_line(sh, ang, bend, ARM_LEN * stretch, side)
        _paint_limb(p, pts, 10.5, 12.5)

    def _belly_shading(self, p: QPainter, body: QPainterPath, pose: DPose) -> None:
        """The head's soft shadow under the chin, and a warm rim on the right."""
        p.save()
        p.setClipPath(body)
        p.setPen(Qt.PenStyle.NoPen)
        g = QRadialGradient(QPointF(0, BODY_TOP + 2), 46)
        g.setColorAt(0.0, QColor(150, 100, 60, 70))
        g.setColorAt(1.0, QColor(150, 100, 60, 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(0, BODY_TOP + 2), 52, 22)
        p.restore()

    def _head(self, p: QPainter, pose: DPose) -> None:
        yaw = max(-1.0, min(1.0, pose.head_yaw))
        head = _blob(0, HEAD_CY, HEAD_RX, HEAD_RY, n=2.35, bottom=0.92)
        # Ears: rotate round the head with the yaw. The far one slips behind.
        ears = []
        for side in (-1, 1):
            phi = math.radians(90 * side + 55 * yaw)    # 0 = facing us
            x = math.sin(phi) * (EAR_X + 1)
            width = EAR_RX + (EAR_RY - EAR_RX) * (1 - abs(math.sin(phi))) * 0.9
            front = math.cos(phi) > -0.3
            ears.append((x, width, front, side))
        for x, w, front, side in ears:
            if not front:
                self._ear(p, x, w)                      # behind the head
        _paint_part(p, head, _cream_brush(head.boundingRect(), (0.34, 0.26)))
        self._head_rim(p, head)
        self._antenna(p, pose, yaw)
        self._visor(p, pose, yaw)
        for x, w, front, side in ears:
            if front:
                self._ear(p, x, w)

    def _head_rim(self, p: QPainter, head: QPainterPath) -> None:
        """A soft highlight on the top left of the dome."""
        p.save()
        p.setClipPath(head)
        p.setPen(Qt.PenStyle.NoPen)
        g = QRadialGradient(QPointF(-30, HEAD_CY - 32), 34)
        g.setColorAt(0.0, QColor(255, 255, 255, 150))
        g.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(-30, HEAD_CY - 32), 40, 22)
        p.restore()

    def _ear(self, p: QPainter, x: float, w: float) -> None:
        p.setPen(QPen(INK, 2.6))
        p.setBrush(ORANGE)
        p.drawEllipse(QPointF(x, EAR_Y), w, EAR_RY)
        p.setPen(Qt.PenStyle.NoPen)
        g = QLinearGradient(QPointF(x, EAR_Y - EAR_RY), QPointF(x, EAR_Y + EAR_RY))
        g.setColorAt(0, EAR_INNER)
        g.setColorAt(1, QColor("#FFD2A8"))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, EAR_Y), max(1.2, w - 3.4), EAR_RY - 3.6)
        # little orange highlight arc on the ring
        p.setPen(QPen(ORANGE_LIGHT, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(x - w + 1.2, EAR_Y - EAR_RY + 1.2, 2 * w - 2.4, 2 * EAR_RY - 2.4), 100 * 16, 60 * 16)

    def _antenna(self, p: QPainter, pose: DPose, yaw: float) -> None:
        bx, by = 18 - 22 * yaw, HEAD_CY - HEAD_RY + 4
        ang = 22 + pose.antenna                          # leans right, like the sheet
        tx, ty = bx + math.sin(math.radians(ang)) * 17, by - math.cos(math.radians(ang)) * 17
        p.setPen(QPen(INK, 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(bx, by), QPointF(tx, ty))
        p.setPen(QPen(STICK, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(bx, by), QPointF(tx, ty))
        p.save()
        p.translate(tx, ty)
        p.rotate(ang * 0.8 - 8)
        tip = QRectF(-14, -20, 28, 21)
        g = QLinearGradient(tip.topLeft(), tip.bottomLeft())
        g.setColorAt(0, ORANGE_LIGHT)
        g.setColorAt(0.6, ORANGE)
        g.setColorAt(1, ORANGE_DARK)
        p.setPen(QPen(INK, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(g)
        p.drawRoundedRect(tip, 6, 6)
        p.setPen(QPen(QColor(255, 235, 210, 200), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(-6, -14), QPointF(2, -14))
        if pose.glow > 0.01:
            gl = QRadialGradient(QPointF(0, -9), 26)
            gl.setColorAt(0, QColor(255, 190, 110, int(170 * pose.glow)))
            gl.setColorAt(1, QColor(255, 190, 110, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(gl)
            p.drawEllipse(QPointF(0, -9), 26, 26)
        p.restore()

    def visor_geometry(self, pose: DPose) -> tuple[float, float, float, float]:
        yaw = max(-1.0, min(1.0, pose.head_yaw))
        cx = HEAD_RX * 0.42 * math.sin(math.radians(55 * yaw))
        cy = VISOR_CY + 8 * pose.head_pitch
        rx = VISOR_RX * (1 - 0.32 * abs(yaw))
        return cx, cy, rx, VISOR_RY

    def _visor(self, p: QPainter, pose: DPose, yaw: float) -> None:
        cx, cy, rx, ry = self.visor_geometry(pose)
        visor = _blob(cx, cy, rx, ry, n=2.7, bottom=0.94)
        g = QLinearGradient(QPointF(cx, cy - ry), QPointF(cx, cy + ry))
        g.setColorAt(0, VISOR_TOP)
        g.setColorAt(1, VISOR_BOTTOM)
        p.setPen(QPen(INK, 2.0))
        p.setBrush(g)
        p.drawPath(visor)
        # glossy sheen along the top
        p.save()
        p.setClipPath(visor)
        p.setPen(Qt.PenStyle.NoPen)
        sheen = QLinearGradient(QPointF(cx, cy - ry), QPointF(cx, cy - ry * 0.2))
        sheen.setColorAt(0, QColor(255, 255, 255, 38))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(sheen)
        p.drawEllipse(QPointF(cx - rx * 0.12, cy - ry * 0.75), rx * 0.85, ry * 0.55)
        # the face, drawn by faces.py in its own head space, mapped onto this visor
        m = QTransform()
        m.translate(cx, cy)
        m.scale(rx / R.VISOR_RX, ry / R.VISOR_RY)
        m.translate(-R.VISOR_C[0], -R.VISOR_C[1])
        p.setTransform(m * p.transform())
        faces.paint_face(p, pose)                        # type: ignore[arg-type]
        p.restore()

    def _shadow(self, p: QPainter, pose: DPose) -> None:
        spread = 1.0 + 0.5 * pose.lie
        fade = max(0.25, 1 - pose.lift / 120)
        g = QRadialGradient(QPointF(0, 0), 60 * spread)
        g.setColorAt(0, QColor(90, 60, 30, int(70 * fade)))
        g.setColorAt(1, QColor(90, 60, 30, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.save()
        p.translate(20 * pose.lie, 0)
        p.scale(1.0, 0.16)
        p.drawEllipse(QPointF(0, 0), 60 * spread * (1.1 - 0.2 * fade), 60 * spread)
        p.restore()
