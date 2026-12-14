"""Faces: the white eye shapes and small orange mouths drawn on the visor.

Eye shapes are built once in eye-local coordinates (eye centre at 0,0;
left eye = side -1, right eye = side +1) and only moved, blinked and
rotated per frame. The painter must be in head space (see renderer).

Eye styles
    oval      tall ovals (default)          wide      big round ovals (surprised)
    squint    > <  (excited, celebrating)   happy     ^ ^  (love)
    closed    curved shut eyes (chill, sleeping)
    half      half-lidded, right brow raised (smug)
    angry     slanted tops, low inner corners
    sad       slanted tops, high inner corners
    tired     droopy half-lids
    spiral    spinning spirals (dizzy)      dots      three bouncing dots (thinking)
    bars      tiny CPU / RAM / battery bars (system stats, from pose.bars)
Mouth styles: smile, open, o, smirk, frown, talk ("" = none).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from character import palette as C
from character import rig as R
from character.rig import Pose

RX, RY = R.EYE_RX, R.EYE_RY


def _ellipse(rx: float, ry: float) -> QPainterPath:
    p = QPainterPath()
    p.addEllipse(QPointF(0, 0), rx, ry)
    return p


def _poly(*pts: tuple[float, float]) -> QPainterPath:
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    p.closeSubpath()
    return p


def _cut_above(path: QPainterPath, side: int, outer_y: float, inner_y: float) -> QPainterPath:
    """Remove everything above a slanted lid line (outer edge -> inner edge)."""
    ox, ix = side * (RX + 3), -side * (RX + 3)
    return path.subtracted(_poly((ox, outer_y), (ix, inner_y), (ix, -60), (ox, -60)))


def _bottom_part(path: QPainterPath, top: float) -> QPainterPath:
    keep = QPainterPath()
    keep.addRect(QRectF(-30, top, 60, 60))
    return path.intersected(keep)


def _stroke(*pts: tuple[float, float]) -> QPainterPath:
    p = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        p.lineTo(x, y)
    return p


def _quad(a: tuple[float, float], ctrl: tuple[float, float], b: tuple[float, float]) -> QPainterPath:
    p = QPainterPath(QPointF(*a))
    p.quadTo(QPointF(*ctrl), QPointF(*b))
    return p


def _spiral() -> QPainterPath:
    p = QPainterPath(QPointF(0, 0))
    turns, r_max, n = 2.2, 10.5, 60
    for i in range(1, n + 1):
        th = 2 * math.pi * turns * i / n
        r = r_max * i / n
        p.lineTo(r * math.cos(th), r * math.sin(th))
    return p


_OVAL = _ellipse(RX, RY)

# Filled eye shapes, per side.
FILLED: dict[str, dict[int, QPainterPath]] = {
    "oval": {s: _OVAL for s in (-1, 1)},
    "wide": {s: _ellipse(RX * 1.3, RY * 1.1) for s in (-1, 1)},
    "half": {s: _bottom_part(_OVAL, -3) for s in (-1, 1)},
    "tired": {s: _cut_above(_OVAL, s, 2, -1) for s in (-1, 1)},
    "angry": {s: _cut_above(_OVAL, s, -RY * 0.6, RY * 0.12) for s in (-1, 1)},
    "sad": {s: _cut_above(_OVAL, s, -RY * 0.02, -RY * 0.62) for s in (-1, 1)},
}

# Stroked eye shapes, per side.
STROKED: dict[str, dict[int, QPainterPath]] = {
    "squint": {-1: _stroke((-6, -9), (6, 0), (-6, 9)), 1: _stroke((6, -9), (-6, 0), (6, 9))},
    "happy": {s: _quad((-9.5, 5), (0, -14), (9.5, 5)) for s in (-1, 1)},
    "closed": {s: _quad((-9.5, -2), (0, 11), (9.5, -2)) for s in (-1, 1)},
}

# Extra white lid/brow lines drawn over some filled styles.
LIDS: dict[str, dict[int, QPainterPath]] = {
    "half": {-1: _stroke((-RX - 2, -6), (RX + 2, -5)),
             1: _quad((-RX - 1, -22), (0, -30), (RX + 3, -25))},     # raised brow
    "tired": {-1: _stroke((-RX - 2, 0), (RX + 2, -3)), 1: _stroke((-RX - 2, -3), (RX + 2, 0))},
}

_SPIRAL = _spiral()
NO_BLINK = {"squint", "happy", "closed", "spiral", "dots", "bars"}

_EYE_PEN = QPen(C.EYE, 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_LID_PEN = QPen(C.EYE, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_SPIRAL_PEN = QPen(C.EYE, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
_MOUTH_PEN = QPen(C.MOUTH, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _look(pose: Pose, face: str) -> tuple[float, float]:
    lx, ly = pose.look_x, pose.look_y
    n = math.hypot(lx, ly)
    if n > 1:
        lx, ly = lx / n, ly / n
    reach = 0.6 if face == "wide" else 1.0
    return lx * R.EYE_LOOK_X * reach, ly * R.EYE_LOOK_Y * reach


def paint_face(p: QPainter, pose: Pose) -> None:
    """Eyes and mouth, in head space. Leaves pen as NoPen."""
    face = pose.face
    dx, dy = _look(pose, face)
    if face == "dots":
        _paint_dots(p, pose.face_time)
    elif face == "bars":
        _paint_bars(p, pose.bars, pose.face_time)
    else:
        blink = max(0.0 if face in NO_BLINK else pose.blink, pose.face_squash)
        for side in (-1, 1):
            p.save()
            ex, ey = R.EYE_POS[side]
            p.translate(ex + dx, ey + dy)
            _paint_eye(p, face, side, blink, pose.face_time)
            p.restore()
    if pose.mouth:
        p.save()
        p.translate(R.FACE_X + dx * 0.5, R.MOUTH_Y + dy * 0.4)
        _paint_mouth(p, pose.mouth, pose.mouth_open)
        p.restore()
    p.setPen(Qt.PenStyle.NoPen)


def _paint_eye(p: QPainter, face: str, side: int, blink: float, t: float) -> None:
    open_ = 1.0 - blink
    if open_ < 0.2:                      # shut: a short flat line
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.EYE)
        p.drawRoundedRect(QRectF(-RX - 1, -1.6, 2 * RX + 2, 3.2), 1.6, 1.6)
        return
    if open_ < 1.0:
        p.scale(1.0, open_)
    if face == "spiral":
        p.rotate(side * t * 420)
        p.setPen(_SPIRAL_PEN)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(_SPIRAL)
        return
    if face in STROKED:
        p.setPen(_EYE_PEN)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(STROKED[face][side])
        return
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C.EYE)
    p.drawPath(FILLED.get(face, FILLED["oval"])[side])
    if face in LIDS:
        p.setPen(_LID_PEN)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(LIDS[face][side])


def _paint_dots(p: QPainter, t: float) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C.EYE)
    for i, x in enumerate((-20.0, 0.0, 20.0)):
        bounce = max(0.0, math.sin(t * 6.0 - i * 0.9))
        p.drawEllipse(QPointF(R.FACE_X + x, R.EYE_CY - 7 * bounce), 6.0, 6.0)


_GOOD, _MID, _BAD = QColor("#7BD88F"), C.ORANGE, QColor("#F2644A")
_BAR_PEN = QPen(C.EYE, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _paint_bars(p: QPainter, bars: tuple, t: float) -> None:
    """Little level bars on the visor, filling up when they appear. The last can be a battery."""
    if not bars:
        return
    n = len(bars)
    w, h, gap = 13.0, 32.0, 25.0
    top = R.EYE_CY - 20
    grow = 1 - (1 - min(1.0, t / 0.7)) ** 3
    font = p.font()
    font.setPixelSize(9)
    font.setBold(True)
    p.setFont(font)
    for i, (frac, label, good_high) in enumerate(bars):
        x = R.FACE_X + (i - (n - 1) / 2) * gap - w / 2
        frac = max(0.0, min(1.0, frac))
        level = frac if not good_high else 1 - frac          # how worrying it is
        color = _GOOD if level < 0.6 else _MID if level < 0.85 else _BAD
        fill = (h - 4) * frac * grow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x + 2, top + h - 2 - fill, w - 4, fill), 1.5, 1.5)
        p.setPen(_BAR_PEN)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(x, top, w, h), 3, 3)
        if label == "B":                                     # battery nub
            p.drawLine(QPointF(x + w / 2 - 2.5, top - 2.5), QPointF(x + w / 2 + 2.5, top - 2.5))
        p.setPen(C.EYE)
        p.drawText(QRectF(x - 4, top + h + 1, w + 8, 11), Qt.AlignmentFlag.AlignCenter, label)


def _paint_mouth(p: QPainter, mouth: str, open_amount: float) -> None:
    if mouth in ("smile", "smirk", "frown"):
        p.setPen(_MOUTH_PEN)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if mouth == "smile":
            p.drawPath(_quad((-6.5, -2), (0, 6), (6.5, -2)))
        elif mouth == "frown":
            p.drawPath(_quad((-5.5, 3), (0, -3.5), (5.5, 3)))
        else:
            path = QPainterPath(QPointF(-6, 0.5))
            path.cubicTo(-2, 3.5, 3, 2.5, 7, -4)
            p.drawPath(path)
        return
    p.setPen(Qt.PenStyle.NoPen)
    if mouth == "open":
        d = QPainterPath(QPointF(-7.5, -3.5))
        d.lineTo(7.5, -3.5)
        d.cubicTo(7.5, 4.5, 3.5, 8.5, 0, 8.5)
        d.cubicTo(-3.5, 8.5, -7.5, 4.5, -7.5, -3.5)
        p.setBrush(C.MOUTH_INNER)
        p.drawPath(d)
        p.setBrush(C.MOUTH)
        p.drawEllipse(QPointF(0, 5.2), 4.2, 2.8)        # tongue
    elif mouth == "o":
        p.setBrush(C.MOUTH)
        p.drawEllipse(QPointF(0, 0), 4.6, 5.6)
        p.setBrush(C.MOUTH_INNER)
        p.drawEllipse(QPointF(0, 0.4), 2.7, 3.6)
    elif mouth == "talk":
        h = 1.6 + 5.4 * max(0.0, min(1.0, open_amount))
        p.setBrush(C.MOUTH)
        p.drawEllipse(QPointF(0, 0), 5.8, h)
        if h > 3:
            p.setBrush(C.MOUTH_INNER)
            p.drawEllipse(QPointF(0, -h * 0.15), 3.6, h * 0.55)
