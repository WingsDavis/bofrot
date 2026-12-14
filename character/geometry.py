"""Shape helpers for building Bofrot's parts as QPainterPaths."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath, QPolygonF, QTransform


def superellipse(cx: float, cy: float, rx: float, ry: float,
                 n: float = 2.5, steps: int = 120) -> QPainterPath:
    """A squircle: n=2 is an ellipse, larger n gets boxier."""
    e = 2.0 / n
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        x = cx + rx * math.copysign(abs(c) ** e, c)
        y = cy + ry * math.copysign(abs(s) ** e, s)
        pts.append(QPointF(x, y))
    path = QPainterPath()
    path.addPolygon(QPolygonF(pts))
    path.closeSubpath()
    return path


def capsule(x1: float, y1: float, x2: float, y2: float, r: float) -> QPainterPath:
    """A pill shape from (x1, y1) to (x2, y2) with radius r."""
    length = math.hypot(x2 - x1, y2 - y1)
    angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
    path = QPainterPath()
    path.addRoundedRect(-r, -r, length + 2 * r, 2 * r, r, r)
    t = QTransform()
    t.translate(x1, y1)
    t.rotate(angle)
    return t.map(path)


def rotate_point(x: float, y: float, cx: float, cy: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))
