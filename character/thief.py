"""v2: he knows where your desktop icons are, and can't keep his hands off them.

  steal  sneaks under an icon, snatches it (it's really gone from its place), carries it
         across the screen on his head, puts it down somewhere new, and brings it back
         where it was a few minutes later
  hide   behind a real icon or folder, peeking over the top (used by hide and seek)
  find   "where's the essay folder?": walks over and points it out
  move   "move Chrome to the top right": carries it there, for good

He only changes where an icon sits (features/desktop_icons.py); files are never touched.
Every icon he borrows is written down first, so it goes home even if he's closed halfway.
If Windows is auto-arranging the icons, or you've switched moving off, he just pretends.
"""
from __future__ import annotations

import math
import random
import re
import time
from pathlib import PurePath
from typing import TYPE_CHECKING, Callable

from PySide6.QtCore import QFileInfo, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFileIconProvider, QWidget

from brain.lines import pick
from character import improv
from character.effects import Loot
from character.walker import SPEED
from features import desktop_icons as D

if TYPE_CHECKING:
    from app import BofrotApp

FLY_S = 0.75
SNEAK_MAX_S = 7.0
WATCH_MS = 150
LEFT_FOR_S = (120, 300)      # how long a stolen icon stays in its new place
HOLD_MS = 90                 # Windows snaps a moved icon to its grid after 0.3 s: keep hold of it
AWAY = 3000                  # this far past the right edge while it's on his head
MAX_NAME = 24
WHERE = {"top": 0.0, "bottom": 1.0, "left": 0.0, "right": 1.0}


def label(name: str) -> str:
    """How he'd say it: no extension, no "- Shortcut", no braces (lines are templates), not too long."""
    name = re.sub(r"\.(?:lnk|url)$", "", name, flags=re.I)
    if re.fullmatch(r"\.[A-Za-z0-9]{1,5}", PurePath(name).suffix):
        name = PurePath(name).stem
    name = re.sub(r"\s*-\s*shortcut$", "", name, flags=re.I)
    name = re.sub(r"[{}_]+", " ", name).strip() or "thing"
    return name if len(name) <= MAX_NAME else name[:MAX_NAME - 3].rstrip() + "..."


def place(where: str) -> tuple[float, float]:
    """"top right" -> fractions across and down the desktop."""
    words = re.split(r"[ -]+", where.lower())
    x = next((WHERE[w] for w in words if w in ("left", "right")), .5)
    y = next((WHERE[w] for w in words if w in ("top", "bottom")), .5)
    return x, y


def picture(icon: D.Icon | None) -> QPixmap:
    """The icon's image (asks Windows what it looks like; doesn't open the file)."""
    if icon is not None:
        provider = QFileIconProvider()
        kind = QFileIconProvider.IconType.Trashcan if icon.key.startswith("::{645FF040") else \
            QFileIconProvider.IconType.Computer
        found = provider.icon(kind) if icon.key.startswith("::") else provider.icon(QFileInfo(icon.key))
        image = found.pixmap(96, 96)
        if not image.isNull():
            return image
    return paper()


