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


# ----- AI-animated clips (assets/anim, built by tools/build_anim.py) -------
# Every clip frame is registered in META like a sticker pose, named
# "anim:<clip>:<index>", so the renderer places it by its feet and visor.
ANIM_DIR = _root() / "assets" / "anim"
ANIM_SHEET = "anim"
CLIPS: dict[str, dict] = {}
ANIM_FPS = 12
_ANIM_FILES: dict[str, str] = {}

_anim_json = ANIM_DIR / "anim.json"
if _anim_json.exists():
    _data = json.loads(_anim_json.read_text())
    ANIM_FPS = _data["fps"]
    for _clip, _cfg in _data["clips"].items():
        names = []
        for _i, _fr in enumerate(_cfg["frames"]):
            _name = f"anim:{_clip}:{_i}"
            META[_name] = {"size": _fr["size"], "feet": _fr["feet"], "height": _fr["height"],
                           "visor": _fr["visor"], "sheet": ANIM_SHEET}
            _ANIM_FILES[_name] = str(ANIM_DIR / _fr["file"])
            names.append(_name)
        CLIPS[_clip] = {"frames": names, "speed": _cfg.get("speed", 1.0),
                        "loop": _cfg.get("loop", ""), "faceless": _cfg.get("faceless", False)}

_plain_path = path


def path(name: str) -> str:  # noqa: F811 - extends the sticker lookup with clip frames
    return _ANIM_FILES.get(name) or _plain_path(name)


def clip_frame(clip: str, t: float, speed: float = 1.0) -> str:
    """The frame of `clip` to show `t` seconds in (ping-pong clips loop, others hold the end)."""
    c = CLIPS[clip]
    frames = c["frames"]
    i = int(t * ANIM_FPS * c["speed"] * speed)
    if c["loop"] == "pingpong":
        n = 2 * len(frames) - 2
        i %= n
        if i >= len(frames):
            i = n - i
    else:
        i = min(i, len(frames) - 1)
    return frames[i]


def clip_length(clip: str, speed: float = 1.0) -> float:
    """Seconds to play a non-looping clip once."""
    c = CLIPS[clip]
    return len(c["frames"]) / (ANIM_FPS * c["speed"] * speed)
