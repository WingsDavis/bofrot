"""Doing things on the Mac because you asked (the Mac half of features/pc.py)."""
from __future__ import annotations

import os
import re
import time
from datetime import datetime
from pathlib import Path

from AppKit import NSWorkspace

from mac import system

ACTIVATE = 3                        # all its windows, in front of everyone else's


def _apps() -> list:
    """Open apps that have a place in the Dock."""
    return [a for a in NSWorkspace.sharedWorkspace().runningApplications()
            if a.activationPolicy() == 0 and a.processIdentifier() != os.getpid()]


def windows() -> list:
    """On a Mac you close an app, not its windows, so these are apps."""
    from features.pc import Window
    return [Window(a.processIdentifier(), str(a.localizedName() or ""), system.program(a)) for a in _apps()]


def front() -> int | None:
    app = system.front_app()
    return app.processIdentifier() if app else None


def volume() -> tuple[int, bool] | None:
    """(level, muted), or None for a speaker that has only its own volume knob."""
    out = system.script('set v to (get volume settings)\n'
                        'return ((output volume of v) as text) & "," & ((output muted of v) as text)')
    m = re.match(r"(\d+),(true|false)", out or "")
    return (int(m.group(1)), m.group(2) == "true") if m else None


def _volume(arg: str) -> tuple[bool, str, dict]:
    now = volume()
    if now is None:
        return False, "pc_failed", {}
    if arg in ("mute", "unmute"):
        system.script(f"set volume output muted {'true' if arg == 'mute' else 'false'}")
        now = volume()
        ok = bool(now and now[1] == (arg == "mute"))
        return ok, f"pc_{arg}" if ok else "pc_failed", {}
    level = min(100, max(0, now[0] + int(arg) if arg[0] in "+-" else int(arg)))
    system.script(f"set volume output volume {level} without output muted")
    now = volume()
    if now is None or abs(now[0] - level) > 3:
        return False, "pc_failed", {}
    return True, {"+": "pc_louder", "-": "pc_quieter"}.get(arg[0], "pc_volume"), {"level": str(level)}


def do(action: str) -> tuple[bool, str, dict[str, str]]:
    from features.pc import folder_name, pick
    what, _, arg = action.partition(":")
    said = {"what": re.sub(r"[{}]", "", arg) if arg != "this" else "that app"}
    try:
        if what == "volume":
            return _volume(arg)
        if what == "brightness":
            ok = system.brightness(arg)
            return ok, "pc_bright" if ok else "pc_no_bright", {}
        if what in ("desktop", "undesktop"):
            for a in _apps():
                a.hide() if what == "desktop" else a.unhide()
            return True, f"pc_{what}", {}
        if what == "lock":
            ok = system.run("/usr/bin/pmset", "displaysleepnow") is not None
            return ok, "pc_lock" if ok else "pc_failed", {}
        if what == "shot":
            folder = Path.home() / "Pictures" / "Screenshots"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"Bofrot {datetime.now():%Y-%m-%d %H.%M.%S}.png"
            system.run("/usr/sbin/screencapture", "-x", str(path), timeout=15)
            return path.exists(), "pc_shot" if path.exists() else "pc_failed", {}
        if what == "folder":
            name = folder_name(arg)
            if not name:
                return False, "pc_failed", {}
            try:
                (Path.home() / "Desktop" / name).mkdir()
            except FileExistsError:
                return False, "pc_folder_exists", {"what": re.sub(r"[{}]", "", name)}
            return True, "pc_folder", {"what": re.sub(r"[{}]", "", name)}
        wanted = {w.hwnd for w in pick(arg, windows())}
        app = next((a for a in _apps() if a.processIdentifier() in wanted), None)
        if app is None:
            return False, "pc_no_window", said
        if what == "close":
            ok = app.terminate()                         # like Cmd+Q: unsaved work still asks you
        elif what == "min":
            ok = app.hide()
        elif what == "front":
            app.unhide()
            ok = app.activateWithOptions_(ACTIVATE)
        else:
            from mac import access
            if not access.can_type():
                return False, "pc_needs_keys", {}
            app.unhide()
            app.activateWithOptions_(ACTIVATE)
            time.sleep(.15)
            ok = access.maximise(app.processIdentifier())
        return (True, f"pc_{what}", said) if ok else (False, "pc_failed", {})
    except Exception as e:
        print(f"Bofrot: couldn't do {what}: {type(e).__name__}")
        return False, "pc_failed", {}