def paper() -> QPixmap:
    """Something to carry when an icon can't be read."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    page = QPainterPath()
    page.addRoundedRect(QRectF(13, 5, 38, 54), 4, 4)
    p.setPen(QPen(QColor(70, 70, 80), 2.5))
    p.setBrush(QColor(252, 252, 252))
    p.drawPath(page)
    p.setPen(QPen(QColor(150, 160, 180), 3))
    for y in (20, 30, 40):
        p.drawLine(21, y, 43, y)
    p.end()
    return pm


class FlyingIcon(QWidget):
    """The icon in mid-air, between the desktop and him."""

    def __init__(self, image: QPixmap, size: int) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.image, self.angle, self.size_px = image, 0.0, size
        self.setFixedSize(int(size * 1.5), int(size * 1.5))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(self.angle)
        s = self.size_px
        p.drawPixmap(QRectF(-s / 2, -s / 2, s, s), self.image, QRectF(self.image.rect()))
        p.end()

    def put(self, at: QPointF, angle: float) -> None:
        self.angle = angle
        self.move(round(at.x() - self.width() / 2), round(at.y() - self.height() / 2))
        self.update()


class Ring(QWidget):
    """A pulsing circle round an icon: "this one"."""

    def __init__(self, at: QPointF, size: int) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setFixedSize(size, size)
        self.move(round(at.x() - size / 2), round(at.y() - size / 2))
        self._t0 = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pulse)
        self._timer.start(33)

    def _pulse(self) -> None:
        if time.monotonic() - self._t0 > 4:
            self.close()
        else:
            self.update()

    def paintEvent(self, _e) -> None:
        t = time.monotonic() - self._t0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(min(1.0, max(0.0, 4 - t) * 2))
        p.setPen(QPen(QColor(247, 145, 61), 5))
        gap = 5 + 9 * (.5 + .5 * math.sin(t * 6))
        p.drawEllipse(QRectF(gap, gap, self.width() - 2 * gap, self.height() - 2 * gap))
        p.end()


class Thief:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.look: Callable[[], D.Desktop | None] = D.desktop      # (tests swap in a pretend desktop)
        self.active = False
        self.carrying = False
        self.name = ""
        self.icon: D.Icon | None = None
        self.real = False                     # moving the icon itself, not just acting it out
        self.keep = False                     # you asked for it to go there: it stays
        self._fly: dict | None = None
        self._home = self._goal = QPointF()   # where it lives / where he's taking it, on screen
        self._cell = (0, 0)                   # the same place, for Windows
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._holding: tuple[D.Desktop, str, tuple[int, int]] | None = None
        self._hold_timer = QTimer()
        self._hold_timer.timeout.connect(self._hold)
        self._return = QTimer()
        self._return.setSingleShot(True)
        self._return.timeout.connect(self._bring_home)

    # ----- where things are --------------------------------------------------------------
    @staticmethod
    def _on_screen(d: D.Desktop, x: float, y: float) -> QPointF:
        """The middle of the icon in the cell at (x, y), in Qt's coordinates."""
        ox, oy = d.origin()
        k = QGuiApplication.primaryScreen().devicePixelRatio()
        return QPointF((ox + x + d.spacing()[0] / 2) / k, (oy + y + 3 + d.icon_size() / 2) / k)

    @staticmethod
    def _visible(d: D.Desktop) -> list[D.Icon]:
        ox, oy = d.origin()
        dx, dy = d.spacing()[0] / 2, d.icon_size() / 2
        return [i for i in d.icons() if d.in_sight(int(ox + i.x + dx), int(oy + i.y + dy))]

    def hiding_place(self, height: float) -> tuple[QPoint, QWidget] | None:
        """Somewhere to stand behind an icon you can see, and the icon to put in front of him."""
        try:
            d = self.look()
            if d is None:
                return None
            size = d.icon_size() / QGuiApplication.primaryScreen().devicePixelRatio()
            spots = [(i, self._on_screen(d, i.x, i.y)) for i in self._visible(d)]
        except OSError:
            return None
        spots = [(i, at) for i, at in spots if at.y() + size / 2 - height > 4]         # room for his head
        if not spots or size > height * .85:
            return None
        icon, at = self.rng.choice(spots)
        cover = FlyingIcon(picture(icon), round(size))
        cover.put(at, 0)
        return QPoint(round(at.x()), round(at.y() + size / 2 + 2)), cover

    # ----- asked to ------------------------------------------------------------------------
    def asked(self, what: str) -> None:
        """"find:NAME", "steal:NAME", "move:WHERE:NAME" or "back"."""
        if what == "back":
            self._say("icon_back" if self.put_back() else "icon_nothing", "content")
            return
        kind, _, rest = what.partition(":")
        where, _, name = rest.partition(":") if kind == "move" else ("", "", rest)
        try:
            d = self.look()
            icons = d.icons() if d else []
            icon = D.find(icons, name)
            if icon is None:
                self.name = label(name)
                self._say("icon_missing", "confused")
            elif kind == "move" and d.auto_arranged:
                self._say("icon_auto", "confused", hold=6.0)
            elif kind == "move":
                self.start(icon, place(where))
            elif kind == "steal":
                self.start(icon)
            else:
                self._point_out(d, icons, icon)
        except OSError:
            self.name = label(name)
            self._say("icon_missing", "confused")

    def _point_out(self, d: D.Desktop, icons: list[D.Icon], icon: D.Icon) -> None:
        self.name = label(icon.name)
        sx, sy = d.spacing()
        column = round((icon.x - min(i.x for i in icons)) / max(1, sx)) + 1
        row = round((icon.y - min(i.y for i in icons)) / max(1, sy)) + 1
        at = self._on_screen(d, icon.x, icon.y)
        size = round(d.icon_size() / QGuiApplication.primaryScreen().devicePixelRatio() * 2.1)

        def here() -> None:
            self._ring = Ring(at, size)
            self._ring.show()
            improv.perform(self.a, improv.parse("look up slow, jump"), faces=False)
            self._say("icon_here", "happy", hold=4.0, column=str(column), row=str(row))
        lo, hi = self.app.walker._limits()
        self.app.walker.run([("walk", min(hi, max(lo, at.x() + 60 * self.app.pet.scale)), 1.8, False), ("face", 1),
                             ("call", here)], "point")

    # ----- the job ------------------------------------------------------------------------------
    def start(self, icon: D.Icon | None = None, to: tuple[float, float] | None = None,
              asked: bool = True) -> bool:
        """Steal something (he picks), or carry `icon` to `to` and leave it there."""
        app, rng = self.app, self.rng
        if self.active or app.percher.active or app.climber.active or app.peeker.active or app.friend.active:
            return False
        self._bring_home(quietly=True)                              # one thing at a time
        area = (QGuiApplication.screenAt(app.pet.anchor()) or QGuiApplication.primaryScreen()).availableGeometry()
        walker = app.walker
        lo, hi = walker._limits()
        self.keep, self.real, self.icon = to is not None, False, icon
        self._home = QPointF(area.left() + 50, area.top() + area.height() * rng.uniform(.15, .6))
        self._goal = QPointF(hi - (hi - lo) * rng.uniform(0, .3), area.bottom() - 60)
        try:
            d = self.look()
            if d is not None:
                icons = d.icons()
                if self.icon is None:
                    in_sight = self._visible(d)
                    self.icon = rng.choice(in_sight or icons) if icons else None
                    may = bool(app.settings.get("move_icons"))
                else:
                    may = True
                if self.icon is not None:
                    self._home = self._on_screen(d, self.icon.x, self.icon.y)
                    k = QGuiApplication.primaryScreen().devicePixelRatio()
                    room = (area.width() * k, area.height() * k)
                    cell = D.free_cell(icons, d.spacing(), room, to or (
                        rng.uniform(.6, 1) if self._home.x() < area.center().x() else rng.uniform(0, .4),
                        rng.uniform(.4, .9)))
                    self.real = may and cell is not None and not d.auto_arranged
                    if cell is not None:
                        self._cell, self._goal = cell, self._on_screen(d, *cell)
        except OSError:
            self.icon, self.real = None, False
        self.name = label(self.icon.name) if self.icon else "this file"
        Loot.image = picture(self.icon)

        here = float(app.pet.anchor().x())
        inside = lambda x: min(hi, max(lo, x))
        spot, far = inside(self._home.x() + 40 * app.pet.scale), inside(self._goal.x())
        # Sneaky, but not all day about it.
        creep = max(rng.uniform(.45, .65), abs(spot - here) / (SPEED * app.pet.scale * SNEAK_MAX_S))
        look = improv.parse(rng.choice(("look left, look right, crouch fast", "sneak, double take, crouch small",
                                        "look up, look left, look right fast, crouch")))
        show_off = improv.parse(rng.choice(("wiggle, jump", "spin, nod", "look left fast, look right fast, bounce")))
        self.active, self.carrying, self._fly = True, False, None
        steps = [("walk", spot, creep if not self.keep else max(1.3, creep), False), ("face", 1)]
        steps += [] if self.keep else [("improv", look)]
        steps += [("call", self._snatch), ("pause", FLY_S + .5)]
        steps += [] if self.keep else [("call", lambda: self._say("thief_got", "smug")), ("pause", 2.2)]
        steps += [("walk", far, 1.1 if self.keep else rng.uniform(1.9, 2.4), False), ("face", 1)]
        steps += [] if self.keep else [("improv", show_off)]
        steps += [("call", self._leave_it if self.real else self.give_back), ("pause", FLY_S + .5)]
        walker.run(steps, "steal", asked)
        self._timer.start(WATCH_MS)
        return True

    def _say(self, key: str, face: str, hold: float = 2.0, **fields: str) -> None:
        app = self.app
        app.say(pick(key, app.settings.get("mode"), name=app.memory.name or "friend", file=self.name, **fields),
                face, hold=hold)

    def _head(self) -> QPointF:
        at, s = self.app.pet.anchor(), self.app.pet.scale
        return QPointF(at.x(), at.y() - 222 * s)

    def _launch(self, start: QPointF, end: Callable[[], QPointF], landed: Callable[[], None]) -> None:
        widget = FlyingIcon(Loot.image, max(24, round(Loot.SIZE * self.app.pet.scale)))
        self._fly = {"w": widget, "t0": time.monotonic(), "start": start, "end": end, "landed": landed,
                     "spin": self.rng.choice((-360, 360))}
        widget.put(start, 0)
        widget.show()
        self._timer.start(16)

    def _snatch(self) -> None:
        if not self.active:
            return
        self.a.express("excited", hold=1.2)
        self.a.hop(30)
        if self.real:
            self._pick_up()                                     # it has left its place
        self._launch(self._home, self._head, self._got_it)

    def _got_it(self) -> None:
        if self.active:
            self.carrying = True
            self.a.effects.add("loot", self.a.now())
            self.a.squish(.9)

    def _let_go(self) -> None:
        self.carrying = False
        self.a.effects.drop("loot", self.a.now())

    def _leave_it(self) -> None:
        """He's there: down it goes, in its new place."""
        if not self.carrying:
            return
        self._let_go()
        self._launch(self._head(), lambda: self._goal, self._put_down)
        self._say("icon_moved" if self.keep else "icon_left", "content" if self.keep else "smug")
        if not self.keep:
            self._return.start(int(self.rng.uniform(*LEFT_FOR_S) * 1000))

    def give_back(self, caught: bool = False) -> None:
        """Off it goes, back where it came from."""
        if not self.carrying:
            return
        self._let_go()
        self._launch(self._head(), lambda: self._home, lambda: self.put_back())
        self._say("thief_caught" if caught else "thief_back", "surprised" if caught else "content")

    def caught(self) -> None:
        if self.keep:                                            # he was doing you a favour
            self._let_go()
            self._put_down()
        else:
            self.give_back(caught=True)

    # ----- the real icons -------------------------------------------------------------------------
    def _books(self) -> dict:
        return dict(self.app.settings.get("borrowed_icons") or {})

    @staticmethod
    def _out_of_sight(d: D.Desktop, width: int, height: int) -> tuple[int, int] | None:
        """Where to hold it while he carries it: past the right edge, level with an empty stretch. If he ever
        loses his grip, Windows drops it in the cell nearest to that. Were there an icon in it, Windows
        would push every icon after it along by one, so an empty one it must be."""
        if hasattr(d, "hideaway"):                                 # (a Mac)
            return d.hideaway()
        icons, (sx, sy) = d.icons(), d.spacing()
        top = min((i.y for i in icons), default=0) % max(1, sy)
        for row in reversed(range(int((height - top) // max(1, sy)))):
            y = top + row * sy
            if not any(i.x > width - 2.5 * sx and abs(i.y - y) < sy for i in icons):
                return width + AWAY, y
        return None

    def _pick_up(self) -> None:
        """Write down where it lives, then take it off the desktop for as long as he carries it."""
        icon, books = self.icon, self._books()
        books[icon.key] = [*(books.get(icon.key) or [icon.x, icon.y])[:2], *self._cell, "carried"]
        self.app.settings.set("borrowed_icons", books)
        try:
            d = self.look()
        except OSError:
            d = None
        if d is not None:
            try:
                k = QGuiApplication.primaryScreen().devicePixelRatio()
                area = QGuiApplication.primaryScreen().availableGeometry()
                away = self._out_of_sight(d, int(area.width() * k), int(area.height() * k))
            except OSError:
                away = None
            if away is not None:                                 # (no safe spot: it stays put until he lands it)
                self._holding = d, icon.key, away
                if getattr(d, "snaps", True):
                    self._hold_timer.start(HOLD_MS)
                self._hold()

    def _hold(self) -> None:
        try:
            if self._holding is None or self._holding[0].move(self._holding[1], *self._holding[2]) is None:
                raise OSError("gone")                            # you deleted or renamed it meanwhile
        except OSError:
            self._release()

    def _release(self) -> None:
        self._hold_timer.stop()
        self._holding = None

    def _put_down(self) -> None:
        """The icon itself lands in its new place."""
        self._release()
        books = self._books()
        if not self.real or self.icon is None or self.icon.key not in books:
            return
        try:
            d = self.look()
            now = d.move(self.icon.key, *self._cell) if d else None
        except OSError:
            now = None
        if now is None:
            return                                               # still in the books: put_back sorts it out
        if self.keep:
            del books[self.icon.key]                             # you wanted it there
        else:
            books[self.icon.key] = [*books[self.icon.key][:2], *now]
        self.app.settings.set("borrowed_icons", books)

    def put_back(self) -> int:
        """Every icon he has borrowed goes home (unless you've moved it yourself since). Returns how many."""
        self._return.stop()
        self._release()
        books = self.app.settings.get("borrowed_icons")
        if not books or not isinstance(books, dict):
            return 0
        done = 0
        try:
            d = self.look()
            if d is None:
                return 0                                         # Explorer is away: try again next time
            now = {i.key: i for i in d.icons()}
            sx, sy = d.spacing()
            for key, spot in books.items():
                icon = now.get(key)
                if icon and isinstance(spot, list) and (len(spot) == 5 or (
                        len(spot) == 4 and abs(icon.x - spot[2]) < sx and abs(icon.y - spot[3]) < sy)):
                    home = spot[0], spot[1]
                    if any(abs(i.x - home[0]) < sx / 2 and abs(i.y - home[1]) < sy / 2 for i in now.values() if i.key != key):
                        continue                                 # you've put something else there: don't push it out
                    done += d.move(key, *home) is not None
        except OSError:
            return done
        self.app.settings.set("borrowed_icons", {})
        return done

    def _bring_home(self, quietly: bool = False) -> None:
        """He's had his fun: the icon flies back to its own spot."""
        if not self.app.settings.get("borrowed_icons"):
            return
        if quietly or self.active or self.app.quiet or self.app.life.busy() or not self.app.pet.isVisible():
            self.put_back()
            return
        if self.icon is not None and self._where_he_left_it():
            self._pick_up()
        self._launch(self._goal, lambda: self._home, lambda: self.put_back())
        self._say("thief_back", "content")

    def _where_he_left_it(self) -> bool:
        spot = self._books().get(self.icon.key)
        try:
            d = self.look()
            now = next((i for i in d.icons() if i.key == self.icon.key), None) if d else None
            sx, sy = d.spacing() if d else (0, 0)
        except OSError:
            return False
        return bool(now and spot and abs(now.x - spot[2]) < sx and abs(now.y - spot[3]) < sy)

    def cancel(self) -> None:
        """Something needs him (picked up, hidden): drop everything, no fuss."""
        if self._fly:
            self._fly["w"].close()
            self._fly["w"].deleteLater()
            self._fly = None
        if self.carrying:
            self._let_go()
        if self.active or self._holding is not None:
            self.active = False
            self.put_back()
        self._timer.stop()

    def _tick(self) -> None:
        f = self._fly
        if f:
            u = min(1.0, (time.monotonic() - f["t0"]) / FLY_S)
            v = u * u * (3 - 2 * u)
            at = f["start"] + (f["end"]() - f["start"]) * v
            f["w"].put(at - QPointF(0, 110 * 4 * u * (1 - u)), f["spin"] * v)
            if u < 1:
                return
            f["w"].close()
            f["w"].deleteLater()
            self._fly = None
            self._timer.start(WATCH_MS)
            f["landed"]()
            return
        if not self.app.walker.walking:                          # finished, or something stopped him
            if self.carrying and not self.keep:
                self.give_back()
            else:
                if self.carrying:                                # a favour, interrupted: finish it anyway
                    self._let_go()
                    self._put_down()
                self.active = False
                self._timer.stop()
                if not self._return.isActive():
                    self.put_back()                              # stopped before he got there
