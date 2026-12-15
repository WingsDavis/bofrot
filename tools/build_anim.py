"""Measure the AI-animated clips in assets/anim/ and write assets/anim/anim.json.

Run after tools/clip_to_frames.py. For every frame it finds the feet (the
ground point between them) and the visor, in frame pixels, the same way
sprites.json describes the sticker poses, so the renderer can place them.

Clips marked `faceless` have their eyes painted out (in place) so the
code-drawn eyes can blink, follow the cursor and change expression on top.

    python tools/build_anim.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

ANIM = Path(__file__).resolve().parent.parent / "assets" / "anim"

# name: playback settings. Frames are 12 fps as cut by clip_to_frames.
CLIPS = {
    "idle": {"faceless": True, "loop": "pingpong", "speed": 1.6},
    "wave": {"start": 18, "end": 62, "speed": 1.7},
}
FPS = 12


def load(path: Path) -> np.ndarray:
    im = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    buf = np.frombuffer(im.constBits(), np.uint8, im.sizeInBytes())
    return buf.reshape(im.height(), im.bytesPerLine())[:, : im.width() * 4] \
        .reshape(im.height(), im.width(), 4).copy()


def save(arr: np.ndarray, path: Path) -> None:
    arr = np.ascontiguousarray(arr)
    QImage(arr.data, arr.shape[1], arr.shape[0], arr.shape[1] * 4,
           QImage.Format.Format_RGBA8888).save(str(path))


def grow(seed: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """Flood fill: everything in `allowed` connected to `seed`."""
    cur = seed & allowed
    while True:
        nxt = cur.copy()
        nxt[1:, :] |= cur[:-1, :]; nxt[:-1, :] |= cur[1:, :]
        nxt[:, 1:] |= cur[:, :-1]; nxt[:, :-1] |= cur[:, 1:]
        nxt &= allowed
        if (nxt == cur).all():
            return cur
        cur = nxt


def dilate(m: np.ndarray, n: int) -> np.ndarray:
    for _ in range(n):
        d = m.copy()
        d[1:, :] |= m[:-1, :]; d[:-1, :] |= m[1:, :]
        d[:, 1:] |= m[:, :-1]; d[:, :-1] |= m[:, 1:]
        m = d
    return m


def measure(a: np.ndarray, faceless: bool) -> dict:
    h, w = a.shape[:2]
    alpha = a[..., 3] > 128
    ys, xs = np.nonzero(alpha)
    top, bottom = int(ys.min()), int(ys.max())
    foot_rows = alpha[max(bottom - 12, 0): bottom + 1]
    fx = float(np.nonzero(foot_rows.any(axis=0))[0].mean())

    # Visor: the big dark area in the upper part of the body. The outline is
    # dark too, so start from the dark pixels nearest the middle of the head.
    lum = a[..., :3].astype(np.int32).mean(axis=2)
    dark = alpha & (lum < 80)
    head = np.zeros_like(dark)
    head[top: top + int((bottom - top) * 0.62)] = True
    cand = dark & head
    # Thick dark areas only (the outline and antenna stick are thin lines):
    # erode, keep the biggest blob near the middle, grow it back.
    core = cand.copy()
    for _ in range(7):
        e = core.copy()
        e[1:, :] &= core[:-1, :]; e[:-1, :] &= core[1:, :]
        e[:, 1:] &= core[:, :-1]; e[:, :-1] &= core[:, 1:]
        core = e
    cy_, cx_ = np.nonzero(core)
    seed_i = np.argmin((cy_ - cy_.mean()) ** 2 + (cx_ - cx_.mean()) ** 2)
    seed = np.zeros_like(core); seed[cy_[seed_i], cx_[seed_i]] = True
    blob = grow(seed, core)
    visor = dilate(blob, 8) & cand
    vy, vx = np.nonzero(visor)
    # Everything enclosed by the visor (eyes, highlights) belongs to it.
    outside = ~visor
    border = np.zeros_like(outside)
    border[0, :] = border[-1, :] = True; border[:, 0] = border[:, -1] = True
    holes = outside & ~grow(border & outside, outside)
    filled = visor | holes
    meta = {
        "size": [w, h],
        "feet": [fx, float(bottom)],
        "height": float(bottom - top),
        "visor": {"cx": float((vx.min() + vx.max()) / 2), "cy": float((vy.min() + vy.max()) / 2),
                  "hw": float((vx.max() - vx.min()) / 2), "hh": float((vy.max() - vy.min()) / 2)},
    }
    if faceless and holes.any():
        paint = dilate(holes, 2) & filled
        colour = np.median(a[visor][:, :3], axis=0).astype(np.uint8)
        a[paint, :3] = colour
        a[paint, 3] = 255
    return meta


def main() -> None:
    out = {"fps": FPS, "clips": {}}
    for name, cfg in CLIPS.items():
        files = sorted((ANIM / name).glob("*.png"))
        files = files[cfg.get("start", 0): cfg.get("end", len(files))]
        frames = []
        for f in files:
            a = load(f)
            m = measure(a, cfg.get("faceless", False))
            if cfg.get("faceless"):
                save(a, f)
            m["file"] = f"{name}/{f.name}"
            frames.append(m)
        out["clips"][name] = {k: v for k, v in cfg.items() if k not in ("start", "end")} | {"frames": frames}
        hw = [fr["visor"]["hw"] for fr in frames]
        print(f"{name}: {len(frames)} frames, visor hw {min(hw):.0f}-{max(hw):.0f}")
    (ANIM / "anim.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
