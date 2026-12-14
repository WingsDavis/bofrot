"""Cut Bofrot out of the reference sheets into transparent sprites.

Run once (or after changing the reference art):

    .venv\\Scripts\\python tools\\build_sprites.py

Writes assets/sprites/*.png and assets/sprites/sprites.json. The app only
reads those outputs; this tool (and numpy) is not needed at runtime.

How a pose is cut:
  1. flood the white background (and the pale ground shadow) in from the
     crop edges; the character's thick outline stops the flood
  2. keep the largest connected blob, which drops "!" marks, Zzz, stars
     and bits of neighbouring poses
  3. turn the light anti-aliased fringe into dark, partly transparent
     outline pixels so no white halo shows on dark wallpapers
"""
from __future__ import annotations

import json
import os
import sys
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

REF = ROOT / "assets" / "references"
OUT = ROOT / "assets" / "sprites"
OUTLINE_RGB = (28, 21, 20)

POSE_SHEET = "Cute AI Buddy Pose Sticker Sheet.png"
ANIM_SHEET = "Cute Robot Animation Reference Sheet.png"

# name: (sheet, crop x, y, w, h). Crops are generous; step 2 keeps only Bofrot.
POSES = {
    "neutral":     (POSE_SHEET, 20, 120, 270, 380),
    "excited":     (POSE_SHEET, 300, 60, 320, 440),
    "smug":        (POSE_SHEET, 620, 120, 290, 370),
    "chill":       (POSE_SHEET, 910, 180, 300, 310),
    "happy":       (POSE_SHEET, 1210, 120, 320, 370),
    "confused":    (POSE_SHEET, 10, 580, 300, 370),
    "sleeping":    (POSE_SHEET, 300, 590, 350, 350),
    "angry":       (POSE_SHEET, 630, 580, 300, 370),
    "surprised":   (POSE_SHEET, 920, 560, 270, 390),
    "celebrating": (POSE_SHEET, 1190, 540, 346, 420),
    "walk1":       (ANIM_SHEET, 30, 310, 220, 310),
    "walk2":       (ANIM_SHEET, 250, 310, 215, 310),
    "walk3":       (ANIM_SHEET, 470, 310, 220, 310),
    "walk4":       (ANIM_SHEET, 690, 310, 230, 310),
}


# ----- image <-> numpy ----------------------------------------------------------

def to_array(img: QImage) -> np.ndarray:
    """QImage -> HxWx4 uint8 in R, G, B, A order."""
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes())
    return arr.reshape(h, img.bytesPerLine())[:, : w * 4].reshape(h, w, 4).copy()


