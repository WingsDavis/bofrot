"""Effects drawn around Bofrot: "!" sparks, "!!", "?", Zzz, stars, hearts,
anger mark, steam, sound waves, dizzy stars, sweat.

Each effect is pinned to a point on his head or body (so it follows hops
and leans) but drawn upright in world space (so Zzz rise straight up even
when he lies down). Looping effects run until the expression changes, then
fade out; one-shot effects end on their own.

The painter must be in character space (origin between the feet).
"""
from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from character import palette as C
from character.tween import ease_out_back

FADE_IN, FADE_OUT = 0.12, 0.25


class Anchors:
    """Maps points in head or body space to upright world positions."""

    def __init__(self, head_t: QTransform, body_t: QTransform) -> None:
        self._head, self._body = head_t, body_t

    def head(self, x: float, y: float) -> QPointF:
        return self._head.map(QPointF(x, y))

    def body(self, x: float, y: float) -> QPointF:
        return self._body.map(QPointF(x, y))


# ----- shapes ----------------------------------------------------------------

def z_path(s: float) -> QPainterPath:
    """A "Z" centred on (0, 0), to be stroked (no font needed)."""
    p = QPainterPath(QPointF(-s / 2, -s / 2))
    p.lineTo(s / 2, -s / 2)
    p.lineTo(-s / 2, s / 2)
    p.lineTo(s / 2, s / 2)
    return p


def question_path(s: float) -> QPainterPath:
    """The hook of a "?" centred on (0, 0), to be stroked; add the dot separately."""
    p = QPainterPath(QPointF(-0.3 * s, -0.22 * s))
    p.cubicTo(-0.3 * s, -0.58 * s, 0.32 * s, -0.58 * s, 0.32 * s, -0.24 * s)
    p.cubicTo(0.32 * s, -0.02 * s, 0.0, 0.0, 0.0, 0.2 * s)
    return p


