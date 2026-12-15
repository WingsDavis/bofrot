"""v2: "Tidy your desktop?" - the plan, shown before anything moves.

Each folder he'd make is a checkbox (with how many files and a few names;
hover for the full list). Only what's ticked is moved, and only when you
click "Tidy up".
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class TidyDialog(QDialog):
    def __init__(self, groups: dict[str, list[str]], on_tidy: Callable[[dict[str, list[str]]], None]) -> None:
        super().__init__(None)
        self.setWindowTitle("Tidy your desktop?")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(440)
        self._groups, self._on_tidy = groups, on_tidy
        total = sum(len(v) for v in groups.values())

        title = QLabel("Tidy your desktop?")
        f = QFont("Segoe UI", 12)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        intro = QLabel(f"I found {total} loose files on your desktop. I'd move them into these folders "
                       "on your desktop. Nothing gets deleted, shortcuts and folders stay where they are, "
                       "and you can say \"undo tidy\" to put everything back.")
        intro.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(intro)
        self._boxes: dict[str, QCheckBox] = {}
        for cat, names in groups.items():
            preview = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
            box = QCheckBox(f"{cat}  ({len(names)}):  {preview}")
            box.setChecked(True)
            box.setToolTip("\n".join(names))
            self._boxes[cat] = box
            layout.addWidget(box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        later = QPushButton("Not now")
        later.clicked.connect(self.reject)
        self.go = QPushButton("Tidy up")
        self.go.setDefault(True)
        self.go.clicked.connect(self._tidy)
        buttons.addWidget(later)
        buttons.addWidget(self.go)
        layout.addLayout(buttons)

    def chosen(self) -> dict[str, list[str]]:
        return {cat: self._groups[cat] for cat, box in self._boxes.items() if box.isChecked()}

    def _tidy(self) -> None:
        chosen = self.chosen()
        self.accept()
        if chosen:
            self._on_tidy(chosen)