def to_qimage(arr: np.ndarray) -> QImage:
    h, w, _ = arr.shape
    data = np.ascontiguousarray(arr).tobytes()
    return QImage(data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


# ----- mask helpers ---------------------------------------------------------------

def dilate(mask: np.ndarray, r: int = 1) -> np.ndarray:
    out = mask.copy()
    for _ in range(r):
        m = out.copy()
        m[1:] |= out[:-1]; m[:-1] |= out[1:]
        m[:, 1:] |= out[:, :-1]; m[:, :-1] |= out[:, 1:]
        out = m
    return out


def erode(mask: np.ndarray, r: int = 1) -> np.ndarray:
    return ~dilate(~mask, r)


def flood(seed: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """Grow `seed` through 4-connected `allowed` pixels."""
    region = seed & allowed
    while True:
        grown = dilate(region) & allowed
        if (grown == region).all():
            return region
        region = grown


def components(mask: np.ndarray) -> list[np.ndarray]:
    """Connected components of a boolean mask, as index arrays (largest first)."""
    h, w = mask.shape
    flat = mask.ravel()
    seen = np.zeros(h * w, bool)
    comps = []
    for start in np.flatnonzero(flat):
        if seen[start]:
            continue
        seen[start] = True
        q = deque([start]); comp = []
        while q:
            i = q.popleft(); comp.append(i)
            x = i % w
            for j in (i - w, i + w, i - 1 if x else -1, i + 1 if x < w - 1 else -1):
                if 0 <= j < h * w and flat[j] and not seen[j]:
                    seen[j] = True; q.append(j)
        comps.append(np.array(comp))
    comps.sort(key=len, reverse=True)
    return comps


def fill_holes(mask: np.ndarray) -> np.ndarray:
    border = np.zeros_like(mask)
    border[0, :] = border[-1, :] = True
    border[:, 0] = border[:, -1] = True
    outside = flood(border & ~mask, ~mask)
    return ~outside


# ----- cutting ----------------------------------------------------------------

def cut(sheet: QImage, rect: tuple[int, int, int, int], drop_red: bool = False) -> np.ndarray:
    arr = to_array(sheet.copy(QRect(*rect)))
    rgb = arr[..., :3].astype(np.int16)
    lo, hi = rgb.min(2), rgb.max(2)
    bg_like = (lo > 200) & (hi - lo < 22)

    border = np.zeros(bg_like.shape, bool)
    border[0, :] = border[-1, :] = True
    border[:, 0] = border[:, -1] = True
    bg = flood(border, bg_like)

    if drop_red:
        # Baked-in anger mark (the app draws its own): treat strong red as background.
        red = (rgb[..., 0] > 170) & (rgb[..., 1] < 120) & (rgb[..., 0] - rgb[..., 2] > 90)
        bg |= dilate(red, 2) & ~(hi - lo < 60) | red
    figure = np.zeros(bg.shape, bool)
    figure.ravel()[components(~bg)[0]] = True

    # The sheet paints a soft pink-grey ground shadow under the feet. Peel it
    # off from the outside, near the bottom only; the dark outline stops the
    # peel before it reaches Bofrot's cream body.
    lum0 = rgb.mean(2)
    ys = np.nonzero(figure)[0]
    low = np.zeros(figure.shape, bool)
    low[int(ys.max() - 0.2 * (ys.max() - ys.min())):] = True
    shadowish = figure & low & (lum0 > 105) & (lum0 < 230) & (hi - lo < 70)
    figure &= ~flood(dilate(~figure) & shadowish, shadowish)
    keep = np.zeros(bg.shape, bool)
    keep.ravel()[components(figure)[0]] = True       # drops specks left behind
    figure = keep

    # Anti-aliased fringe: model each edge pixel as outline blended over white.
    fringe = figure & dilate(~figure, 2)
    lum = rgb.mean(2)
    grey = (hi - lo) < 40
    alpha = np.ones(lum.shape)
    a = np.clip((255 - lum) / (255 - 30), 0, 1)
    alpha[fringe & grey] = a[fringe & grey]

    out = arr.copy()
    out[..., 3] = np.where(figure, (alpha * 255).astype(np.uint8), 0)
    edge = fringe & grey
    for c, v in enumerate(OUTLINE_RGB):
        out[..., c] = np.where(edge, v, out[..., c])
    out[~figure] = 0

    ys, xs = np.nonzero(out[..., 3] > 8)
    pad = 4
    y0, y1 = max(0, ys.min() - pad), min(out.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(out.shape[1], xs.max() + pad + 1)
    return out[y0:y1, x0:x1]


def feet_anchor(arr: np.ndarray) -> tuple[float, float]:
    """Bottom-centre of the figure: the ground point between the feet."""
    solid = arr[..., 3] > 128
    ys, xs = np.nonzero(solid)
    bottom = ys.max()
    band = ys > bottom - 12
    return float(xs[band].mean()), float(bottom)


def visor_of(arr: np.ndarray) -> dict:
    """The black visor (filled, eyes included) and the white eye shapes on it."""
    alpha = arr[..., 3] > 200
    lum = arr[..., :3].astype(np.int16).mean(2)
    dark = alpha & (lum < 95)
    core = components(erode(dark, 3))[0]           # erosion drops the thin outline
    seed = np.zeros(dark.shape, bool)
    seed.ravel()[core] = True
    # Grow back only as far as the erosion took, so a visor touching the outline
    # doesn't spread along it.
    visor = fill_holes(dilate(seed, 3) & dark)
    ys, xs = np.nonzero(visor)
    eyes = []
    for comp in components(visor & (lum > 150))[:2]:
        if len(comp) < 30:
            continue
        ey, ex = np.unravel_index(comp, visor.shape)
        eyes.append({"cx": float(ex.mean()), "cy": float(ey.mean()),
                     "rx": float(ex.max() - ex.min() + 1) / 2, "ry": float(ey.max() - ey.min() + 1) / 2,
                     "idx": comp})
    eyes.sort(key=lambda e: e["cx"])
    return {"mask": visor, "cx": float(xs.mean()), "cy": float(ys.mean()),
            "hw": float(xs.max() - xs.min() + 1) / 2, "hh": float(ys.max() - ys.min() + 1) / 2,
            "eyes": eyes}


def split_puppet(arr: np.ndarray, vis: dict) -> tuple[dict[str, np.ndarray], dict]:
    """Split the neutral pose into body, head (eyes erased) and antenna layers.

    In the art the head flows into the body with no line between them; the
    outline only pinches in at the sides of the neck. So the cut runs between
    those two notches along a gentle curve that follows the head's round bottom.
    """
    alpha = arr[..., 3] > 0
    solid = arr[..., 3] > 128
    h, w = solid.shape
    visor = vis["mask"]
    vys = np.nonzero(visor)[0]
    feet_y = int(np.nonzero(solid)[0].max())

    # Neck notches: the narrowest row of the silhouette below the visor.
    best = None
    for y in range(int(vys.max()) + 5, int(vys.max() + 0.5 * (feet_y - vys.max()))):
        xs = np.nonzero(solid[y])[0]
        if len(xs) and (best is None or xs.max() - xs.min() < best[0]):
            best = (xs.max() - xs.min(), y, xs.min(), xs.max())
    _, neck_y, xl, xr = best
    xm, half = (xl + xr) / 2, (xr - xl) / 2
    sag = 0.12 * (xr - xl)
    yy, xx = np.mgrid[0:h, 0:w]
    inside = (xx >= xl) & (xx <= xr)
    arc = neck_y + sag * (1 - ((xx - xm) / half) ** 2)
    above = np.where(inside, yy < arc, yy < neck_y)

    head_part = alpha & above
    # The antenna: the orange tip plus the thin dark stick down to the head.
    lum = arr[..., :3].astype(np.int16).mean(2)
    head_top = int(np.nonzero(visor)[0].min()) - int(0.55 * vis["hh"])
    orange = solid & (arr[..., 0] > 190) & (arr[..., 0].astype(int) - arr[..., 2] > 80) & (yy < head_top)
    tip = np.zeros(visor.shape, bool)
    tip.ravel()[components(orange)[0]] = True
    tip = fill_holes(dilate(tip, 12) & alpha & ((lum < 175) | orange | (arr[..., 3] < 200)) & (yy < head_top))
    ty, tx = np.nonzero(tip)
    tcx, tcy = tx.mean(), ty.mean()
    # Walk from the tip toward the head centre until we reach the head's cream.
    hcx, hcy = vis["cx"], vis["cy"]
    d = np.array([hcx - tcx, hcy - tcy]); d /= np.linalg.norm(d)
    # The head's cream shell, grown from just above the visor.
    vy0 = int(np.nonzero(visor)[0].min())
    shell_seed = np.zeros(visor.shape, bool)
    shell_seed[vy0 - 10, int(vis["cx"])] = True
    cream = erode(solid & (lum > 150), 2)
    shell = flood(shell_seed & cream, cream)
    pt = np.array([tcx, tcy])
    while tip[int(pt[1]), int(pt[0])]:
        pt += d
    start = pt - d * 2
    while not shell[int(pt[1]), int(pt[0])]:
        pt += d
    base = pt - d * 2                                  # where the stick meets the shell
    # Pixels within the stick's half-width of the segment start -> base.
    seg = base - start
    tq = np.clip(((xx - start[0]) * seg[0] + (yy - start[1]) * seg[1]) / (seg @ seg), 0, 1)
    dist = np.hypot(xx - (start[0] + tq * seg[0]), yy - (start[1] + tq * seg[1]))
    stick = (dist < 6.5) & alpha & ~(lum > 170)
    head_keep = dilate(fill_holes(shell | visor), 10)
    antenna = (tip | stick | (head_part & (yy < head_top) & ~head_keep)) & alpha
    head = head_part & ~antenna
    body = alpha & ~above

    layers = {}
    # Body: copy its top edge upward under the head so tilting never shows a gap.
    b = arr.copy()
    b[~body] = 0
    for x in range(w):
        col = np.nonzero(body[:, x] & solid[:, x])[0]
        if len(col) == 0:
            continue
        top = col.min()
        if top > 0 and above[top - 1, x]:
            src = b[min(top + 4, h - 1), x]
            b[max(0, top - 20):top, x] = src
    layers["body"] = b

    hd = arr.copy()
    hd[~head] = 0
    eye_mask = np.zeros(visor.shape, bool)
    for e in vis["eyes"]:
        eye_mask.ravel()[e["idx"]] = True
    eye_mask = dilate(eye_mask, 2) & visor
    vis_rgb = np.median(arr[visor & ~dilate(eye_mask, 2)][:, :3], axis=0).astype(np.uint8)
    hd[eye_mask, :3] = vis_rgb
    hd[eye_mask, 3] = 255
    layers["head"] = hd

    an = arr.copy()
    an[~antenna] = 0
    layers["antenna"] = an

    hy, hx = np.nonzero(head & solid)
    pivots = {
        "neck": [float(xm), float(neck_y)],
        "antenna_base": [float(base[0]), float(base[1])],
        "antenna_tip": [float(tcx), float(tcy)],
        "head_box": [float(hx.min()), float(hy.min()), float(hx.max()), float(hy.max())],
    }
    return layers, pivots


def main() -> None:
    QApplication.instance() or QApplication([])
    OUT.mkdir(parents=True, exist_ok=True)
    sheets: dict[str, QImage] = {}
    meta: dict[str, dict] = {}
    for name, (sheet_name, *rect) in POSES.items():
        sheet = sheets.setdefault(sheet_name, QImage(str(REF / sheet_name)))
        arr = cut(sheet, tuple(rect), drop_red=(name == "angry"))
        to_qimage(arr).save(str(OUT / f"{name}.png"))
        fx, fy = feet_anchor(arr)
        vis = visor_of(arr)
        ys = np.nonzero(arr[..., 3] > 128)[0]
        meta[name] = {
            "size": [arr.shape[1], arr.shape[0]], "feet": [fx, fy], "sheet": sheet_name,
            "height": float(fy - ys.min()),
            "visor": {k: vis[k] for k in ("cx", "cy", "hw", "hh")},
            "eyes": [{k: e[k] for k in ("cx", "cy", "rx", "ry")} for e in vis["eyes"]],
        }
        print(f"{name:12s} {arr.shape[1]}x{arr.shape[0]}  feet ({fx:.0f}, {fy:.0f})  "
              f"visor ({vis['cx']:.0f},{vis['cy']:.0f}) {2 * vis['hw']:.0f}x{2 * vis['hh']:.0f}  eyes {len(vis['eyes'])}")
        if name == "neutral":
            layers, pivots = split_puppet(arr, vis)
            for layer, img in layers.items():
                to_qimage(img).save(str(OUT / f"puppet_{layer}.png"))
            meta[name]["puppet"] = pivots
            print("             puppet layers:", ", ".join(layers), pivots)
    (OUT / "sprites.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