def star_path(r_out: float, r_in: float, points: int = 5) -> QPainterPath:
    path = QPainterPath()
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / points
        pt = QPointF(r * math.cos(a), r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def heart_path(s: float) -> QPainterPath:
    p = QPainterPath(QPointF(0, s * 0.95))
    p.cubicTo(-s * 1.4, -s * 0.1, -s * 0.7, -s * 1.15, 0, -s * 0.45)
    p.cubicTo(s * 0.7, -s * 1.15, s * 1.4, -s * 0.1, 0, s * 0.95)
    return p


_STAR = star_path(13, 5.6)
_SPARKLE = star_path(16, 3.6, 4)
_HEART = heart_path(14)
_QUESTION = question_path(46)


def _pen(color: QColor, width: float) -> QPen:
    return QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


# ----- effect base -----------------------------------------------------------

class Effect:
    loop = True          # runs until released
    lifetime = 1.0       # seconds, for one-shots
    fps = 30             # frame rate the effect needs to look smooth

    def __init__(self, start: float) -> None:
        self.start = start
        self.released_at: float | None = None

    def release(self, now: float) -> None:
        if self.released_at is None:
            self.released_at = now

    def end_time(self) -> float | None:
        if self.released_at is not None:
            return self.released_at + FADE_OUT
        if not self.loop:
            return self.start + self.lifetime
        return None

    def done(self, now: float) -> bool:
        end = self.end_time()
        return end is not None and now >= end

    def alpha(self, now: float) -> float:
        a = min(1.0, (now - self.start) / FADE_IN)
        end = self.end_time()
        if end is not None:
            a = min(a, max(0.0, (end - now) / FADE_OUT))
        return max(0.0, a)

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        raise NotImplementedError


# ----- effects ---------------------------------------------------------------

class Sparks(Effect):
    """Orange attention marks above his head (the reference's "\\ | /")."""
    loop = False
    lifetime = 1.1

    def __init__(self, start: float, loop: bool = False) -> None:
        super().__init__(start)
        self.loop = loop

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        period = 1.4
        u = (t % period) / 0.3 if self.loop else t / 0.3
        grow = ease_out_back(min(1.0, u))
        pt = at.head(-60, -190)
        p.setPen(_pen(C.ORANGE, 6.5))
        for ang in (-158, -120, -84):
            a = math.radians(ang)
            r0, r1 = 9, 9 + 21 * grow
            p.drawLine(QPointF(pt.x() + r0 * math.cos(a), pt.y() + r0 * math.sin(a)),
                       QPointF(pt.x() + r1 * math.cos(a), pt.y() + r1 * math.sin(a)))


class Exclaim(Effect):
    """"!!" popping up beside his head (surprised)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(-78, -192)
        pop = ease_out_back(min(1.0, t / 0.25))
        bob = math.sin(t * 7) * 1.5
        p.save()
        p.translate(pt.x(), pt.y() + bob)
        p.rotate(-14)
        p.scale(pop, pop)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.ORANGE)
        for x in (-11, 11):
            p.drawRoundedRect(QRectF(x - 5, -28, 10, 30), 5, 5)
            p.drawEllipse(QPointF(x, 12), 5.2, 5.2)
        p.restore()


class Question(Effect):
    """An orange "?" bobbing by his head (confused)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(-86, -178)
        pop = ease_out_back(min(1.0, t / 0.3))
        p.save()
        p.translate(pt.x(), pt.y() + math.sin(t * 3) * 2.5)
        p.rotate(-10 + math.sin(t * 2.2) * 8)
        p.scale(pop, pop)
        p.setPen(_pen(C.ORANGE, 8.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(_QUESTION)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.ORANGE)
        p.drawEllipse(QPointF(0, 20), 5, 5)
        p.setPen(_pen(C.ORANGE, 3.5))
        p.drawLine(QPointF(-24, 4), QPointF(-32, 7))
        p.drawLine(QPointF(-22, 16), QPointF(-29, 22))
        p.restore()


class Zzz(Effect):
    """Three Zs drifting up and fading (sleeping). Slow, so a low frame rate."""
    fps = 15

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        origin = at.head(40, -190)
        p.setBrush(Qt.BrushStyle.NoBrush)
        base_alpha = p.opacity()
        for i in range(3):
            u = (t / 3.0 + i / 3.0) % 1.0
            size = 14 + 16 * u
            x = origin.x() + 34 * u + math.sin(u * 6) * 4
            y = origin.y() - 70 * u
            p.setOpacity(base_alpha * math.sin(math.pi * u))
            p.save()
            p.translate(x, y)
            p.rotate(-8)
            p.setPen(_pen(C.ORANGE, size * 0.24))
            p.drawPath(z_path(size))
            p.restore()
        p.setOpacity(base_alpha)


class Stars(Effect):
    """Yellow stars twinkling all around him (celebrating)."""
    SPOTS = ((-98, -205, 1.0), (102, -215, 0.8), (-112, -110, 0.7), (115, -120, 0.9),
             (-88, -40, 0.6), (96, -48, 0.75))

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for i, (x, y, s) in enumerate(self.SPOTS):
            pt = at.body(x, y)
            pop = ease_out_back(min(1.0, max(0.0, (t - i * 0.06) / 0.3)))
            tw = 0.75 + 0.25 * math.sin(t * 6 + i * 1.7)
            p.save()
            p.translate(pt)
            p.rotate(t * 40 * (1 if i % 2 else -1))
            p.scale(s * tw * pop, s * tw * pop)
            p.setBrush(C.YELLOW)
            p.drawPath(_STAR)
            p.restore()
        p.setBrush(C.YELLOW)
        for i, (x, y) in enumerate(((-70, -230), (80, -95), (-120, -160))):
            pt = at.body(x, y)
            p.drawEllipse(pt, 3.5 + math.sin(t * 5 + i), 3.5 + math.sin(t * 5 + i))


class Sparkle(Effect):
    """A single four-point twinkle by his head (smug)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(92, -170)
        flash = 0.7 + 0.3 * math.sin(t * 4) + 0.5 * max(0.0, math.sin(t * 1.3)) ** 12
        p.save()
        p.translate(pt)
        p.rotate(t * 25)
        p.scale(flash, flash)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.YELLOW)
        p.drawPath(_SPARKLE)
        p.restore()


class Hearts(Effect):
    """Hearts floating up from beside his head (love)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        origin = at.head(70, -168)
        base_alpha = p.opacity()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.HEART)
        for i in range(2):
            u = (t / 2.2 + i / 2.0) % 1.0
            s = 0.6 + 0.6 * ease_out_back(min(1.0, u * 4))
            p.setOpacity(base_alpha * min(1.0, (1 - u) * 2.5))
            p.save()
            p.translate(origin.x() + math.sin(u * 7 + i) * 8 + 10 * u, origin.y() - 60 * u)
            p.scale(s, s)
            p.drawPath(_HEART)
            p.restore()
        p.setOpacity(base_alpha)


class Anger(Effect):
    """The pulsing cross-shaped anger mark (angry)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(70, -186)
        pulse = 1.0 + 0.16 * abs(math.sin(t * 6))
        p.save()
        p.translate(pt)
        p.scale(pulse, pulse)
        p.setPen(_pen(C.ANGER, 5.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(4):
            p.save()
            p.rotate(90 * k)
            path = QPainterPath(QPointF(4.5, 17))
            path.quadTo(4.5, 4.5, 17, 4.5)
            p.drawPath(path)
            p.restore()
        p.restore()


class Steam(Effect):
    """Puffs of steam escaping on alternate sides of his head (angry)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        base_alpha = p.opacity()
        for i in range(2):
            u = (t / 1.3 + i * 0.5) % 1.0
            side = -1 if i == 0 else 1
            pt = at.head(side * (72 + 24 * u), -175 - 30 * u)
            s = 0.8 + 1.0 * u
            p.setOpacity(base_alpha * math.sin(math.pi * u))
            p.save()
            p.translate(pt)
            p.scale(s, s)
            puffs = ((0, 0, 9), (-8, 3, 7), (8, 3, 7), (0, -7, 7))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C.STEAM_EDGE)
            for x, y, r in puffs:
                p.drawEllipse(QPointF(x, y), r + 1.6, r + 1.6)
            p.setBrush(C.STEAM)
            for x, y, r in puffs:
                p.drawEllipse(QPointF(x, y), r, r)
            p.restore()
        p.setOpacity(base_alpha)


