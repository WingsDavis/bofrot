"""The menu shared by the tray icon and Bofrot's right-click."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu
from data.computer import words

from brain.reply import Reply
from character.expressions import NAMES

if TYPE_CHECKING:
    from app import BofrotApp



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
        self.feed_action = self.addAction("Feed him a bofrot", app.feed)
        self.addAction("Read his diary", app.show_diary)
        self.addAction("Tidy my desktop…", app.offer_tidy)
        text = self.addMenu("Highlighted text")
        for label, what in (("Read it out loud", "read"), ("Translate it", "translate"), ("Sum it up", "summarise"),
                            ("Explain it", "explain"), ("Save it", "save"), ("My saved clips", "clips")):
            text.addAction(label, lambda w=what: app.text.asked(w))
        games = self.addMenu("Play a game")
        games.addAction("Rock, paper, scissors", lambda: app.start_game("rps"))
        games.addAction("Catch Bofrot", lambda: app.start_game("catch"))
        games.addAction("Typing race", lambda: app.start_game("typing"))
        self.level_action = self.addAction("Level and streak", app.show_streak)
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

        self.addAction("AI brain…", app.open_ai_settings)
        self.voice_menu = self.addMenu("Voice")
        self.voice_menu.aboutToShow.connect(self._build_voice_menu)

        self.addAction("Settings…", app.open_settings)
        self.addSeparator()
        self.addAction("Quit", app.quit)

        self.aboutToShow.connect(self.refresh)

    def _build_voice_menu(self) -> None:
        """Rebuilt each time it opens, so it shows the current voices and settings."""
        app, m = self._app, self.voice_menu
        voice, s = app.voice, app.settings
        m.clear()
        speak = m.addAction("Speak out loud")
        speak.setCheckable(True)
        speak.setChecked(bool(s.get("voice_out")) and voice.speaker.available)
        speak.setEnabled(voice.speaker.available)
        speak.triggered.connect(lambda on: app.act(Reply("", "happy" if on else None,
                                                         "voice:on" if on else "voice:off",
                                                         line="voice_on" if on else "voice_off")))
        if voice.speaker.voices:
            m.addSeparator()
            group = QActionGroup(m)
            current = s.get("voice_id") or voice.speaker.voices[0].id
            for v in voice.speaker.voices:
                act = m.addAction(v.name)
                act.setCheckable(True)
                act.setChecked(v.id == current)
                group.addAction(act)
                act.triggered.connect(lambda _=False, n=v.name.lower().split()[0]: app.act(
                    Reply("", "happy", f"voice:use:{n}", line="voice_changed")))
        m.addSeparator()
        speed = m.addMenu("Speed")
        group = QActionGroup(speed)
        rate = s.get("voice_rate")
        from voice.controller import RATES
        for label, value in RATES.items():
            act = speed.addAction(label)
            act.setCheckable(True)
            act.setChecked(abs((rate or 0) - value) < 13)
            group.addAction(act)
            act.triggered.connect(lambda _=False, r=value: (app.voice.set_rate(r),
                                                            app.say("How's this speed?", "happy")))
        m.addSeparator()
        learn = m.addAction("Teach him how you say it\u2026")
        learn.triggered.connect(lambda: app.act(Reply("", "listening", "wake:learn", line="wake_learn")))
        wake = m.addAction("Listen for \u201cHey Bofrot\u201d")
        wake.setCheckable(True)
        wake.setChecked(bool(s.get("wake_word")))
        wake.triggered.connect(lambda on: app.act(Reply("", "listening" if on else None,
                                                        "wake:on" if on else "wake:off",
                                                        line="wake_on" if on else "wake_off")))
        convo = m.addAction("Conversation mode (keep listening after answers)")
        convo.setCheckable(True)
        convo.setChecked(bool(s.get("conversation")))
        convo.triggered.connect(lambda on: app.act(Reply("", "happy" if on else None,
                                                         "convo:on" if on else "convo:off",
                                                         line="convo_on" if on else "convo_off")))
        ptt = m.addAction(words("Hold Ctrl+Space to talk" if voice.ptt_ok else "Ctrl+Space is taken by another app"))
        ptt.setEnabled(False)

    def refresh(self) -> None:
        self.show_action.setText("Hide Bofrot" if self._app.pet.isVisible() else "Show Bofrot")
        self.feed_action.setText(f"Feed him a bofrot (hunger {self._app.hunger.percent}%)")
        st = self._app.streaks
        self.level_action.setText(f"Level {st.level} {st.title} · {st.current_streak()}-day streak")
        mode = self._app.settings.get("mode")
        if mode in self.mode_actions:
            self.mode_actions[mode].setChecked(True)
