"""BofrotApp wires the window, tray, menu and settings together."""
from __future__ import annotations

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from data.settings import Settings
from ui.menu import BofrotMenu
from ui.pet_window import PetWindow
from ui.tray import Tray, make_icon


class BofrotApp:
    def __init__(self, qapp: QApplication) -> None:
        self.qapp = qapp
        self.settings = Settings()

        icon = make_icon()
        qapp.setWindowIcon(icon)

        self.pet = PetWindow(self.settings.size_px)
        self.pet.moved.connect(self._save_anchor)
        self.pet.context_menu_requested.connect(self._show_menu)

        self.menu = BofrotMenu(self)
        self.tray = Tray(icon, self.menu, self.toggle_visible)

        self.pet.move_anchor_to(self._start_anchor())
        self.pet.show()
        self.tray.show()
        qapp.aboutToQuit.connect(self._on_quit)

    def _start_anchor(self) -> QPoint:
        saved = self.settings.get("position")
        if isinstance(saved, list) and len(saved) == 2:
            return self.pet.clamp_anchor(QPoint(int(saved[0]), int(saved[1])))
        return self.pet.default_anchor()

    def _save_anchor(self, anchor: QPoint) -> None:
        self.settings.set("position", [anchor.x(), anchor.y()])

    def _show_menu(self, pos: QPoint) -> None:
        self.menu.popup(pos)

    # ----- actions (menu, tray, and later commands) ------------------------
    def toggle_visible(self) -> None:
        if self.pet.isVisible():
            self.pet.hide()
        else:
            self.pet.show()
            self.pet.raise_()

    def set_mode(self, mode: str) -> None:
        self.settings.set("mode", mode)

    def quit(self) -> None:
        self.qapp.quit()

    def _on_quit(self) -> None:
        # Qt has already closed the windows by now, but pos() is still valid.
        a = self.pet.anchor()
        self.settings.set("position", [a.x(), a.y()], save=False)
        self.settings.save()
        self.tray.hide()
