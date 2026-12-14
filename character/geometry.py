"""Shape helpers for building Bofrot's parts as QPainterPaths."""
from __future__ import annotations

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath


def squircle(cx: float, cy: float, rx: float, ry: float, k: float = 0.6) -> QPainterPath:
    """A rounded blob from 4 cubic curves.

    k is the control-handle length: 0.5523 is a circle/ellipse, larger values
    get boxier. Curves (not polygons) keep Qt's outline stroking fast.
    """
    p = QPainterPath(QPointF(cx + rx, cy))
    p.cubicTo(cx + rx, cy + ry * k, cx + rx * k, cy + ry, cx, cy + ry)
    p.cubicTo(cx - rx * k, cy + ry, cx - rx, cy + ry * k, cx - rx, cy)
    p.cubicTo(cx - rx, cy - ry * k, cx - rx * k, cy - ry, cx, cy - ry)
    p.cubicTo(cx + rx * k, cy - ry, cx + rx, cy - ry * k, cx + rx, cy)
    p.closeSubpath()
    return p
