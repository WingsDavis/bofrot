"""Draws Bofrot from layered vector parts.

Layers, back to front: shadow, antenna, body group (legs + torso + arms,
fused into one silhouette), head, ear rings, visor, eyes. Expressions,
accessories and effects slot in after the eyes in later stages.

The painter passed to paint() must already be translated to the point
between Bofrot's feet and scaled from design units (see rig.py) to pixels.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QTransform)

from character import palette as C
from character import rig as R
from character.geometry import squircle
from character.rig import Pose


def _torso() -> QPainterPath:
    p = QPainterPath(QPointF(-28, -82))
    p.cubicTo(-36, -60, -42, -36, -34, -22)
    p.cubicTo(-26, -12, 26, -12, 34, -22)
    p.cubicTo(42, -36, 36, -60, 28, -82)
    p.cubicTo(15, -90, -15, -90, -28, -82)
    p.closeSubpath()
    return p


def _grow(path: QPainterPath, by: float) -> QPainterPath:
    """Scale a blobby shape about its centre so its edge moves out by ~`by`."""
    r = path.boundingRect()
    c = r.center()
    t = QTransform()
    t.translate(c.x(), c.y())
    t.scale((r.width() / 2 + by) / (r.width() / 2), (r.height() / 2 + by) / (r.height() / 2))
    t.translate(-c.x(), -c.y())
    return t.map(path)


def _arm_transform(side: int, raise_deg: float) -> QTransform:
    """Maps arm-local space (shoulder at origin, +x toward the hand) to body space."""
    sx, sy = side * R.SHOULDER_X, R.SHOULDER_Y
    rest = math.degrees(math.atan2(R.HAND_Y - sy, side * R.HAND_X - sx))
    t = QTransform()
    t.translate(sx, sy)
    t.rotate(rest - raise_deg * side)
    return t


_ARM_LEN = math.hypot(R.HAND_X - R.SHOULDER_X, R.HAND_Y - R.SHOULDER_Y)


def _arm_local(grow: float = 0.0) -> QPainterPath:
    r = R.ARM_R + grow
    p = QPainterPath()
    p.addRoundedRect(QRectF(-r, -r, _ARM_LEN + 2 * r, 2 * r), r, r)
    return p


def _crease_local(side: int) -> QPainterPath:
    """The arm's inner edge and hand tip, drawn where the arm lies on the torso."""
    r, length = R.ARM_R, _ARM_LEN
    s = side  # local +y faces the body for the right arm, -y for the left
    p = QPainterPath(QPointF(length * 0.3, s * r))
    p.lineTo(length, s * r)
    p.arcTo(QRectF(length - r, -r, 2 * r, 2 * r), -90 * s, 90 * s)
    return p


def _leg(side: int, grow: float = 0.0) -> QPainterPath:
    p = QPainterPath()
    x = side * R.LEG_X - R.LEG_W / 2
    rect = QRectF(x, R.LEG_TOP, R.LEG_W, R.LEG_BOTTOM - R.LEG_TOP).adjusted(-grow, -grow, grow, grow)
    p.addRoundedRect(rect, R.LEG_W / 2 + grow, R.LEG_W / 2.2 + grow)
    return p


# Every part is a simple curve shape, built once. Outlines are drawn as a
# dark copy of each part grown by the stroke width, then the part on top:
# Qt fills simple curves far faster than it strokes or merges paths, and
# overlapping parts fuse into one silhouette with no seams.
_G = R.STROKE
_TORSO = _torso()
_TORSO_OUT = _grow(_TORSO, _G)
_LEGS = [_leg(-1), _leg(1)]
_LEGS_OUT = [_leg(-1, _G), _leg(1, _G)]
_ARM = _arm_local()
_ARM_OUT = _arm_local(_G)
_CREASE = {-1: _crease_local(-1), 1: _crease_local(1)}
# Head outline is centred on the edge, as a pen stroke would be.
_HEAD = squircle(0, R.HEAD_CY, R.HEAD_RX, R.HEAD_RY, R.HEAD_K)
_HEAD_OUT = squircle(0, R.HEAD_CY, R.HEAD_RX + _G / 2, R.HEAD_RY + _G / 2, R.HEAD_K)
_HEAD_IN = squircle(0, R.HEAD_CY, R.HEAD_RX - _G / 2, R.HEAD_RY - _G / 2, R.HEAD_K)
_VISOR = squircle(0, R.VISOR_CY, R.VISOR_RX, R.VISOR_RY, R.VISOR_K)


