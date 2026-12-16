"""Make the "sitting" sprite: the sheet's "chill" pose with its closed eyes painted out, so
the code-drawn eyes can look around and blink there. Run after tools/build_sprites.py.

    python tools/open_eyes.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

DIR = Path(__file__).resolve().parent.parent / "assets" / "sprites"


def main() -> None:
    meta = json.loads((DIR / "sprites.json").read_text())
    img = QImage(str(DIR / "chill.png")).convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    px = np.frombuffer(img.bits(), np.uint8).reshape(h, img.bytesPerLine() // 4, 4).copy()[:, :w]
    v = meta["chill"]["visor"]
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx - v["cx"]) / (v["hw"] * .86)) ** 2 + ((yy - v["cy"]) / (v["hh"] * .8)) ** 2 < 1
    lum = px[..., :3].astype(int).sum(-1) / 3
    eyes = inside & (lum > 60)
    for _ in range(4):                                    # take the soft edges of the strokes too
        g = eyes.copy()
        g[1:] |= eyes[:-1]; g[:-1] |= eyes[1:]; g[:, 1:] |= eyes[:, :-1]; g[:, :-1] |= eyes[:, 1:]
        eyes = g & inside
    print("painted", int(eyes.sum()), "pixels")
    good = inside & ~eyes
    for y in np.unique(np.nonzero(eyes)[0]):              # fill each row from the visor beside it
        row = np.nonzero(eyes[y])[0]
        src = np.nonzero(good[y])[0]
        for c in range(3):
            px[y, row, c] = np.interp(row, src, px[y, src, c])
    out = QImage(px.tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888)
    out.save(str(DIR / "sitting.png"))
    meta["sitting"] = {**meta["chill"], "faceless": True}
    meta["sitting"].pop("eyes", None)
    (DIR / "sprites.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
