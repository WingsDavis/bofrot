"""Draws Bofrot from layered vector parts.

Two passes:
  base  shadow, antenna, body group (legs + torso + arms fused into one
        silhouette), head, ear rings, visor, arms held in front of the head.
        Depends only on the body pose, so calm frames are cached as images.
  live  face (eyes + mouth), antenna glow and effects, drawn every frame.
Accessories slot into the base pass in stage 12.

The painter passed to paint() must already be translated to the point
between Bofrot's feet and scaled from design units (see rig.py) to pixels.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QTransform)

from character import faces
from character import palette as C
from character import rig as R
from character.geometry import squircle
from character.effects import Anchors, EffectLayer
from character.rig import Pose


def _torso() -> QPainterPath:
    # Pear shape: tucked under the head, flaring to round hips that run
    # straight into the legs.
    p = QPainterPath(QPointF(-36, -86))
    p.cubicTo(-45, -68, -51, -48, -47, -34)
    p.cubicTo(-41, -21, 41, -21, 47, -34)
    p.cubicTo(51, -48, 45, -68, 36, -86)
    p.cubicTo(20, -94, -20, -94, -36, -86)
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
        self._stick_pen = QPen(C.OUTLINE, R.ANTENNA_STICK, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        self._tip_shine = QColor(255, 196, 140, 170)

    # ----- transforms -------------------------------------------------
    @staticmethod
    def body_transform(pose: Pose) -> QTransform:
        squash = max(0.4, pose.squash)
        t = QTransform()
        t.rotate(pose.lean)
        t.translate(0, -pose.lift)
        if pose.lie:
            t.translate(R.LIE_DX * pose.lie, R.LIE_DROP * pose.lie)
            t.translate(0, R.LIE_PIVOT_Y)
            t.rotate(-R.LIE_ANGLE * pose.lie)
            t.translate(0, -R.LIE_PIVOT_Y)
        t.scale(pose.facing / math.sqrt(squash), squash)
        return t

    @staticmethod
    def antenna_tip(pose: Pose) -> tuple[float, float]:
        """Centre of the antenna tip, in head space."""
        bx, by = R.ANTENNA_BASE
        a = math.radians(R.ANTENNA_TILT + pose.antenna)
        return bx + (R.ANTENNA_LEN + 9) * math.sin(a), by - (R.ANTENNA_LEN + 9) * math.cos(a)

    @staticmethod
    def head_transform(pose: Pose, body: QTransform) -> QTransform:
        local = QTransform()
        local.translate(0, R.NECK_Y + pose.head_dy)
        local.rotate(pose.head_tilt)
        local.translate(0, -R.NECK_Y)
        t = local * body
        if pose.lie:
            # Lying down: let the head rest on the ground instead of on the body.
            t = t * QTransform.fromTranslate(R.LIE_HEAD_DX * pose.lie, R.LIE_HEAD_DY * pose.lie)
        return t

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
    def paint(self, p: QPainter, pose: Pose, effects: EffectLayer | None = None,
              now: float = 0.0, live: bool = True) -> None:
        """Draw Bofrot: the base pass, then (if live) the face, glow and effects."""
        self.paint_base(p, pose)
        if live:
            self.paint_live(p, pose, effects, now)

    def paint_base(self, p: QPainter, pose: Pose) -> None:
        """Everything that depends only on the body pose (cacheable)."""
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

        if any(pose.arms_front):
            self._paint_front_arms(p, pose, body_t * base)

        p.setTransform(base)

    def paint_live(self, p: QPainter, pose: Pose, effects: EffectLayer | None = None,
                   now: float = 0.0) -> None:
        """Face, antenna glow and effects, drawn over the base every frame."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        base = p.transform()
        body_t = self.body_transform(pose)
        head_t = self.head_transform(pose, body_t)
        p.setTransform(head_t * base)
        faces.paint_face(p, pose)
        if pose.glow > 0.01:
            self._paint_glow(p, pose)
        p.setTransform(base)
        if effects:
            effects.paint(p, now, Anchors(head_t, body_t))

    def _paint_shadow(self, p: QPainter, pose: Pose) -> None:
        shrink = max(0.45, 1.0 - pose.lift / 140.0)
        rx, ry = R.SHADOW_RX * shrink * (1 + 0.55 * pose.lie), R.SHADOW_RY * shrink
        g = QRadialGradient(QPointF(0, 0), rx)
        g.setColorAt(0.0, C.SHADOW)
        g.setColorAt(0.7, QColor(C.SHADOW.red(), C.SHADOW.green(), C.SHADOW.blue(),
                                 int(C.SHADOW.alpha() * 0.6)))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.save()
        p.translate(R.LIE_DX * pose.lie * 0.6, 0)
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
        w, h, o, rad = R.ANTENNA_TIP_W, R.ANTENNA_TIP_H, R.STROKE / 2, 6.5
        cy = -h / 2 + 2                       # tip sits on the end of the stick
        p.setBrush(C.OUTLINE)
        p.drawRoundedRect(QRectF(-w / 2 - o, cy - h / 2 - o, w + 2 * o, h + 2 * o), rad + o, rad + o)
        p.setBrush(C.ORANGE)
        p.drawRoundedRect(QRectF(-w / 2 + o, cy - h / 2 + o, w - 2 * o, h - 2 * o), rad - o, rad - o)
        p.setBrush(self._tip_shine)
        p.drawRoundedRect(QRectF(-w / 2 + 5, cy - h / 2 + 4, w - 13, 4.5), 2.2, 2.2)
        p.restore()

    def _paint_body(self, p: QPainter, pose: Pose, world: QTransform) -> None:
        arms = [(side, _arm_transform(side, ang))
                for i, (side, ang) in enumerate(((-1, pose.arm_l), (1, pose.arm_r)))
                if not pose.arms_front[i]]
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
        # An orange ring seen from the side: thick rim, pale centre.
        for side in (-1, 1):
            cx = side * R.EAR_X
            p.setBrush(C.ORANGE_DARK)
            p.drawEllipse(QPointF(cx, R.EAR_CY), R.EAR_RX + 1.0, R.EAR_RY + 1.0)
            p.setBrush(C.ORANGE)
            p.drawEllipse(QPointF(cx, R.EAR_CY), R.EAR_RX - 0.6, R.EAR_RY - 0.6)
            p.setBrush(C.EAR_INNER)
            p.drawEllipse(QPointF(cx + side * 1.0, R.EAR_CY), R.EAR_RX - 3.6, R.EAR_RY - 4.6)

    def _paint_visor(self, p: QPainter) -> None:
        p.setBrush(C.VISOR)
        p.drawPath(_VISOR)

    def _paint_front_arms(self, p: QPainter, pose: Pose, world: QTransform) -> None:
        """Arms raised in front of the head (hands to cheeks, scratching)."""
        for i, (side, ang) in enumerate(((-1, pose.arm_l), (1, pose.arm_r))):
            if not pose.arms_front[i]:
                continue
            local = _arm_transform(side, ang)
            p.setTransform(local * world)
            p.setBrush(C.OUTLINE)
            p.drawPath(_ARM_OUT)
            brush = QBrush(self._body_brush)
            brush.setTransform(local.inverted()[0])
            p.setBrush(brush)
            p.drawPath(_ARM)

    def _paint_glow(self, p: QPainter, pose: Pose) -> None:
        tx, ty = self.antenna_tip(pose)
        g = QRadialGradient(QPointF(tx, ty), 30)
        g.setColorAt(0.0, QColor(255, 214, 120, int(230 * pose.glow)))
        g.setColorAt(0.45, QColor(247, 145, 61, int(120 * pose.glow)))
        g.setColorAt(1.0, QColor(247, 145, 61, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(tx, ty), 30, 30)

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
        faces.paint_face(p, pose)
        p.end()
        return pm
