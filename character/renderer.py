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
from character.geometry import capsule, superellipse
from character.rig import Pose


def _torso() -> QPainterPath:
    p = QPainterPath(QPointF(-28, -82))
    p.cubicTo(-36, -60, -42, -36, -34, -22)
    p.cubicTo(-26, -12, 26, -12, 34, -22)
    p.cubicTo(42, -36, 36, -60, 28, -82)
    p.cubicTo(15, -90, -15, -90, -28, -82)
    p.closeSubpath()
    return p


def _arm(side: int, raise_deg: float) -> QPainterPath:
    """side -1 = left, +1 = right. Positive raise_deg lifts the hand outward."""
    sx, sy = side * R.SHOULDER_X, R.SHOULDER_Y
    path = capsule(sx, sy, side * R.HAND_X, R.HAND_Y, R.ARM_R)
    t = QTransform()
    t.translate(sx, sy)
    t.rotate(-raise_deg * side)
    t.translate(-sx, -sy)
    return t.map(path)


def _leg(side: int, dy: float = 0.0) -> QPainterPath:
    p = QPainterPath()
    x = side * R.LEG_X - R.LEG_W / 2
    p.addRoundedRect(QRectF(x, R.LEG_TOP + dy, R.LEG_W, R.LEG_BOTTOM - R.LEG_TOP),
                     R.LEG_W / 2, R.LEG_W / 2.2)
    return p


# Static shapes are built once; only transforms change per frame.
_TORSO = _torso()
_HEAD = superellipse(0, R.HEAD_CY, R.HEAD_RX, R.HEAD_RY, R.HEAD_N)
_VISOR = superellipse(0, R.VISOR_CY, R.VISOR_RX, R.VISOR_RY, R.VISOR_N)


class BofrotRenderer:
    def __init__(self) -> None:
        self._outline = QPen(C.OUTLINE, R.STROKE, Qt.PenStyle.SolidLine,
                             Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        self._crease = QPen(C.OUTLINE, R.STROKE * 0.7, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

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

    def _body_parts(self, pose: Pose) -> tuple[QPainterPath, QPainterPath, QPainterPath]:
        arms = _arm(-1, pose.arm_l).united(_arm(1, pose.arm_r))
        legs = _leg(-1).united(_leg(1))
        return legs, _TORSO, arms

    # ----- hit testing --------------------------------------------------
    def silhouette(self, pose: Pose) -> QPainterPath:
        """Bofrot's outline in design units, for click hit-testing."""
        body_t = self.body_transform(pose)
        legs, torso, arms = self._body_parts(pose)
        body = body_t.map(legs.united(torso).united(arms))
        head = self.head_transform(pose, body_t).map(_HEAD)
        return body.united(head)

    # ----- painting -----------------------------------------------------
    def paint(self, p: QPainter, pose: Pose) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        base = p.transform()
        body_t = self.body_transform(pose)
        head_t = self.head_transform(pose, body_t)

        self._paint_shadow(p, pose)

        p.setTransform(head_t * base)
        self._paint_antenna(p, pose)

        p.setTransform(body_t * base)
        self._paint_body(p, pose)

        p.setTransform(head_t * base)
        self._paint_head(p)
        self._paint_ears(p)
        self._paint_visor(p)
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
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(0, 0), rx, rx)
        p.restore()

    def _paint_antenna(self, p: QPainter, pose: Pose) -> None:
        bx, by = R.ANTENNA_BASE
        angle = R.ANTENNA_TILT + pose.antenna
        a = math.radians(angle)
        tx = bx + R.ANTENNA_LEN * math.sin(a)
        ty = by - R.ANTENNA_LEN * math.cos(a)

        p.setPen(QPen(C.OUTLINE, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(bx, by), QPointF(tx, ty))

        p.save()
        p.translate(tx, ty)
        p.rotate(angle)
        w, h = R.ANTENNA_TIP_W, R.ANTENNA_TIP_H
        p.setPen(QPen(C.OUTLINE, 3.5, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(C.ORANGE)
        p.drawRoundedRect(QRectF(-w / 2, -h / 2 - 2, w, h), 5, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 196, 140, 170))
        p.drawRoundedRect(QRectF(-w / 2 + 4, -h / 2 + 1, w - 10, 4), 2, 2)
        p.restore()

    def _body_brush(self) -> QBrush:
        g = QRadialGradient(QPointF(-14, -66), 62)
        g.setColorAt(0.0, C.BODY_HIGHLIGHT)
        g.setColorAt(0.55, C.BODY)
        g.setColorAt(1.0, C.BODY_SHADE)
        return QBrush(g)

    def _paint_body(self, p: QPainter, pose: Pose) -> None:
        legs, torso, arms = self._body_parts(pose)
        whole = legs.united(torso).united(arms)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._body_brush())
        p.drawPath(whole)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(self._outline)
        p.drawPath(whole)
        # Where the arms overlap the torso, show their edge as a crease.
        p.save()
        p.setClipPath(torso)
        p.setPen(self._crease)
        p.drawPath(arms)
        p.restore()

    def _paint_head(self, p: QPainter) -> None:
        g = QRadialGradient(QPointF(-22, R.HEAD_CY - 26), 92)
        g.setColorAt(0.0, C.BODY_HIGHLIGHT)
        g.setColorAt(0.6, C.BODY)
        g.setColorAt(1.0, C.BODY_SHADE)
        p.setBrush(QBrush(g))
        p.setPen(self._outline)
        p.drawPath(_HEAD)

    def _paint_ears(self, p: QPainter) -> None:
        for side in (-1, 1):
            cx = side * R.EAR_X
            p.setPen(QPen(C.ORANGE_DARK, 1.6))
            p.setBrush(C.ORANGE)
            p.drawEllipse(QPointF(cx, R.EAR_CY), R.EAR_RX, R.EAR_RY)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C.EAR_INNER)
            p.drawEllipse(QPointF(cx + side * 0.8, R.EAR_CY), R.EAR_RX - 5, R.EAR_RY - 7)

    def _paint_visor(self, p: QPainter) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.VISOR)
        p.drawPath(_VISOR)

    def _paint_eyes(self, p: QPainter, pose: Pose) -> None:
        dx = max(-1.0, min(1.0, pose.look_x)) * R.EYE_LOOK_X
        dy = max(-1.0, min(1.0, pose.look_y)) * R.EYE_LOOK_Y
        ry = max(1.2, R.EYE_RY * (1.0 - pose.blink))
        p.save()
        p.setClipPath(_VISOR)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.EYE)
        for side in (-1, 1):
            p.drawEllipse(QPointF(side * R.EYE_X + dx, R.EYE_CY + dy), R.EYE_RX, ry)
        p.restore()

    # ----- icons ----------------------------------------------------------
    def render_icon(self, px: int) -> QPixmap:
        """Bofrot's head and antenna, for the tray icon."""
        pm = QPixmap(px, px)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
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
