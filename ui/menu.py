"""The menu shared by the tray icon and Bofrot's right-click."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from character.expressions import NAMES

if TYPE_CHECKING:
    from app import BofrotApp

ACCESSORIES = ["Sunglasses", "Beanie", "Headphones", "Bow tie", "Cap", "Round glasses"]


class BofrotMenu(QMenu):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__()
        self._app = app

        self.show_action = QAction("Hide Bofrot", self)
        self.show_action.triggered.connect(app.toggle_visible)
        self.addAction(self.show_action)
        chat = self.addAction("Chat with Bofrot…", app.open_chat)
        chat.setShortcut("Ctrl+Shift+B")             # shown as a hint; the real hotkey is global
        chat.setShortcutVisibleInContextMenu(True)
        self.addAction("Hop!", app.hop)
        expr_menu = self.addMenu("Try an expression")
        for name in NAMES:
            expr_menu.addAction(name.capitalize(), lambda n=name: app.try_expression(n))
        self.addSeparator()

        mode_group = QActionGroup(self)
        self.mode_actions: dict[str, QAction] = {}
        for key, label in (("chill", "Chill mode"), ("sass", "Sass mode")):
            act = QAction(label, self, checkable=True)
            act.triggered.connect(lambda _=False, k=key: app.switch_mode(k))
            mode_group.addAction(act)
            self.addAction(act)
            self.mode_actions[key] = act

        acc_menu = self.addMenu("Accessories")
        for name in ACCESSORIES:
            act = acc_menu.addAction(name)
            act.setEnabled(False)  # drawn in stage 12
        acc_menu.setToolTipsVisible(True)

        settings = self.addAction("Settings…")
        settings.setEnabled(False)  # settings window comes in stage 12
        self.addSeparator()
        self.addAction("Quit", app.quit)

        self.aboutToShow.connect(self.refresh)

    def refresh(self) -> None:
        self.show_action.setText("Hide Bofrot" if self._app.pet.isVisible() else "Show Bofrot")
        mode = self._app.settings.get("mode")
        if mode in self.mode_actions:
            self.mode_actions[mode].setChecked(True)
