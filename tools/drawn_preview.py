"""Preview the fully drawn Bofrot (prototype).

    python tools/drawn_preview.py            a window that plays his moves
    python tools/drawn_preview.py --sheet out.png    a still sheet of poses
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from character.drawn import DPose, DrawnBofrot

POSES: dict[str, dict] = {
    "neutral": {},
    "waving": dict(arm_r=70, arm_r_bend=85, arm_r_len=2.9, mouth="open", head_tilt=-4),
    "excited jump": dict(lift=20, arm_l=80, arm_r=80, arm_l_bend=55, arm_r_bend=55, arm_l_len=2.4,
                         arm_r_len=2.4, face="squint", leg_l_bend=30, leg_r_bend=30),
    "smug": dict(arm_r=95, arm_r_bend=110, head_tilt=-7, face="half", mouth="smirk"),
    "sitting chill": dict(sit=1.0, arm_l=10, arm_r=10, arm_l_bend=50, arm_r_bend=50, face="closed",
                          mouth="smile", head_tilt=4),
    "sleeping": dict(lie=1.0, arm_l=20, arm_r=20, arm_l_bend=30, arm_r_bend=30, face="closed",
                     head_tilt=62, leg_l=10, leg_r=10),
    "confused": dict(arm_l=135, arm_l_bend=80, head_tilt=12, head_yaw=-0.3, face="oval", look_x=0.4,
                     look_y=-0.4),
    "surprised": dict(arm_l=95, arm_r=95, arm_l_bend=120, arm_r_bend=120, squash=1.04, face="wide",
                      mouth="o"),
    "celebrating": dict(lift=15, arm_l=75, arm_r=75, arm_l_bend=70, arm_r_bend=70, arm_l_len=3.0,
                        arm_r_len=3.0, face="squint", mouth="open", leg_l=15, leg_r=15),
    "turned 3/4": dict(head_yaw=0.75, head_tilt=-3, arm_r=20, arm_l=-5, look_x=0.8, mouth="smile"),
    "walking": dict(leg_l=28, leg_r=-26, leg_l_bend=-10, leg_r_bend=25, arm_l=-25, arm_r=30, lean=4,
                    lift=3, head_tilt=2),
    "sulking": dict(sit=1.0, head_yaw=1.0, head_tilt=8, arm_l=15, arm_r=15, arm_l_bend=70, arm_r_bend=70,
                    face="sad", mouth="frown", look_x=0.9, look_y=0.4),
}


def pose(name: str) -> DPose:
    return DPose(**POSES[name])


def render(p: QPainter, art: DrawnBofrot, dp: DPose, cx: float, feet_y: float, scale: float) -> None:
    p.save()
    p.translate(cx, feet_y)
    p.scale(scale, scale)
    art.paint(p, dp)
    p.restore()


def sheet(path: str) -> None:
    app = QApplication([])
    art = DrawnBofrot()
    cols, cell_w, cell_h = 4, 300, 330
    rows = math.ceil(len(POSES) / cols)
    img = QImage(cols * cell_w * 2, rows * cell_h * 2, QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(2)
    img.fill(QColor("#FBF7F1"))
    p = QPainter(img)
    p.setFont(QFont("Segoe UI", 13))
    for i, name in enumerate(POSES):
        x, y = (i % cols) * cell_w, (i // cols) * cell_h
        p.setPen(QColor("#5A4E45"))
        p.drawText(QRectF(x, y + 6, cell_w, 24), Qt.AlignmentFlag.AlignCenter, name)
        render(p, art, pose(name), x + cell_w / 2, y + cell_h - 30, 1.05)
    p.end()
    img.save(path)
    del app


class Preview(QWidget):
    """Plays a little routine of moves on a loop."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Drawn Bofrot preview")
        self.resize(520, 420)
        self.art = DrawnBofrot()
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)
        self.label = ""

    def pose_at(self, t: float) -> DPose:
        moves = [("breathing", 3.0), ("wave", 3.0), ("walk", 4.0), ("look around", 4.0),
                 ("jump", 2.0), ("sit down", 3.0), ("celebrate", 2.5), ("sleep", 4.0)]
        total = sum(d for _, d in moves)
        t %= total
        for name, d in moves:
            if t < d:
                self.label = name
                return getattr(self, "_" + name.replace(" ", "_"))(t, d)
            t -= d
        return DPose()

    @staticmethod
    def _breath(t: float, dp: DPose) -> DPose:
        b = math.sin(t * 2 * math.pi / 3.2)
        dp.squash *= 1 + 0.022 * b
        dp.head_dy += 1.2 * math.sin(t * 2 * math.pi / 3.2 - 0.7)
        dp.arm_l += 3 * b
        dp.arm_r += 3 * b
        dp.antenna += 3 * math.sin(t * 2 * math.pi / 3.2 - 1.4)
        dp.blink = 1.0 if (t % 3.1) < 0.12 else 0.0
        return dp

    def _breathing(self, t, d):
        return self._breath(t, DPose())

    def _wave(self, t, d):
        up = min(1, t / 0.35) * min(1, (d - t) / 0.35)
        e = 1 - (1 - up) ** 3
        wig = 18 * e * math.sin(t * 11)
        dp = DPose(arm_r=70 * e, arm_r_bend=85 * e + wig, arm_r_len=1 + 1.9 * e,
                   mouth="open" if e > 0.5 else "", head_tilt=-4 * e)
        return self._breath(t, dp)

    def _walk(self, t, d):
        ph = t * 2 * math.pi / 0.9
        s = math.sin(ph)
        dp = DPose(leg_l=26 * s, leg_r=-26 * s, leg_l_bend=15 * max(0, -s), leg_r_bend=15 * max(0, s),
                   arm_l=-22 * s, arm_r=22 * s, lift=3 * abs(math.cos(ph)), lean=3,
                   head_tilt=2 * math.sin(ph * 2), squash=1 + 0.02 * math.cos(ph * 2),
                   antenna=-8 * math.sin(ph * 2))
        return dp

    def _look_around(self, t, d):
        k = [(0.0, 0.0), (-0.8, -0.8), (0.8, 0.8), (0.0, 0.0)]
        i = min(3, int(t / (d / 4)))
        u = (t % (d / 4)) / (d / 4)
        a, b = k[i], k[min(3, i + 1)]
        e = 0.5 - 0.5 * math.cos(math.pi * min(1, u * 2.5))
        yaw = a[0] + (b[0] - a[0]) * e
        return self._breath(t, DPose(head_yaw=yaw, look_x=a[1] + (b[1] - a[1]) * e, head_tilt=-4 * yaw,
                                     antenna=-10 * yaw))

    def _jump(self, t, d):
        if t < 0.25:                                     # crouch
            u = t / 0.25
            return DPose(squash=1 - 0.14 * u, arm_l=-15 * u, arm_r=-15 * u, leg_l_bend=20 * u, leg_r_bend=20 * u)
        if t < 1.05:                                     # in the air
            u = (t - 0.25) / 0.8
            k = 1 - u
            return DPose(lift=60 * 4 * u * (1 - u), squash=1.1 - 0.1 * u, arm_l=80 * k, arm_r=80 * k,
                         arm_l_bend=55 * k, arm_r_bend=55 * k, arm_l_len=1 + 1.4 * k, arm_r_len=1 + 1.4 * k,
                         face="squint", leg_l=-10, leg_r=-10, leg_l_bend=30, leg_r_bend=30,
                         antenna=-25 * (1 - u))
        u = min(1, (t - 1.05) / 0.5)                     # land, squash, wobble
        return DPose(squash=1 - 0.16 * math.exp(-u * 5) * math.cos(u * 14), antenna=18 * math.exp(-u * 4) * math.sin(u * 18))

    def _sit_down(self, t, d):
        e = min(1, t / 0.6) * min(1, (d - t) / 0.6)
        e = 0.5 - 0.5 * math.cos(math.pi * e)
        return self._breath(t, DPose(sit=e, arm_l=10 * e, arm_r=10 * e, arm_l_bend=50 * e, arm_r_bend=50 * e,
                                     face="closed" if e > 0.6 else "oval", mouth="smile" if e > 0.6 else ""))

    def _celebrate(self, t, d):
        h = abs(math.sin(t * math.pi / 0.62))
        w = 12 * math.sin(t * 15)
        return DPose(lift=30 * h, arm_l=75, arm_r=75, arm_l_bend=70 + w, arm_r_bend=70 - w, arm_l_len=3.0,
                     arm_r_len=3.0, face="squint", mouth="open", squash=1 + 0.06 * h, leg_l=12 * h, leg_r=12 * h)

    def _sleep(self, t, d):
        e = min(1, t / 0.9) * min(1, (d - t) / 0.6)
        e = 0.5 - 0.5 * math.cos(math.pi * e)
        dp = DPose(lie=e, arm_l=20 * e, arm_r=20 * e, arm_l_bend=30 * e, arm_r_bend=30 * e,
                   head_tilt=62 * e, face="closed", leg_l=10 * e, leg_r=10 * e)
        dp.squash = 1 + 0.03 * math.sin(t * 2 * math.pi / 4)
        return dp

    def paintEvent(self, _e) -> None:
        t = self.clock.elapsed() / 1000
        dp = self.pose_at(t)
        dp.face_time = t
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#FBF7F1"))
        render(p, self.art, dp, self.width() / 2, self.height() - 70, 1.2)
        p.setPen(QColor("#5A4E45"))
        p.setFont(QFont("Segoe UI", 12))
        p.drawText(QRectF(0, 10, self.width(), 24), Qt.AlignmentFlag.AlignCenter, self.label)
        p.end()


if __name__ == "__main__":
    if "--sheet" in sys.argv:
        sheet(sys.argv[sys.argv.index("--sheet") + 1])
    else:
        app = QApplication([])
        w = Preview()
        w.show()
        app.exec()