class SoundWave(Effect):
    """Arcs pulsing out from the antenna tip (listening)."""

    def __init__(self, start: float, tip: Callable[[], tuple[float, float]]) -> None:
        super().__init__(start)
        self._tip = tip

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        tx, ty = self._tip()
        pt = at.head(tx, ty)
        base_alpha = p.opacity()
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(3):
            u = (t / 1.1 + i / 3.0) % 1.0
            r = 18 + 22 * u
            p.setOpacity(base_alpha * (1 - u))
            p.setPen(_pen(C.ORANGE, 3.2))
            # Qt arc angles are in 1/16 degree, 0 = 3 o'clock, counter-clockwise:
            # one 70-degree arc to the right of the tip and one to the left.
            for start in (-35, 145):
                p.drawArc(QRectF(pt.x() - r, pt.y() - r, 2 * r, 2 * r), start * 16, 70 * 16)
        p.setOpacity(base_alpha)


class OrbitStars(Effect):
    """Little stars circling his head (dizzy)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.YELLOW)
        for i in range(3):
            a = t * 3.2 + i * 2 * math.pi / 3
            pt = at.head(68 * math.cos(a), -200 + 14 * math.sin(a))
            s = 0.55 + 0.15 * math.sin(a)
            p.save()
            p.translate(pt)
            p.rotate(t * 120)
            p.scale(s, s)
            p.drawPath(_STAR)
            p.restore()


class Sweat(Effect):
    """A sweat drop sliding down the side of his head (hot, tired)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        u = (t / 1.6) % 1.0
        pt = at.head(-74, -178 + 26 * u)
        base_alpha = p.opacity()
        p.setOpacity(base_alpha * min(1.0, (1 - u) * 3))
        drop = QPainterPath(QPointF(0, -10))
        drop.cubicTo(4, -3, 7, 1, 7, 4)
        drop.cubicTo(7, 8, 3.5, 10, 0, 10)
        drop.cubicTo(-3.5, 10, -7, 8, -7, 4)
        drop.cubicTo(-7, 1, -4, -3, 0, -10)
        p.save()
        p.translate(pt)
        p.scale(1.4, 1.4)
        p.setPen(_pen(QColor("#3E8DC2"), 1.6))
        p.setBrush(C.SWEAT)
        p.drawPath(drop)
        p.restore()
        p.setOpacity(base_alpha)


# ----- layer -----------------------------------------------------------------

class EffectLayer:
    def __init__(self, antenna_tip: Callable[[], tuple[float, float]]) -> None:
        self._effects: list[Effect] = []
        self._factories: dict[str, Callable[[float], Effect]] = {
            "sparks": lambda now: Sparks(now),
            "sparks_loop": lambda now: Sparks(now, loop=True),
            "exclaim": Exclaim,
            "question": Question,
            "zzz": Zzz,
            "stars": Stars,
            "sparkle": Sparkle,
            "hearts": Hearts,
            "anger": Anger,
            "steam": Steam,
            "soundwave": lambda now: SoundWave(now, antenna_tip),
            "orbit_stars": OrbitStars,
            "sweat": Sweat,
        }

    def set(self, names: tuple[str, ...], now: float) -> None:
        """Replace the looping effects with these (one-shots finish on their own)."""
        for e in self._effects:
            if e.loop:
                e.release(now)
        for name in names:
            self._effects.append(self._factories[name](now))

    def add(self, name: str, now: float) -> None:
        self._effects.append(self._factories[name](now))

    def update(self, now: float) -> None:
        self._effects = [e for e in self._effects if not e.done(now)]

    def fps(self) -> int:
        return max((e.fps for e in self._effects), default=0)

    def __bool__(self) -> bool:
        return bool(self._effects)

    def paint(self, p: QPainter, now: float, at: Anchors) -> None:
        base_alpha = p.opacity()
        for e in self._effects:
            a = e.alpha(now)
            if a <= 0:
                continue
            p.setOpacity(base_alpha * a)
            e.paint(p, now - e.start, at)
        p.setOpacity(base_alpha)
        p.setPen(Qt.PenStyle.NoPen)
