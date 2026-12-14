"""BofrotApp wires the window, tray, menu and settings together."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication

from character.animator import Animator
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
        self.animator = Animator(self.pet.anchor, lambda: self.pet.scale)
        self.pet.pose = self.animator.pose
        self.pet.effects = self.animator.effects
        self.pet.clock = self.animator.now
        self.animator.frame.connect(lambda: self.pet.show_frame(self.animator.cache_key))

        self.pet.pressed.connect(lambda: self.animator.squish(0.7))
        self.pet.drag_started.connect(lambda: self.animator.set_dragging(True))
        self.pet.moved.connect(self._dropped)
        self.pet.context_menu_requested.connect(self._show_menu)

        self.menu = BofrotMenu(self)
        self.tray = Tray(icon, self.menu, self.toggle_visible)

        self.pet.move_anchor_to(self._start_anchor())
        self.pet.show()
        self.tray.show()
        self.animator.start()
        QTimer.singleShot(350, lambda: self.animator.hop(30))  # hello hop
        qapp.aboutToQuit.connect(self._on_quit)

    def _start_anchor(self) -> QPoint:
        saved = self.settings.get("position")
        if isinstance(saved, list) and len(saved) == 2:
            return self.pet.clamp_anchor(QPoint(int(saved[0]), int(saved[1])))
        return self.pet.default_anchor()

    def _dropped(self, anchor: QPoint) -> None:
        self.animator.set_dragging(False)
        self.settings.set("position", [anchor.x(), anchor.y()])

    def _show_menu(self, pos: QPoint) -> None:
        self.menu.popup(pos)

    # ----- actions (menu, tray, and later commands) ------------------------
    def toggle_visible(self) -> None:
        if self.pet.isVisible():
            self.pet.hide()
            self.animator.stop()          # no frames while hidden
        else:
            self.pet.show()
            self.pet.raise_()
            self.animator.start()

    def hop(self) -> None:
        self.animator.hop()

    def try_expression(self, name: str) -> None:
        """Show an expression for a few seconds (menu preview until commands exist)."""
        hold = None if name in ("neutral",) else 6.0
        self.animator.express(name, hold=hold)
        if name == "celebrating":
            self.animator.hop()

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
