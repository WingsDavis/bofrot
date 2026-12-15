"""Turn an AI-generated clip (character on a plain light background) into
transparent PNG frames for Bofrot.

    python tools/clip_to_frames.py clip.mp4 assets/anim/idle --fps 12 --size 512

The background is removed by flood-filling from the frame border over
pixels close to the background colour, so the light body inside the dark
outline is kept. Every frame is cropped to the same box (the union of all
frames) so the character does not jitter.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage


def read_frames(clip: Path, fps: int, size: int):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("ffmpeg not found")
    cmd = [ffmpeg, "-v", "error", "-i", str(clip),
           "-vf", f"fps={fps},scale={size}:{size}:flags=lanczos",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (size * size * 3)
    return np.frombuffer(raw, np.uint8)[: n * size * size * 3].reshape(n, size, size, 3)


def background_mask(rgb: np.ndarray, bg: np.ndarray, tol: int) -> np.ndarray:
    """Pixels near the background colour that connect to the frame border."""
    near = np.abs(rgb.astype(np.int16) - bg).max(axis=2) <= tol
    seen = np.zeros_like(near)
    seen[0, :] = near[0, :]; seen[-1, :] = near[-1, :]
    seen[:, 0] = near[:, 0]; seen[:, -1] = near[:, -1]
    while True:
        grown = seen.copy()
        grown[1:, :] |= seen[:-1, :]; grown[:-1, :] |= seen[1:, :]
        grown[:, 1:] |= seen[:, :-1]; grown[:, :-1] |= seen[:, 1:]
        grown &= near
        if (grown == seen).all():
            return seen
        seen = grown


def to_rgba(rgb: np.ndarray, bg_mask: np.ndarray, bg: np.ndarray) -> np.ndarray:
    alpha = np.where(bg_mask, 0, 255).astype(np.float32)
    # Soften the rim: pixels next to the background get alpha from how far
    # they are from the background colour (anti-aliased outline pixels).
    edge = np.zeros_like(bg_mask)
    edge[1:, :] |= bg_mask[:-1, :]; edge[:-1, :] |= bg_mask[1:, :]
    edge[:, 1:] |= bg_mask[:, :-1]; edge[:, :-1] |= bg_mask[:, 1:]
    edge &= ~bg_mask
    dist = np.abs(rgb.astype(np.float32) - bg).max(axis=2)
    alpha[edge] = np.clip(dist[edge] / 90.0, 0, 1) * 255
    out = np.dstack([rgb, alpha.astype(np.uint8)])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--tol", type=int, default=14)
    a = ap.parse_args()

    frames = read_frames(a.clip, a.fps, a.size)
    corners = np.concatenate([frames[:, :4, :4], frames[:, :4, -4:],
                              frames[:, -4:, :4], frames[:, -4:, -4:]], axis=1)
    bg = np.median(corners.reshape(-1, 3), axis=0).astype(np.int16)
    rgba = [to_rgba(f, background_mask(f, bg, a.tol), bg) for f in frames]

    solid = np.any(np.stack([r[..., 3] > 0 for r in rgba]), axis=0)
    ys, xs = np.nonzero(solid)
    pad = 4
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad + 1, a.size)
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad + 1, a.size)

    a.out.mkdir(parents=True, exist_ok=True)
    for old in a.out.glob("*.png"):
        old.unlink()
    for i, r in enumerate(rgba):
        crop = np.ascontiguousarray(r[y0:y1, x0:x1])
        img = QImage(crop.data, crop.shape[1], crop.shape[0], crop.shape[1] * 4,
                     QImage.Format.Format_RGBA8888)
        img.save(str(a.out / f"{i:03d}.png"))
    print(f"{len(rgba)} frames {x1 - x0}x{y1 - y0} bg={bg.tolist()} -> {a.out}")


if __name__ == "__main__":
    main()
