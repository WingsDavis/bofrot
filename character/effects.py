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
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QTransform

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
    fps = 15                      # slow drip: shown for long stretches (low battery), keep it cheap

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


# ----- stage 10: moods and idle antics -------------------------------------------

def fly_point(t: float) -> tuple[float, float]:
    """Where the fly is (head space) t seconds into a chase: loops and zigzags round his head."""
    return (-10 + 92 * math.sin(1.35 * t) + 7 * math.sin(13 * t),
            -170 + 42 * math.sin(2.3 * t + 0.6) + 6 * math.sin(19 * t + 1))


class Grumble(Effect):
    """A small grey storm cloud with a scribble in it (sulking)."""
    fps = 12

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(-30, -222)
        p.save()
        p.translate(pt.x() + math.sin(t * 0.9) * 3, pt.y() + math.sin(t * 1.4) * 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#8E8780"))
        for x, y, r in ((0, 0, 13), (-14, 4, 10), (14, 4, 10), (-6, -8, 9), (8, -7, 9)):
            p.drawEllipse(QPointF(x, y), r, r)
        scribble = QPainterPath(QPointF(-12, 3))
        for i in range(6):
            scribble.lineTo(-12 + 4.5 * (i + 1), 3 + (-6 if i % 2 == 0 else 2))
        p.setPen(_pen(QColor("#3B3632"), 2.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(scribble)
        p.restore()


class Juggle(Effect):
    """Three sparks juggled over his head."""
    loop = False
    lifetime = 3.6

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            c = t / 0.95 + i / 3
            u = c % 1.0
            left_to_right = int(c) % 2 == 0
            x = -52 + 96 * (u if left_to_right else 1 - u)
            y = -150 - 95 * 4 * u * (1 - u)
            pt = at.head(x - 8, y)
            p.save()
            p.translate(pt)
            p.rotate(t * 300 + i * 40)
            p.setBrush(C.YELLOW if i != 1 else C.ORANGE)
            p.scale(0.5, 0.5)
            p.drawPath(_SPARKLE)
            p.restore()


class Sneeze(Effect):
    """A puff and spray shooting out in front of him, with "ACHOO!"."""
    loop = False
    lifetime = 1.0

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        u = min(1.0, t / 0.35)
        origin = at.head(62, -112)
        p.save()
        p.translate(origin)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.STEAM_EDGE)
        for i, (dx, dy, r) in enumerate(((10, 0, 9), (26, -8, 7), (24, 9, 6), (40, 1, 5))):
            k = ease_out_back(u)
            p.drawEllipse(QPointF(dx * k * 1.6, dy * k * 1.6), r * k + 1.4, r * k + 1.4)
        p.setBrush(C.STEAM)
        for i, (dx, dy, r) in enumerate(((10, 0, 9), (26, -8, 7), (24, 9, 6), (40, 1, 5))):
            k = ease_out_back(u)
            p.drawEllipse(QPointF(dx * k * 1.6, dy * k * 1.6), r * k, r * k)
        p.setBrush(C.SWEAT)
        for ang in (-30, -10, 12, 30):
            a = math.radians(ang)
            d = 30 + 60 * u
            p.drawEllipse(QPointF(d * math.cos(a), d * math.sin(a)), 3, 3)
        p.restore()
        txt = at.head(20, -205)
        p.save()
        p.translate(txt)
        pop = ease_out_back(min(1.0, t / 0.2))
        p.scale(pop, pop)
        f = p.font()
        f.setPixelSize(30)
        f.setBold(True)
        p.setFont(f)
        p.setPen(_pen(C.ORANGE, 1))
        p.drawText(QRectF(-80, -20, 160, 40), Qt.AlignmentFlag.AlignCenter, "ACHOO!")
        p.restore()


class Fly(Effect):
    """A little fly buzzing round his head (he chases it with his eyes)."""
    loop = False
    lifetime = 4.6
    fps = 30

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        x, y = fly_point(t)
        pt = at.head(x, y)
        flap = abs(math.sin(t * 60))
        p.save()
        p.translate(pt)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(200, 225, 255, 170))
        p.drawEllipse(QPointF(-4, -5 - 2 * flap), 5, 3 + 2 * flap)
        p.drawEllipse(QPointF(4, -5 - 2 * flap), 5, 3 + 2 * flap)
        p.setBrush(QColor("#2B2622"))
        p.drawEllipse(QPointF(0, 0), 5, 4)
        p.restore()


class Tap(Effect):
    """Little impact ticks by his visor: tap, tap, tap."""
    loop = False
    lifetime = 1.3

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        for i, when in enumerate((0.0, 0.38, 0.76)):
            u = (t - when) / 0.3
            if not 0 <= u <= 1:
                continue
            pt = at.head(58 + 3 * i, -150 + 5 * i)
            base = p.opacity()
            p.setOpacity(base * (1 - u))
            p.setPen(_pen(C.ORANGE, 3.5))
            for ang in (-50, 0, 50):
                a = math.radians(ang)
                r0, r1 = 8 + 6 * u, 16 + 10 * u
                p.drawLine(QPointF(pt.x() + r0 * math.cos(a), pt.y() + r0 * math.sin(a)),
                           QPointF(pt.x() + r1 * math.cos(a), pt.y() + r1 * math.sin(a)))
            p.setOpacity(base)


class Fan(Effect):
    """A little paper fan flapping beside his head (too hot)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.head(88, -120)
        p.save()
        p.translate(pt)
        p.rotate(-35 + 28 * math.sin(t * 14))
        # handle
        p.setPen(_pen(C.OUTLINE, 3.0))
        p.drawLine(QPointF(0, 0), QPointF(0, 16))
        # pleated fan: a wedge of alternating stripes
        for i in range(7):
            a0 = math.radians(-150 + i * 20)
            a1 = math.radians(-150 + (i + 1) * 20)
            wedge = QPainterPath(QPointF(0, 0))
            wedge.lineTo(30 * math.cos(a0), 30 * math.sin(a0))
            wedge.lineTo(30 * math.cos(a1), 30 * math.sin(a1))
            wedge.closeSubpath()
            p.setPen(_pen(C.OUTLINE, 1.4))
            p.setBrush(C.ORANGE if i % 2 == 0 else C.YELLOW)
            p.drawPath(wedge)
        p.restore()
        # little breeze lines toward his face
        base = p.opacity()
        for i in range(2):
            u = (t * 1.8 + i * 0.5) % 1.0
            q = at.head(60 - 30 * u, -150 + 18 * i)
            p.setOpacity(base * math.sin(math.pi * u) * 0.8)
            p.setPen(_pen(C.STEAM_EDGE, 2.2))
            p.drawLine(QPointF(q.x() - 7, q.y()), QPointF(q.x() + 7, q.y()))
        p.setOpacity(base)


# ----- layer -----------------------------------------------------------------

class Notes(Effect):
    """Music notes bobbing up around him (v2 chaos: dancing to nothing)."""
    SPOTS = ((-95, -150, 0.0, 1), (100, -175, 0.33, -1), (-60, -235, 0.66, 1))

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        base_alpha = p.opacity()
        for i, (x, y, offset, lean) in enumerate(self.SPOTS):
            u = (t / 1.6 + offset) % 1.0
            pt = at.body(x + 10 * math.sin(u * 5 + i), y - 45 * u)
            p.setOpacity(base_alpha * math.sin(math.pi * u))
            p.save()
            p.translate(pt)
            p.rotate(12 * lean * math.sin(t * 4 + i))
            color = (C.ORANGE, C.YELLOW_DARK, C.HEART)[i % 3]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.save()
            p.rotate(-20)
            p.drawEllipse(QPointF(0, 0), 8, 6)                 # note head
            p.restore()
            p.setPen(_pen(color, 3.2))
            p.drawLine(QPointF(6.5, -2), QPointF(6.5, -30))   # stem
            p.drawLine(QPointF(6.5, -30), QPointF(17, -21))   # flag
            p.restore()
        p.setOpacity(base_alpha)


class Crumbs(Effect):
    """Little golden crumbs tumbling from his mouth (v2: eating a bofrot)."""
    loop = False
    lifetime = 1.8

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        from character import rig as R
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(9):
            born = (i % 5) * 0.28
            u = t - born
            if u < 0 or u > 0.9:
                continue
            side = (-1 if i % 2 else 1) * (6 + (i * 7) % 15)
            pt = at.head(R.FACE_X + side * u * 2.2, R.MOUTH_Y + 6 + 220 * u * u)
            p.setBrush((C.YELLOW_DARK, C.ORANGE_DARK, C.YELLOW)[i % 3])
            r = 3.2 - 1.5 * u
            p.drawEllipse(pt, r, r)


class Confetti(Effect):
    """A burst of confetti from above his head that flutters down (v2: level up, party trick)."""
    loop = False
    lifetime = 2.6

    COLOURS = (C.ORANGE, C.YELLOW, C.HEART, C.SWEAT, C.ORANGE_DARK)

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        fade = 1.0 if t < self.lifetime - 0.6 else max(0.0, (self.lifetime - t) / 0.6)
        for i in range(26):
            ang = -math.pi / 2 + ((i * 37) % 26 - 13) / 13 * 1.15
            speed = 260 + (i * 53) % 140
            vx, vy = math.cos(ang) * speed, math.sin(ang) * speed
            x = vx * t * 0.8 + math.sin(t * 6 + i) * 10 * t
            y = vy * t + 380 * t * t
            if y > 330:
                continue
            pt = at.head(-40 + x * 0.55, -170 + y * 0.55)
            col = QColor(self.COLOURS[i % len(self.COLOURS)])
            col.setAlphaF(fade)
            p.save()
            p.translate(pt)
            p.rotate((i * 47 + t * 360 * (1 + i % 3)) % 360)
            p.setBrush(col)
            p.drawRect(QRectF(-4, -2, 8, 4))
            p.restore()


class Noise(Effect):
    """Jagged sound waves hammering at both sides of his head (v2: the volume is too loud)."""

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        from character import rig as R
        pen = QPen(C.ORANGE_DARK, 3.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for side in (-1, 1):
            for k in range(3):
                u = (t * 2.2 + k / 3) % 1.0                    # each wave travels in towards him
                x0 = R.FACE_X + side * (150 - 55 * u)
                p.setOpacity(max(0.0, min(1.0, 1.6 * (1 - u))) * min(1.0, u * 4))
                path = QPainterPath()
                for j in range(5):
                    pt = at.head(x0 + side * (6 if j % 2 else -6), -182 + j * 14)
                    path.lineTo(pt) if j else path.moveTo(pt)
                p.setPen(pen)
                p.drawPath(path)
        p.setOpacity(1.0)
        p.setPen(Qt.PenStyle.NoPen)


class Box(Effect):
    """A little cardboard parcel he hugs to his tummy while a download runs (v2).
    Sticky: it stays through expression changes until it's dropped."""
    sticky = True
    BROWN = QColor("#C98B4E")
    BROWN_DARK = QColor("#9C6635")
    TAPE = QColor("#E9C58E")

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        bob = 2.0 * math.sin(t * 3.0)
        c = at.body(0, -48 + bob)
        p.save()
        p.translate(c)
        pen = QPen(C.OUTLINE, 3)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(self.BROWN)
        p.drawRoundedRect(QRectF(-34, -24, 68, 48), 5, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.BROWN_DARK)
        p.drawRect(QRectF(-31.5, -21.5, 63, 9))                 # the lid's shadow
        p.setBrush(self.TAPE)
        p.drawRect(QRectF(-7, -21.5, 14, 43))                   # tape down the middle
        arrow = QPainterPath()                                  # a "downloading" arrow, bobbing
        dy = 3.0 * math.sin(t * 5.0)
        arrow.moveTo(0, 14 + dy)
        arrow.lineTo(-7, 5 + dy)
        arrow.lineTo(-3, 5 + dy)
        arrow.lineTo(-3, -6 + dy)
        arrow.lineTo(3, -6 + dy)
        arrow.lineTo(3, 5 + dy)
        arrow.lineTo(7, 5 + dy)
        arrow.closeSubpath()
        p.setBrush(C.ORANGE_DARK)
        p.drawPath(arrow)
        p.restore()


def _arm(p: QPainter, pts: list[QPointF]) -> None:
    """A stubby cartoon arm along `pts` (shoulder, elbow, hand), with a round hand."""
    path = QPainterPath(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for colour, width in ((C.OUTLINE, 22.0), (C.BODY, 15.0)):
        pen = QPen(colour, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(path)
    p.setPen(QPen(C.OUTLINE, 3.0))
    p.setBrush(C.BODY)
    p.drawEllipse(pts[-1], 12.0, 10.0)
    p.setPen(Qt.PenStyle.NoPen)


class HangArm(Effect):
    """One arm bent up round the outside of his head, hand gripping the top edge of
    the screen (v2: hanging)."""
    sticky = True

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        _arm(p, [at.body(-64, -50), at.body(-116, -140), at.body(-90, -301)])


class ClimbArms(Effect):
    """Both arms reaching up the wall, hand over hand (v2: climbing)."""
    sticky = True

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        for side, phase in ((-1, 0.0), (1, math.pi)):
            reach = 18 * math.sin(t * 7.5 + phase)
            _arm(p, [at.body(side * 64, -50), at.body(side * 114, -122 - reach * 0.3),
                     at.body(side * 100, -214 - reach)])


class Dream(Effect):
    """A thought cloud floating up beside his head while he sleeps, with what he's dreaming
    about inside: a bofrot, a star, a heart, music, a sheep, a full battery or the moon (v2).
    A new dream every 10 seconds."""
    fps = 15
    PERIOD = 10.0
    DREAMS = ("bofrot", "star", "heart", "music", "sheep", "battery", "moon")
    last: str | None = None              # what he dreamt about most recently (any instance)

    def __init__(self, start: float) -> None:
        super().__init__(start)
        import random as _r
        self._order = list(self.DREAMS)
        _r.shuffle(self._order)

    def dream_at(self, t: float) -> str:
        return self._order[int(t // self.PERIOD) % len(self._order)]

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        u = (t % self.PERIOD) / self.PERIOD
        what = self.dream_at(t)
        Dream.last = what
        base = p.opacity()
        cx, cy = -84.0, -262.0
        # Three little bubbles rising to the cloud, then the cloud.
        p.setPen(QPen(C.OUTLINE, 2.2))
        p.setBrush(QColor(255, 255, 255, 235))
        for i, (bx, by, r) in enumerate(((-38, -196, 4.5), (-52, -212, 6.5), (-64, -226, 8.5))):
            if u > 0.04 + i * 0.04:
                p.setOpacity(base * min(1.0, (u - 0.04 - i * 0.04) * 12) * (1 - max(0.0, u - 0.85) / 0.15))
                p.drawEllipse(at.head(bx, by), r, r)
        if u < 0.18:
            p.setOpacity(base)
            return
        grow = min(1.0, (u - 0.18) / 0.08)
        fade = 1 - max(0.0, u - 0.85) / 0.15
        p.setOpacity(base * fade)
        centre = at.head(cx, cy)
        p.save()
        p.translate(centre)
        p.scale(grow * 1.2, grow * 1.2)
        cloud = QPainterPath()
        for dx, dy, r in ((-22, 4, 20), (0, -10, 24), (22, 2, 20), (-4, 14, 20), (14, 14, 17)):
            puff = QPainterPath()
            puff.addEllipse(QPointF(dx, dy), r, r)
            cloud = cloud.united(puff)
        p.setPen(QPen(C.OUTLINE, 2.6))
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawPath(cloud)
        bob = 2.0 * math.sin(t * 2.0)
        p.translate(0, 2 + bob)
        self._icon(p, what, t)
        p.restore()
        p.setOpacity(base)

    def _icon(self, p: QPainter, what: str, t: float) -> None:
        p.setPen(QPen(C.OUTLINE, 2.0))
        if what == "bofrot":
            p.setBrush(C.YELLOW_DARK)
            p.drawEllipse(QPointF(0, 0), 13, 12)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 250, 235))
            for sx, sy in ((-5, -4), (3, -6), (6, 2), (-2, 4), (-7, 3)):
                p.drawEllipse(QPointF(sx, sy), 1.4, 1.4)
        elif what == "star":
            p.setBrush(C.YELLOW)
            p.save()
            p.rotate(t * 30)
            p.scale(1.05, 1.05)
            p.drawPath(_STAR)
            p.restore()
        elif what == "heart":
            p.setBrush(C.HEART)
            p.save()
            s = 1.0 + 0.08 * math.sin(t * 6)
            p.scale(s, s)
            p.drawPath(_HEART)
            p.restore()
        elif what == "music":
            p.setPen(QPen(C.OUTLINE, 2.6))
            p.drawLine(QPointF(4, 8), QPointF(4, -12))
            p.drawLine(QPointF(4, -12), QPointF(12, -8))
            p.setBrush(C.ORANGE)
            p.drawEllipse(QPointF(0, 9), 5.5, 4.5)
        elif what == "sheep":
            p.setBrush(QColor(250, 250, 250))
            wool = QPainterPath()
            for dx, dy in ((-7, 0), (0, -4), (7, 0), (0, 4)):
                tuft = QPainterPath()
                tuft.addEllipse(QPointF(dx, dy), 7, 6)
                wool = wool.united(tuft)
            p.drawPath(wool)
            p.setBrush(C.OUTLINE)
            p.drawEllipse(QPointF(12, -2), 4, 3.5)
            for lx in (-6, 5):
                p.drawLine(QPointF(lx, 8), QPointF(lx, 13))
        elif what == "battery":
            p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(QRectF(-13, -8, 24, 16), 3, 3)
            p.drawRect(QRectF(11, -3.5, 3, 7))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#5BC66B"))
            p.drawRoundedRect(QRectF(-10.5, -5.5, 19, 11), 1.5, 1.5)
        else:                                                   # the moon
            moon = QPainterPath()
            moon.addEllipse(QPointF(0, 0), 12, 12)
            bite = QPainterPath()
            bite.addEllipse(QPointF(7, -5), 10, 10)
            p.setBrush(C.YELLOW)
            p.drawPath(moon.subtracted(bite))
        p.setPen(Qt.PenStyle.NoPen)


class Crack(Effect):
    """"crack!" popping out by his back with little jolt lines (v2: veteran's creaky back)."""
    loop = False
    lifetime = 1.1

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pt = at.body(92, -70)
        pop = ease_out_back(min(1.0, t / 0.2))
        fade = 1.0 if t < 0.7 else max(0.0, (self.lifetime - t) / 0.4)
        base = p.opacity()
        p.setOpacity(base * fade)
        p.save()
        p.translate(pt)
        p.rotate(-10)
        p.scale(pop, pop)
        f = QFont("Segoe UI", 13)
        f.setWeight(QFont.Weight.Black)
        f.setItalic(True)
        path = QPainterPath()
        path.addText(-26, 6, f, "crack!")
        p.setPen(QPen(C.OUTLINE, 4))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.YELLOW)
        p.drawPath(path)
        p.setPen(QPen(C.ORANGE_DARK, 2.5))
        for ang in (-40, 0, 40):
            p.save()
            p.rotate(ang)
            p.drawLine(QPointF(-36, 0), QPointF(-46, 0))
            p.restore()
        p.restore()
        p.setOpacity(base)
        p.setPen(Qt.PenStyle.NoPen)


class Salute(Effect):
    """A smart salute: one arm up with the hand at his visor's edge (v2: veteran)."""
    loop = False
    lifetime = 2.2

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        up = min(1.0, t / 0.25) if t < 1.8 else max(0.0, (self.lifetime - t) / 0.4)
        hand_y = -60 - 105 * up
        _arm(p, [at.body(64, -50), at.body(110, -95 - 40 * up), at.body(84 - 8 * up, hand_y)])


class Frost(Effect):
    """Shivering in the cold: icy snowflakes drifting down around him and little puffs of
    breath (v2: weather mood)."""
    fps = 30
    FLAKES = ((-110, 0.0), (-60, 0.35), (95, 0.15), (125, 0.6), (-125, 0.8), (60, 0.5))

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        base = p.opacity()
        ice = QColor("#7EC8F2")
        pen = QPen(ice, 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        for x, off in self.FLAKES:
            u = (t / 3.2 + off) % 1.0
            pt = at.body(x + 10 * math.sin(u * 7 + off * 9), -260 + 240 * u)
            p.setOpacity(base * math.sin(math.pi * u))
            p.save()
            p.translate(pt)
            p.rotate(t * 40 + off * 90)
            p.setPen(pen)
            for k in range(3):
                p.drawLine(QPointF(-6, 0), QPointF(6, 0))
                p.rotate(60)
            p.restore()
        # Puffs of breath from his mouth, every 1.6 s.
        u = (t % 1.6) / 1.6
        if u < 0.7:
            from character import rig as R
            pt = at.head(R.FACE_X - 50 - 40 * u, R.MOUTH_Y + 4 - 10 * u)
            p.setOpacity(base * 0.8 * (1 - u / 0.7))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 230))
            r = 6 + 12 * u
            p.drawEllipse(pt, r, r * 0.8)
        p.setOpacity(base)
        p.setPen(Qt.PenStyle.NoPen)


def paint_hand(p: QPainter, sign: str) -> None:
    """A little cartoon hand making `sign` (rock, paper or scissors), about 60 units tall,
    centred on the origin."""
    p.setPen(QPen(C.OUTLINE, 2.6))
    p.setBrush(C.BODY)
    if sign == "rock":
        p.drawRoundedRect(QRectF(-22, -14, 44, 36), 14, 14)             # the fist
        for x in (-11, 0, 11):
            p.drawRoundedRect(QRectF(x - 5.5, -22, 11, 18), 5.5, 5.5)    # knuckles
        p.drawRoundedRect(QRectF(-28, -2, 16, 12), 6, 6)                 # thumb tucked in
    elif sign == "paper":
        p.drawRoundedRect(QRectF(-20, -6, 40, 32), 12, 12)               # the palm
        for x, h in ((-15, 30), (-5, 36), (5, 34), (15, 28)):
            p.drawRoundedRect(QRectF(x - 5, -6 - h, 10, h + 8), 5, 5)    # fingers up
        p.save()
        p.translate(-22, 8)
        p.rotate(-40)
        p.drawRoundedRect(QRectF(-6, -20, 11, 24), 5.5, 5.5)             # thumb out
        p.restore()
    else:                                                                # scissors
        for ang in (-16, 16):
            p.save()
            p.translate(0, -4)
            p.rotate(ang)
            p.drawRoundedRect(QRectF(-5.5, -40, 11, 42), 5.5, 5.5)       # the V
            p.restore()
        p.drawRoundedRect(QRectF(-20, -6, 40, 30), 13, 13)
        for x in (-8, 4):
            p.drawRoundedRect(QRectF(x - 6, -10, 12, 12), 6, 6)           # curled fingers
    p.setPen(Qt.PenStyle.NoPen)


class RpsSign(Effect):
    """His rock / paper / scissors, popping up in a speech bubble above his head (v2)."""
    SIGN = "rock"
    loop = False
    lifetime = 2.6

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        pop = ease_out_back(min(1.0, t / 0.22))
        fade = 1.0 if t < self.lifetime - 0.35 else max(0.0, (self.lifetime - t) / 0.35)
        base = p.opacity()
        p.setOpacity(base * fade)
        p.save()
        p.translate(at.head(-106, -150))                  # beside his head (his window has no room above)
        p.scale(pop * 0.7, pop * 0.7)
        bubble = QPainterPath()
        bubble.addRoundedRect(QRectF(-48, -44, 96, 88), 26, 26)
        tail = QPainterPath()
        tail.moveTo(40, -4)
        tail.lineTo(64, 10)
        tail.lineTo(40, 18)
        tail.closeSubpath()
        p.setPen(QPen(C.OUTLINE, 3))
        p.setBrush(QColor(255, 255, 255, 245))
        p.drawPath(bubble.united(tail))
        p.translate(0, 8)
        paint_hand(p, self.SIGN)
        p.restore()
        p.setOpacity(base)


class RpsRock(RpsSign):
    SIGN = "rock"


class RpsPaper(RpsSign):
    SIGN = "paper"


class RpsScissors(RpsSign):
    SIGN = "scissors"


class Keyboard(Effect):
    """A little keyboard in front of him, keys flashing as his hands hammer away (v2: typing race)."""
    fps = 24
    sticky = True

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        import random as _r
        base = at.body(0, -16)
        p.save()
        p.translate(base)
        p.setPen(QPen(C.OUTLINE, 3))
        p.setBrush(QColor("#3A3633"))
        p.drawRoundedRect(QRectF(-72, -14, 144, 30), 8, 8)
        lit = _r.Random(int(t * 12))
        hot = {lit.randrange(24) for _ in range(2)}
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(24):
            row, col = divmod(i, 8)
            p.setBrush(C.ORANGE if i in hot else QColor("#6C6560"))
            p.drawRoundedRect(QRectF(-64 + col * 16.5, -9 + row * 8.2, 13, 6), 2, 2)
        p.restore()
        # Hands tapping, one up while the other's down.
        for side, phase in ((-1, 0.0), (1, math.pi)):
            lift = 6 * max(0.0, math.sin(t * 22 + phase))
            _arm(p, [at.body(side * 62, -64), at.body(side * 70, -34), at.body(side * 34, -26 - lift)])


class Shh(Effect):
    """A finger to his lips, and a little "shh" (v2: meeting mode)."""
    lifetime = 3.6
    loop = False

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        from character import rig as R
        up = min(1.0, t / 0.3) if t < self.lifetime - 0.4 else max(0.0, (self.lifetime - t) / 0.4)
        mouth = at.head(R.FACE_X, R.MOUTH_Y)
        rest = at.body(40, -40)
        hand = QPointF(rest.x() + (mouth.x() - rest.x()) * up, rest.y() + (mouth.y() + 6 - rest.y()) * up)
        _arm(p, [at.body(58, -58), at.body(78, -70 - 20 * up), hand])
        if up > 0.6:                                         # the finger, straight up across his mouth
            p.setPen(QPen(C.OUTLINE, 3.0))
            p.setBrush(C.BODY)
            p.drawRoundedRect(QRectF(hand.x() - 4.5, hand.y() - 26, 9, 22), 4.5, 4.5)
            base = p.opacity()
            p.setOpacity(base * min(1.0, (up - 0.6) * 2.5))
            f = QFont("Segoe UI", 12)
            f.setItalic(True)
            f.setWeight(QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QColor(120, 112, 104))
            p.drawText(at.head(R.FACE_X - 96, -150), "shh...")
            p.setOpacity(base)
        p.setPen(Qt.PenStyle.NoPen)


class Loot(Effect):
    """v2: something he "stole", balanced on his head. `image` is set by character/thief.py."""
    loop = True
    sticky = True                                # survives changes of expression
    image = None
    SIZE = 62

    def paint(self, p: QPainter, t: float, at: Anchors) -> None:
        if Loot.image is None:
            return
        spot, s = at.head(-12, -192), self.SIZE
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.translate(spot)
        p.rotate(7 * math.sin(t * 5.3) + 3 * math.sin(t * 8.1))       # only just balancing
        p.drawPixmap(QRectF(-s / 2, -s, s, s), Loot.image, QRectF(Loot.image.rect()))
        p.restore()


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
            "grumble": Grumble,
            "juggle": Juggle,
            "sneeze": Sneeze,
            "fly": Fly,
            "tap": Tap,
            "fan": Fan,
            "notes": Notes,
            "crumbs": Crumbs,
            "confetti": Confetti,
            "noise": Noise,
            "box": Box,
            "hang_arm": HangArm,
            "climb_arms": ClimbArms,
            "dream": Dream,
            "crack": Crack,
            "shh": Shh,
            "keyboard": Keyboard,
            "rps_rock": RpsRock,
            "rps_paper": RpsPaper,
            "rps_scissors": RpsScissors,
            "frost": Frost,
            "salute": Salute,
            "loot": Loot,
        }

    def set(self, names: tuple[str, ...], now: float) -> None:
        """Replace the looping effects with these (one-shots finish on their own)."""
        for e in self._effects:
            if e.loop and not getattr(e, "sticky", False):
                e.release(now)
        for name in names:
            e = self._factories[name](now)
            e.sticky = False                       # part of the expression: it goes when the expression does
            self._effects.append(e)

    def add(self, name: str, now: float) -> None:
        self._effects.append(self._factories[name](now))

    def has(self, name: str) -> bool:
        cls = type(self._factories[name](0.0))
        return any(type(e) is cls and e.released_at is None for e in self._effects)

    def drop(self, name: str, now: float) -> None:
        """Fade out a looping effect added with `add` (sticky ones too)."""
        cls = type(self._factories[name](0.0))
        for e in self._effects:
            if type(e) is cls:
                e.release(now)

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
