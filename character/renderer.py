"""Draws Bofrot from the reference artwork, cut out into layers.

Two kinds of pose:
  puppet  the neutral pose split into body, head and antenna layers. The
          head tilts and bobs around the neck, the antenna swings on its
          spring, and the eyes and mouth are drawn in code on the visor, so
          he can look around, blink and change expression.
  sprite  a whole pose from the sheet (sleeping, waving, angry, ...) drawn
          exactly as the artist drew it, face included.
Both squash, stretch, hop and lean as a whole.

Two passes:
  base  shadow and the artwork; depends only on the body pose, so calm
        frames are cached as images by the window.
  live  face, antenna glow and effects, drawn every frame.

The painter passed to paint() must already be translated to the point
between Bofrot's feet and scaled from design units (see rig.py) to pixels.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBitmap, QBrush, QColor, QImage, QPainter, QPainterPath,
                           QPixmap, QRadialGradient, QRegion, QTransform)

from character import faces
from character import palette as C
from character import rig as R
from character import sprites as S
from character.effects import Anchors, EffectLayer
from character.rig import Pose


class _Art:
    """One cut-out image placed in design units, pre-scaled for crisp drawing."""

    def __init__(self, file: str, sprite: str, recolor=None) -> None:
        self.image = QImage(file)
        if recolor is not None:                       # v2: a friend in another colour
            self.image = recolor(self.image)
        k = S.scale_of(sprite)
        fx, fy = S.META[sprite]["feet"]
        self.rect = QRectF(-fx * k, -fy * k, self.image.width() * k, self.image.height() * k)
        self._k = k
        self._scaled: dict[float, QImage] = {}
        self._outline: QPainterPath | None = None

    def draw(self, p: QPainter, device_scale: float) -> None:
        # Downscaling a big image on every draw is blurry and slow: keep a copy
        # already at the on-screen size and draw that almost 1:1.
        key = round(device_scale, 3)
        img = self._scaled.get(key)
        if img is None:
            if len(self._scaled) >= 3:
                self._scaled.clear()
            img = self.image.scaled(max(1, round(self.rect.width() * device_scale)),
                                    max(1, round(self.rect.height() * device_scale)),
                                    Qt.AspectRatioMode.IgnoreAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
            self._scaled[key] = img
        p.drawImage(self.rect, img)

    def outline(self) -> QPainterPath:
        """The opaque area, in design units (for click hit-testing)."""
        if self._outline is None:
            mask = self.image.createAlphaMask(Qt.ImageConversionFlag.ThresholdAlphaDither)
            path = QPainterPath()
            path.addRegion(QRegion(QBitmap.fromImage(mask)))
            t = QTransform()
            t.translate(self.rect.x(), self.rect.y())
            t.scale(self._k, self._k)
            self._outline = t.map(path)
            self._outline.setFillRule(Qt.FillRule.WindingFill)
        return self._outline


def _device_scale(p: QPainter) -> float:
    """Device pixels per design unit for the painter's current transform."""
    t = p.transform()
    dpr = p.device().devicePixelRatioF() if p.device() else 1.0
    return math.sqrt(abs(t.determinant())) * dpr


