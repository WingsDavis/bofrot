"""BofrotApp wires the window, tray, menu and settings together."""
from __future__ import annotations

import threading
import webbrowser
from datetime import datetime
from typing import Callable

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication

from brain.commands import CommandHandler, Reply
from brain.lines import pick
from character import rig as R
from character.animator import Animator
from data.memory import Memory
from data.settings import Settings
from features import sound
from features.stores import Features
from ui.bubble import SpeechBubble
from ui.card import ListCard
from ui.chat_input import ChatInput
from ui.hotkeys import Hotkeys
from ui.menu import BofrotMenu
from ui.pet_window import PetWindow
from ui.tray import Tray, make_icon

CHAT_HOTKEY = "ctrl+shift+b"
ALERT_GROW = 1.25          # how much bigger he gets when a reminder goes off
ALERT_HOP_MS = 1700        # he bounces this often until you click the reminder
ALERT_HOPS = 18            # ...for about half a minute, then waits quietly


class BofrotApp:
    def __init__(self, qapp: QApplication) -> None:
        self.qapp = qapp
        self.settings = Settings()
        self.memory = Memory()
        self.features = Features.load()
        self.commands = CommandHandler(self.memory, lambda: self.settings.get("mode"),
                                       features=self.features)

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
        self.bubble.dismissed.connect(self._end_alert)
        self.card = ListCard()
        self.chat = ChatInput()
        self.chat.submitted.connect(self.handle_text)
        self._say_id = 0
        self._after_talk: tuple = (None, 0.0, None, 0)

        # Reminders: one timer, aimed at the next one due (checked at least
        # once a minute so a sleeping PC or clock change can't make it miss).
        self._reminder_timer = QTimer(self.pet)
        self._reminder_timer.setSingleShot(True)
        self._reminder_timer.timeout.connect(self._check_reminders)
        self._alert_timer = QTimer(self.pet)
        self._alert_timer.timeout.connect(self._alert_hop)
        self._alert_hops = 0
        self._alerting = False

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
        QTimer.singleShot(1500, lambda: self._check_reminders(missed=True))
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
            self._end_alert()
            self.bubble.hide_now()
            self.card.hide()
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
            then: Callable[[], None] | None = None, then_ms: int = 0, alert: bool = False) -> None:
        """Bofrot says `text` in his bubble, animating "talking" while it types.

        lead: expression flashed first (e.g. surprised when poked).
        expression/hold: shown for `hold` s once the line is typed out.
        then: called `then_ms` after the line is typed out.
        """
        if not text:
            return
        if not self.pet.isVisible():
            self.toggle_visible()
        if self._alerting and not alert:
            self._end_alert()              # talking to him counts as seeing the reminder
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
        self.act(self.commands.handle(text))

    def act(self, reply: Reply) -> None:
        """Carry out a reply: say it, and do whatever it asks."""
        if reply.action and reply.action.startswith("mode:"):
            self.set_mode(reply.action.split(":", 1)[1])
        if reply.hop:
            self.animator.hop(30)
        if reply.reminders_changed:
            self._schedule_reminders()
        if reply.action == "quit":
            self.chat.close_box()
            self.say(reply.text, reply.expression, hold=5.0, then=self.quit, then_ms=1600)
            return
        self.say(reply.text, reply.expression, hold=6.0 if reply.card else 4.0)
        if reply.card:
            self._follow()
            self.card.show_card(reply.card)
        else:
            self.card.hide()
        if reply.url:
            url = reply.url
            # Starting the browser can take a moment: keep it off the UI thread.
            QTimer.singleShot(700, lambda: threading.Thread(target=webbrowser.open, args=(url,),
                                                            daemon=True).start())

    # ----- reminders ---------------------------------------------------------
    def _schedule_reminders(self) -> None:
        nxt = self.features.reminders.next_due()
        if nxt is None:
            self._reminder_timer.stop()
            return
        ms = (nxt - datetime.now()).total_seconds() * 1000
        self._reminder_timer.start(int(min(max(ms, 0), 60_000)))

    def _check_reminders(self, missed: bool = False) -> None:
        due = self.features.reminders.pop_due(datetime.now())
        if due:
            self._fire_reminders(due, missed)
        self._schedule_reminders()

    def _fire_reminders(self, items: list[dict], missed: bool) -> None:
        """He bounces, dings, gets bigger, and the bubble stays until clicked."""
        lines = [self.commands.productivity.fired_text(r, missed) for r in items[:1]]
        if len(items) > 1:
            lines.append("Also: " + "; ".join(r["text"] for r in items[1:]))
        self.card.hide()
        self.say("\n".join(lines), "excited", hold=60.0, lead="surprised", sticky=True, alert=True)
        self._alerting = True
        self.animator.set_grow(ALERT_GROW)
        self._follow()
        if self.settings.get("sounds"):
            sound.ding()
        self._alert_hops = 0
        self._alert_hop()
        self._alert_timer.start(ALERT_HOP_MS)

    def _alert_hop(self) -> None:
        self._alert_hops += 1
        if self._alert_hops > ALERT_HOPS:
            self._alert_timer.stop()            # keep the bubble up, stop bouncing
            return
        self.animator.hop(34)

    def _end_alert(self) -> None:
        if not self._alerting:
            return
        self._alerting = False
        self._alert_timer.stop()
        self.animator.set_grow(1.0)
        self.animator.express(self.animator.base_expression)
        QTimer.singleShot(300, self._follow)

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
        g = ALERT_GROW if self._alerting else 1.0
        head = QPoint(a.x() + round(R.FACE_X * s * g), a.y() + round(R.EYE_CY * s * g))
        self.bubble.point_at(self.pet.head_top(g), head, round(82 * s * g))
        self.chat.follow(a, round(85 * s), round(R.CHAR_HEIGHT * s))
        self.card.follow(a, round(85 * s * g),
                         self.bubble.frameGeometry() if self.bubble.isVisible() else None)

    def _on_quit(self) -> None:
        # Qt has already closed the windows by now, but pos() is still valid.
        a = self.pet.anchor()
        self.settings.set("position", [a.x(), a.y()], save=False)
        self.settings.save()
        self.hotkeys.unregister_all()
        self.bubble.hide_now()
        self.card.hide()
        self.tray.hide()
