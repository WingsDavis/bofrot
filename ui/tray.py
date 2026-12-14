"""System tray icon."""
from __future__ import annotations

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from character.renderer import BofrotRenderer


def make_icon() -> QIcon:
    r = BofrotRenderer()
    icon = QIcon()
    for px in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(r.render_icon(px))
    return icon


class Tray(QSystemTrayIcon):
    def __init__(self, icon: QIcon, menu: QMenu, on_click) -> None:
        super().__init__(icon)
        self.setToolTip("Bofrot")
        self.setContextMenu(menu)
        self.activated.connect(
            lambda reason: on_click() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
        )
