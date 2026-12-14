"""BofrotApp wires the window, tray, menu and settings together."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication

from brain.commands import CommandHandler
from brain.lines import pick
from character import rig as R
from character.animator import Animator
from data.memory import Memory
from data.settings import Settings
from ui.bubble import SpeechBubble
from ui.chat_input import ChatInput
from ui.hotkeys import Hotkeys
from ui.menu import BofrotMenu
from ui.pet_window import PetWindow
from ui.tray import Tray, make_icon

CHAT_HOTKEY = "ctrl+shift+b"


class BofrotApp:
    def __init__(self, qapp: QApplication) -> None:
        self.qapp = qapp
        self.settings = Settings()
        self.memory = Memory()
        self.commands = CommandHandler(self.memory, lambda: self.settings.get("mode"))

        icon = make_icon()
        qapp.setWindowIcon(icon)

        self.pet = PetWindow(self.settings.size_px)
        self.animator = Animator(self.pet.anchor, lambda: self.pet.scale)
        self.pet.pose = self.animator.pose
        self.pet.effects = self.animator.effects
        self.pet.clock = self.animator.now
        self.animator.frame.connect(lambda: self.pet.show_frame(self.animator.cache_key))

        self.pet.pressed.connect(lambda: self.animator.squish(0.7))
        self.pet.clicked.connect(self._clicked)
        self.pet.double_clicked.connect(self.open_chat)
        self.pet.geometry_moved.connect(self._follow)
        self.pet.drag_started.connect(lambda: self.animator.set_dragging(True))
        self.pet.moved.connect(self._dropped)
        self.pet.context_menu_requested.connect(self._show_menu)

        # Talking: the bubble types, he animates "talking", then shows the
        # reply's expression. A newer line always replaces an older one.
        self.bubble = SpeechBubble()
        self.bubble.typing_finished.connect(self._done_talking)
        self.chat = ChatInput()
        self.chat.submitted.connect(self.handle_text)
        self._say_id = 0
        self._after_talk: tuple = (None, 0.0, None, 0)

        self.hotkeys = Hotkeys()
        self.hotkeys.register(CHAT_HOTKEY, self.toggle_chat)

        self.menu = BofrotMenu(self)
        self.tray = Tray(icon, self.menu, self.toggle_visible)

        self.pet.move_anchor_to(self._start_anchor())
        self._follow()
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
            self.bubble.hide_now()
            self.chat.close_box()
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

    def switch_mode(self, mode: str) -> None:
        """Menu/tray switch: change mode and announce it in the new voice."""
        if mode == self.settings.get("mode"):
            return
        self.set_mode(mode)
        self.say(pick("mode_on", mode, name=self.memory.name or "friend"),
                 "smug" if mode == "sass" else "chill")

    def quit(self) -> None:
        self.qapp.quit()

    # ----- talking ---------------------------------------------------------
    def say(self, text: str, expression: str | None = None, hold: float = 4.0,
            lead: str | None = None, sticky: bool = False,
            then: Callable[[], None] | None = None, then_ms: int = 0) -> None:
        """Bofrot says `text` in his bubble, animating "talking" while it types.

        lead: expression flashed first (e.g. surprised when poked).
        expression/hold: shown for `hold` s once the line is typed out.
        then: called `then_ms` after the line is typed out.
        """
        if not text:
            return
        if not self.pet.isVisible():
            self.toggle_visible()
        self._say_id += 1
        sid = self._say_id
        self._after_talk = (expression, hold, then, then_ms)
        if lead:
            self.animator.express(lead, hold=3.0)
            QTimer.singleShot(550, lambda: self._start_talking(sid, text, sticky))
        else:
            self._start_talking(sid, text, sticky)

    def _start_talking(self, sid: int, text: str, sticky: bool) -> None:
        if sid != self._say_id:
            return                         # a newer line took over
        self._follow()
        self.bubble.say(text, sticky)
        self.animator.express("talking")

    def _done_talking(self) -> None:
        expression, hold, then, then_ms = self._after_talk
        self._after_talk = (None, 0.0, None, 0)
        if expression:
            self.animator.express(expression, hold=hold)
        elif self.animator.expression.name == "talking":
            self.animator.express(self.animator.base_expression)
        if then:
            QTimer.singleShot(then_ms, then)

    def handle_text(self, text: str) -> None:
        """Typed (and later spoken) input goes through the command handler."""
        reply = self.commands.handle(text)
        if reply.action and reply.action.startswith("mode:"):
            self.set_mode(reply.action.split(":", 1)[1])
        if reply.hop:
            self.animator.hop(30)
        if reply.action == "quit":
            self.chat.close_box()
            self.say(reply.text, reply.expression, hold=5.0, then=self.quit, then_ms=1600)
            return
        self.say(reply.text, reply.expression)

    def _clicked(self) -> None:
        self.say(pick("click", self.settings.get("mode")), lead="surprised")

    def open_chat(self) -> None:
        if not self.pet.isVisible():
            self.toggle_visible()
        self._follow()
        self.chat.open_box()

    def toggle_chat(self) -> None:
        if self.chat.isVisible() and self.chat.isActiveWindow():
            self.chat.close_box()
        else:
            self.open_chat()

    def _follow(self) -> None:
        """Keep the bubble and chat box next to Bofrot wherever he goes."""
        a = self.pet.anchor()
        s = self.pet.scale
        head = QPoint(a.x() + round(R.FACE_X * s), a.y() + round(R.EYE_CY * s))
        self.bubble.point_at(self.pet.head_top(), head, round(82 * s))
        self.chat.follow(a, round(85 * s), round(R.CHAR_HEIGHT * s))

    def _on_quit(self) -> None:
        # Qt has already closed the windows by now, but pos() is still valid.
        a = self.pet.anchor()
        self.settings.set("position", [a.x(), a.y()], save=False)
        self.settings.save()
        self.hotkeys.unregister_all()
        self.bubble.hide_now()
        self.tray.hide()
