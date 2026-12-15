"""Desktop test for the AI-animated frames in assets/anim/.

A frameless, see-through, always-on-top Bofrot plays the idle clip as a
loop (forwards then backwards). Click him to wave; drag to move; right-click
or Esc to close.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

ROOT = Path(__file__).resolve().parent.parent / "assets" / "anim"
FPS = 12
SCALE = 0.75


def load(name: str) -> list[QPixmap]:
    return [QPixmap(str(p)) for p in sorted((ROOT / name).glob("*.png"))]


class AnimPreview(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        idle = load("idle")
        self.clips = {"idle": idle + idle[-2:0:-1], "wave": load("wave")[18:62]}
        # playback speed per clip (1.0 = as generated)
        self.speed = {"idle": 1.6, "wave": 1.7}
        w = max(p.width() for c in self.clips.values() for p in c)
        h = max(p.height() for c in self.clips.values() for p in c)
        self.resize(int(w * SCALE), int(h * SCALE))
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.move(geo.right() - self.width() - 60, geo.bottom() - self.height())
        self.clip, self.i = "idle", 0.0
        self._press: QPoint | None = None
        self._dragged = False
        t = QTimer(self); t.timeout.connect(self.tick); t.start(1000 // FPS)

    def tick(self) -> None:
        self.i += self.speed[self.clip]
        if self.i >= len(self.clips[self.clip]):
            self.clip, self.i = "idle", 0.0
        self.update()

    def play(self, name: str) -> None:
        self.clip, self.i = name, 0.0
        self.update()

    def paintEvent(self, _e) -> None:
        pm = self.clips[self.clip][int(self.i)]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = pm.width() * SCALE, pm.height() * SCALE
        # Anchor at bottom centre so clips of different widths line up.
        p.drawPixmap(int((self.width() - w) / 2), int(self.height() - h), int(w), int(h), pm)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.RightButton:
            self.close(); return
        self._press = e.globalPosition().toPoint() - self.pos()
        self._dragged = False

    def mouseMoveEvent(self, e) -> None:
        if self._press is not None:
            self._dragged = True
            self.move(e.globalPosition().toPoint() - self._press)

    def mouseReleaseEvent(self, e) -> None:
        if self._press is not None and not self._dragged:
            self.play("wave")
        self._press = None

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = AnimPreview(); w.show()
    sys.exit(app.exec())
