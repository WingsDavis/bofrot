"""The icons on a Mac's desktop, through Finder. macOS asks once whether Bofrot may control Finder.

Finder gives the middle of each icon in points; the rest of the app wants the top left of its
cell in physical pixels, so that's converted here. Files are never touched, only positions.
"""
from __future__ import annotations

import plistlib
import re
from pathlib import Path

from PySide6.QtGui import QGuiApplication

from mac import system

LIST = '''with timeout of 5 seconds
tell application "Finder"
set out to ""
repeat with i in (get items of desktop)
set p to desktop position of i
set out to out & (item 1 of p) & "," & (item 2 of p) & "," & (name of i) & linefeed
end repeat
return out
end tell
end timeout'''
MOVE = '''with timeout of 5 seconds
tell application "Finder"
set i to item NAME of desktop
set desktop position of i to {X, Y}
set p to desktop position of i
return ((item 1 of p) as text) & "," & (item 2 of p)
end tell
end timeout'''


def parse(text: str) -> list[tuple[str, int, int]]:
    """[(name, x, y)] from what LIST prints."""
    found = []
    for line in text.splitlines():
        m = re.match(r"(-?\d+),(-?\d+),(.+)$", line)
        if m:
            found.append((m.group(3), int(m.group(1)), int(m.group(2))))
    return found


class MacDesktop:
    snaps = False                   # an icon stays where it's put: no need to keep hold of it

    def __init__(self) -> None:
        self.k = QGuiApplication.primaryScreen().devicePixelRatio()
        prefs = system.run("/usr/bin/defaults", "export", "com.apple.finder", "-", timeout=3)
        try:
            self._prefs = plistlib.loads(prefs.encode()).get("DesktopViewSettings", {}) if prefs else {}
        except (plistlib.InvalidFileException, ValueError):
            self._prefs = {}
        self._view = self._prefs.get("IconViewSettings", {})
        self._windows: list | None = None

    @property
    def auto_arranged(self) -> bool:
        """Sorted or in stacks: Finder would put a moved icon straight back."""
        return (self._view.get("arrangeBy", "none") not in ("none", "grid")
                or self._prefs.get("GroupBy", "None") not in ("None", ""))

    def icon_size(self) -> int:
        return round(float(self._view.get("iconSize", 64)) * self.k)

    def spacing(self) -> tuple[int, int]:
        size, gap = float(self._view.get("iconSize", 64)), float(self._view.get("gridSpacing", 54))
        return round((size + gap * .9) * self.k), round((size + 16 + gap * .6) * self.k)

    def origin(self) -> tuple[int, int]:
        return 0, 0

    def in_sight(self, x: int, y: int) -> bool:
        if self._windows is None:
            self._windows = [system.box_of(w) for w in system.on_screen()]
        return not any(a <= x / self.k < c and b <= y / self.k < d for a, b, c, d in self._windows)

    def hideaway(self) -> tuple[int, int]:
        """Finder won't put an icon off the screen, so it's tucked into the bottom right corner: the
        name is below the edge and only a sliver shows."""
        area = QGuiApplication.primaryScreen().geometry()
        return self._corner(area.width() - 1, area.height() - 1)

    def _corner(self, x: float, y: float) -> tuple[int, int]:
        return round(x * self.k - self.spacing()[0] / 2), round(y * self.k - 3 - self.icon_size() / 2)

    def icons(self) -> list:
        from features.desktop_icons import Icon
        out = system.script(LIST)
        if out is None:
            raise OSError("Finder said no")
        desk, found = Path.home() / "Desktop", []
        for name, x, y in parse(out):
            path = desk / name.replace("/", ":")
            key = str(path) if path.exists() else f"/Volumes/{name}"
            found.append(Icon(key, name.removesuffix(".app"), *self._corner(x, y)))
        return found

    def move(self, key: str, x: int, y: int) -> tuple[int, int] | None:
        cx = round((x + self.spacing()[0] / 2) / self.k)
        cy = round((y + 3 + self.icon_size() / 2) / self.k)
        where = MOVE.replace("{X, Y}", f"{{{cx}, {cy}}}")
        out = system.script(where.replace("NAME", system.quoted(Path(key).name.replace(":", "/")), 1))
        m = re.match(r"(-?\d+),(-?\d+)$", out or "")
        return self._corner(int(m.group(1)), int(m.group(2))) if m else None