def _gradient(cx: float, cy: float, radius: float, mid: float) -> QBrush:
    g = QRadialGradient(QPointF(cx, cy), radius)
    g.setColorAt(0.0, C.BODY_HIGHLIGHT)
    g.setColorAt(mid, C.BODY)
    g.setColorAt(1.0, C.BODY_SHADE)
    return QBrush(g)


class BofrotRenderer:
    def __init__(self) -> None:
        self._body_brush = _gradient(-14, -66, 62, 0.55)
        self._head_brush = _gradient(-22, R.HEAD_CY - 26, 92, 0.6)
        self._crease_pen = QPen(C.OUTLINE, R.STROKE * 0.7, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        self._stick_pen = QPen(C.OUTLINE, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        self._tip_shine = QColor(255, 196, 140, 170)

    # ----- transforms -------------------------------------------------
    @staticmethod
    def body_transform(pose: Pose) -> QTransform:
        squash = max(0.4, pose.squash)
        t = QTransform()
        t.rotate(pose.lean)
        t.translate(0, -pose.lift)
        t.scale(pose.facing / math.sqrt(squash), squash)
        return t

    @staticmethod
    def head_transform(pose: Pose, body: QTransform) -> QTransform:
        local = QTransform()
        local.translate(0, R.NECK_Y + pose.head_dy)
        local.rotate(pose.head_tilt)
        local.translate(0, -R.NECK_Y)
        return local * body

    # ----- hit testing --------------------------------------------------
    def silhouette(self, pose: Pose) -> QPainterPath:
        """Bofrot's outline in design units, for click hit-testing (not per frame)."""
        body_t = self.body_transform(pose)
        body = _TORSO_OUT.united(_LEGS_OUT[0]).united(_LEGS_OUT[1])
        for side, angle in ((-1, pose.arm_l), (1, pose.arm_r)):
            body = body.united(_arm_transform(side, angle).map(_ARM_OUT))
        head = self.head_transform(pose, body_t).map(_HEAD_OUT)
        return body_t.map(body).united(head)

    # ----- painting -----------------------------------------------------
    def paint(self, p: QPainter, pose: Pose, eyes: bool = True) -> None:
        """Draw Bofrot. eyes=False draws everything but the eyes (cacheable base)."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        base = p.transform()
        body_t = self.body_transform(pose)
        head_t = self.head_transform(pose, body_t)

        self._paint_shadow(p, pose)

        p.setTransform(head_t * base)
        self._paint_antenna(p, pose)

        p.setTransform(body_t * base)
        self._paint_body(p, pose, body_t * base)

        p.setTransform(head_t * base)
        self._paint_head(p)
        self._paint_ears(p)
        self._paint_visor(p)
        if eyes:
            self._paint_eyes(p, pose)

        p.setTransform(base)

    def paint_eyes(self, p: QPainter, pose: Pose) -> None:
        """Draw only the eyes, for layering over a cached base image."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        base = p.transform()
        p.setTransform(self.head_transform(pose, self.body_transform(pose)) * base)
        self._paint_eyes(p, pose)
        p.setTransform(base)

    def _paint_shadow(self, p: QPainter, pose: Pose) -> None:
        shrink = max(0.45, 1.0 - pose.lift / 140.0)
        rx, ry = R.SHADOW_RX * shrink, R.SHADOW_RY * shrink
        g = QRadialGradient(QPointF(0, 0), rx)
        g.setColorAt(0.0, C.SHADOW)
        g.setColorAt(0.7, QColor(C.SHADOW.red(), C.SHADOW.green(), C.SHADOW.blue(),
                                 int(C.SHADOW.alpha() * 0.6)))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.save()
        p.scale(1.0, ry / rx)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(0, 0), rx, rx)
        p.restore()

    def _paint_antenna(self, p: QPainter, pose: Pose) -> None:
        bx, by = R.ANTENNA_BASE
        angle = R.ANTENNA_TILT + pose.antenna
        a = math.radians(angle)
        tx = bx + R.ANTENNA_LEN * math.sin(a)
        ty = by - R.ANTENNA_LEN * math.cos(a)

        p.setPen(self._stick_pen)
        p.drawLine(QPointF(bx, by), QPointF(tx, ty))
        p.setPen(Qt.PenStyle.NoPen)

        p.save()
        p.translate(tx, ty)
        p.rotate(angle)
        w, h, o = R.ANTENNA_TIP_W, R.ANTENNA_TIP_H, 1.75
        p.setBrush(C.OUTLINE)
        p.drawRoundedRect(QRectF(-w / 2 - o, -h / 2 - 2 - o, w + 2 * o, h + 2 * o), 5 + o, 5 + o)
        p.setBrush(C.ORANGE)
        p.drawRoundedRect(QRectF(-w / 2 + o, -h / 2 - 2 + o, w - 2 * o, h - 2 * o), 5 - o, 5 - o)
        p.setBrush(self._tip_shine)
        p.drawRoundedRect(QRectF(-w / 2 + 4, -h / 2 + 1, w - 10, 4), 2, 2)
        p.restore()

    def _paint_body(self, p: QPainter, pose: Pose, world: QTransform) -> None:
        arms = [(side, _arm_transform(side, ang))
                for side, ang in ((-1, pose.arm_l), (1, pose.arm_r))]
        # 1) dark grown copies = the outline of the fused silhouette
        p.setBrush(C.OUTLINE)
        p.drawPath(_TORSO_OUT)
        for leg in _LEGS_OUT:
            p.drawPath(leg)
        for _side, local in arms:
            p.setTransform(local * world)
            p.drawPath(_ARM_OUT)
        # 2) the parts themselves, sharing one body-space gradient
        p.setTransform(world)
        p.setBrush(self._body_brush)
        for leg in _LEGS:
            p.drawPath(leg)
        p.drawPath(_TORSO)
        for side, local in arms:
            p.setTransform(local * world)
            # The gradient lives in body space; map it into arm space.
            brush = QBrush(self._body_brush)
            brush.setTransform(local.inverted()[0])
            p.setBrush(brush)
            p.drawPath(_ARM)
            p.setPen(self._crease_pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(_CREASE[side])
            p.setPen(Qt.PenStyle.NoPen)
        p.setTransform(world)

    def _paint_head(self, p: QPainter) -> None:
        p.setBrush(C.OUTLINE)
        p.drawPath(_HEAD_OUT)
        p.setBrush(self._head_brush)
        p.drawPath(_HEAD_IN)

    def _paint_ears(self, p: QPainter) -> None:
        for side in (-1, 1):
            cx = side * R.EAR_X
            p.setBrush(C.ORANGE_DARK)
            p.drawEllipse(QPointF(cx, R.EAR_CY), R.EAR_RX + 0.8, R.EAR_RY + 0.8)
            p.setBrush(C.ORANGE)
            p.drawEllipse(QPointF(cx, R.EAR_CY), R.EAR_RX - 0.8, R.EAR_RY - 0.8)
            p.setBrush(C.EAR_INNER)
            p.drawEllipse(QPointF(cx + side * 0.8, R.EAR_CY), R.EAR_RX - 5, R.EAR_RY - 7)

    def _paint_visor(self, p: QPainter) -> None:
        p.setBrush(C.VISOR)
        p.drawPath(_VISOR)

    def _paint_eyes(self, p: QPainter, pose: Pose) -> None:
        # Keep the look vector inside a unit circle so eyes never leave the visor.
        lx, ly = pose.look_x, pose.look_y
        n = math.hypot(lx, ly)
        if n > 1:
            lx, ly = lx / n, ly / n
        dx, dy = lx * R.EYE_LOOK_X, ly * R.EYE_LOOK_Y
        ry = max(1.2, R.EYE_RY * (1.0 - pose.blink))
        p.setBrush(C.EYE)
        for side in (-1, 1):
            p.drawEllipse(QPointF(side * R.EYE_X + dx, R.EYE_CY + dy), R.EYE_RX, ry)

    # ----- icons ----------------------------------------------------------
    def render_icon(self, px: int) -> QPixmap:
        """Bofrot's head and antenna, for the tray icon."""
        pm = QPixmap(px, px)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        s = px / 182.0
        p.translate(px / 2, px / 2)
        p.scale(s, s)
        p.translate(0, 138)
        pose = Pose()
        head_t = self.head_transform(pose, QTransform())
        base = p.transform()
        p.setTransform(head_t * base)
        self._paint_antenna(p, pose)
        self._paint_head(p)
        self._paint_ears(p)
        self._paint_visor(p)
        self._paint_eyes(p, pose)
        p.end()
        return pm