class BofrotRenderer:
    def __init__(self, recolor=None) -> None:
        self._recolor = recolor
        self._layers = {name: _Art(S.path(f"puppet_{name}"), "neutral", recolor)
                        for name in ("body", "head", "antenna")}
        self._sprites: dict[str, _Art] = {}

    def sprite(self, name: str) -> _Art:
        """A sticker pose or clip frame, loaded on first use."""
        art = self._sprites.get(name)
        if art is None:
            art = self._sprites[name] = _Art(S.path(name), name, self._recolor)
        return art

    def preload(self) -> None:
        """Load every clip frame up front so playback never stalls on a file read."""
        for clip in S.CLIPS.values():
            for name in clip["frames"]:
                self.sprite(name)

    # ----- transforms -------------------------------------------------
    @staticmethod
    def body_transform(pose: Pose) -> QTransform:
        squash = max(0.4, pose.squash)
        t = QTransform()
        # A clip frame's head can't tilt on its own: tilt the whole body a bit instead.
        t.rotate(pose.lean + (0.45 * pose.head_tilt if pose.frame and not pose.sprite else 0.0))
        t.translate(0, -pose.lift)
        t.scale(pose.grow, pose.grow)
        t.scale(pose.facing / math.sqrt(squash) * (1 - 0.14 * pose.turn), squash)
        return t

    @staticmethod
    def head_transform(pose: Pose, body: QTransform) -> QTransform:
        """Head space -> design space. For a sheet pose, head space follows its visor."""
        local = QTransform()
        art = pose.sprite or pose.frame
        if art:
            m = S.META[art]
            vx, vy = S.to_design(art, m["visor"]["cx"], m["visor"]["cy"])
            r = m["visor"]["hw"] * S.scale_of(art) / R.VISOR_RX
            local.translate(vx, vy)
            local.scale(r, r)
            local.translate(-R.VISOR_C[0], -R.VISOR_C[1])
            if pose.turn and not pose.sprite:
                local.translate(16 * pose.turn, 0)        # sulking: eyes off to the side
        else:
            nx, ny = R.NECK
            local.translate(nx, ny + pose.head_dy)
            local.rotate(pose.head_tilt)
            if pose.turn:
                # Turned away: the visor slides toward the side he faces and narrows.
                local.translate(16 * pose.turn, 0)
                local.scale(1 - 0.2 * pose.turn, 1)
            local.translate(-nx, -ny)
        return local * body

    @staticmethod
    def antenna_transform(pose: Pose) -> QTransform:
        """Antenna space -> head space: a swing around the base."""
        bx, by = R.ANTENNA_BASE
        t = QTransform()
        t.translate(bx, by)
        t.rotate(pose.antenna)
        t.translate(-bx, -by)
        return t

    @classmethod
    def antenna_tip(cls, pose: Pose) -> tuple[float, float]:
        """Centre of the antenna tip, in head space."""
        pt = cls.antenna_transform(pose).map(QPointF(*R.ANTENNA_TIP))
        return pt.x(), pt.y()

    # ----- hit testing --------------------------------------------------
    def silhouette(self, pose: Pose) -> QPainterPath:
        """Bofrot's outline in design units, for click hit-testing (not per frame)."""
        body_t = self.body_transform(pose)
        if pose.sprite:
            return body_t.map(self.sprite(pose.sprite).outline())
        if pose.frame:
            # Hit-test against the clip's first frame: close enough, and cached.
            first = S.CLIPS["idle"]["frames"][0] if "idle" in S.CLIPS else pose.frame
            return body_t.map(self.sprite(first).outline())
        head_t = self.head_transform(pose, body_t)
        path = body_t.map(self._layers["body"].outline())
        path.addPath(head_t.map(self._layers["head"].outline()))
        path.addPath((self.antenna_transform(pose) * head_t).map(self._layers["antenna"].outline()))
        path.setFillRule(Qt.FillRule.WindingFill)
        return path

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
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setPen(Qt.PenStyle.NoPen)
        base = p.transform()
        ds = _device_scale(p)
        body_t = self.body_transform(pose)

        self._paint_shadow(p, pose)

        p.setTransform(body_t * base)
        if pose.sprite:
            self.sprite(pose.sprite).draw(p, ds)
        elif pose.frame:
            self.sprite(pose.frame).draw(p, ds)
        else:
            self._layers["body"].draw(p, ds)
            head_t = self.head_transform(pose, body_t)
            p.setTransform(self.antenna_transform(pose) * head_t * base)
            self._layers["antenna"].draw(p, ds)
            p.setTransform(head_t * base)
            self._layers["head"].draw(p, ds)
        p.setTransform(base)

    def paint_live(self, p: QPainter, pose: Pose, effects: EffectLayer | None = None,
                   now: float = 0.0) -> None:
        """Face, antenna glow and effects, drawn over the base every frame."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        base = p.transform()
        body_t = self.body_transform(pose)
        head_t = self.head_transform(pose, body_t)
        if not pose.sprite or S.META[pose.sprite].get("faceless"):
            p.setTransform(head_t * base)
            faces.paint_face(p, pose)
            if not pose.sprite and pose.glow > 0.01:
                self._paint_glow(p, pose)
        p.setTransform(base)
        if effects:
            effects.paint(p, now, Anchors(head_t, body_t))

    def _paint_shadow(self, p: QPainter, pose: Pose) -> None:
        art = self.sprite(pose.sprite) if pose.sprite else self._layers["body"]
        width = art.rect.width() if pose.sprite else 165.0
        shrink = max(0.45, 1.0 - pose.lift / 140.0) * pose.grow
        rx, ry = width * 0.4 * shrink, R.SHADOW_RY * shrink
        cx = art.rect.center().x() * pose.facing if pose.sprite else 0.0
        g = QRadialGradient(QPointF(0, 0), rx)
        g.setColorAt(0.0, C.SHADOW)
        g.setColorAt(0.7, QColor(C.SHADOW.red(), C.SHADOW.green(), C.SHADOW.blue(),
                                 int(C.SHADOW.alpha() * 0.6)))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.save()
        p.translate(cx, 0)
        p.scale(1.0, ry / rx)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(0, 0), rx, rx)
        p.restore()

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
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setPen(Qt.PenStyle.NoPen)
        head = self._layers["head"].outline().boundingRect().united(
            self._layers["antenna"].outline().boundingRect())
        s = px / max(head.width(), head.height())
        p.translate(px / 2, px / 2)
        p.scale(s, s)
        p.translate(-head.center().x(), -head.center().y())
        ds = _device_scale(p)
        pose = Pose()
        self._layers["antenna"].draw(p, ds)
        self._layers["head"].draw(p, ds)
        faces.paint_face(p, pose)
        p.end()
        return pm
