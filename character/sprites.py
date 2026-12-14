"""Bofrot's artwork, cut from the reference sheets by tools/build_sprites.py.

Each sprite is a transparent PNG plus metadata in sprites.json: its size,
the ground point between the feet, the visor and the eye positions, all in
sprite pixels. The neutral pose is also split into puppet layers (body, head
with the eyes painted out, antenna) with pivot points.

Design units (what the rest of the code uses) have their origin between the
feet, with y growing downward; K converts sprite pixels to design units so
the neutral pose stands CHAR_HEIGHT tall.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _root() -> Path:
    # PyInstaller unpacks data next to the exe (sys._MEIPASS); otherwise the repo.
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


SPRITE_DIR = _root() / "assets" / "sprites"
META: dict[str, dict] = json.loads((SPRITE_DIR / "sprites.json").read_text())

CHAR_HEIGHT = 225.0                       # antenna tip to feet, design units
POSE_SHEET = META["neutral"]["sheet"]
K = CHAR_HEIGHT / META["neutral"]["height"]


def _sheet_factor(sheet: str) -> float:
    """Other sheets are drawn at another size: match their visors to the neutral one."""
    if sheet == POSE_SHEET:
        return 1.0
    widths = [m["visor"]["hw"] for m in META.values() if m["sheet"] == sheet]
    return META["neutral"]["visor"]["hw"] / (sum(widths) / len(widths))


def scale_of(name: str) -> float:
    """Design units per sprite pixel for this sprite."""
    return K * _sheet_factor(META[name]["sheet"])


def to_design(name: str, x: float, y: float) -> tuple[float, float]:
    """A point in a sprite's pixels -> design units (origin between the feet)."""
    fx, fy = META[name]["feet"]
    k = scale_of(name)
    return (x - fx) * k, (y - fy) * k


def path(name: str) -> str:
    return str(SPRITE_DIR / f"{name}.png")
