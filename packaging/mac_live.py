"""Bofrot, really running on a Mac, trying everything that's different there. For GitHub's machines:
it moves desktop icons and changes the volume, so don't run it on a Mac you're using.

    APPDATA=/tmp/bofrot-check python packaging/mac_live.py OUT_FOLDER
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
assert os.environ.get("GITHUB_ACTIONS") and os.environ.get("APPDATA"), "only for GitHub's test machines"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
DESK = Path.home() / "Desktop"
for name in ("Games", "Essay"):
    (DESK / name).mkdir(parents=True, exist_ok=True)
(DESK / "Notes.txt").write_text("hello")
time.sleep(3)

from PySide6.QtWidgets import QApplication  # noqa: E402

q = QApplication([])
q.setQuitOnLastWindowClosed(False)
from app import BofrotApp  # noqa: E402
import character.thief as T  # noqa: E402
from features import desktop_icons as D, launcher, pc  # noqa: E402
from mac import system, voice  # noqa: E402

bad: list[str] = []


def check(name: str, ok, detail: object = "") -> None:
    print("PASS" if ok else "FAIL", name, detail, flush=True)
    if not ok:
        bad.append(name)


def wait(seconds: float, until=lambda: False) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        q.processEvents()
        time.sleep(.01)
    return bool(until())


def part(name: str, fn) -> None:
    try:
        fn()
    except Exception as e:
        check(name, False, f"{type(e).__name__}: {e}")


b = BofrotApp(q)
said: list[str] = []
say = b.say
b.say = lambda text, *a, **k: (said.append(text), say(text, *a, **k))[1]
wait(3)
check("he's up, and so is the welcome", b.pet.isVisible() and b._welcome.isVisible())
b._welcome.grab().save(str(OUT / "welcome.png"))
b._welcome.reject()
wait(1)
b.pet.grab().save(str(OUT / "pet.png"))
check("mic is off until you say so", not b.settings.get("wake_word"))


def keychain() -> None:
    from brain.secrets import protect, unprotect
    stored = protect("not-a-real-key-123")
    check("key goes to the keychain", stored == "keychain:" and unprotect(stored) == "not-a-real-key-123")
    system.run("/usr/bin/security", "delete-generic-password", "-s", system.SERVICE)


def readings() -> None:
    wait(1)
    s = b.sampler.sample()
    check("cpu and memory", 0 <= s.cpu <= 100 and 5 < s.ram < 100 and s.ram_total_gb > 2, s)
    check("idle time", system.user_idle_seconds() >= 0)
    check("hotkeys", b.voice.ptt_ok)
    check("finds apps and folders", launcher.resolve("calculator") and launcher.resolve("downloads"), launcher.resolve("calculator"))


def talking() -> None:
    audio = voice.render("Hello there, I'm Bofrot.", None, 185, 3, True)
    check("his voice", audio.size > 15000, audio.size)
    print("   voices:", [v.name for v in b.voice.speaker.voices][:8])


def volume() -> None:
    from mac.pc import volume as now
    if now() is None:
        print("   (this machine has no volume to change)")
        return
    check("volume", pc.do("volume:40")[0] and abs(now()[0] - 40) <= 3, now())


def apps() -> None:
    subprocess.Popen(["open", "-a", "TextEdit"])
    wait(15, lambda: bool(pc.pick("textedit", pc.windows())))
    check("sees open apps", pc.pick("textedit", pc.windows()))
    check("switches to it", pc.do("front:textedit")[0])
    wait(2)
    print("   front window:", system.front_window(), system.foreground())
    check("closes it", pc.do("close:textedit")[0] and wait(8, lambda: not pc.pick("textedit", pc.windows())))
    check("honest when it isn't open", pc.do("close:textedit")[:2] == (False, "pc_no_window"))
    check("makes a folder", pc.do("folder:Plans")[0] and (DESK / "Plans").is_dir())


def extras() -> None:
    """The fixed Mac limits: calls, brightness, permissions asked only when switched on, music."""
    from features import meeting
    from mac import access, music
    users = system.mic_users()
    check("sees who's using the mic", isinstance(users, list) and meeting.mic_users() == users, users)
    ok, line, _ = pc.do("brightness:+0")
    check("brightness answers honestly", line in ("pc_bright", "pc_no_bright"), line)
    check("no Accessibility prompt unless switched on", not access.can_type() and not access.can_see_titles())
    check("maximising says it needs permission", pc.do("max:finder")[:2] in ((False, "pc_needs_keys"), (False, "pc_no_window")),
          pc.do("max:finder")[:2])
    check("music watching waits for a yes", not music.allowed())
    print("   trusted here:", access.keys_ok(), "titles:", access.titles_ok())
    if access.keys_ok():
        access.KEYS = True
        subprocess.Popen(["open", "-a", "TextEdit"])
        wait(10, lambda: bool(pc.pick("textedit", pc.windows())))
        # The app shows up in the list a moment before its window can be resized: keep trying.
        check("maximises another app", wait(10, lambda: pc.do("max:textedit")[0]))
        pc.do("close:textedit")
        access.KEYS = False


def stealing() -> None:
    d = D.desktop()
    try:
        before = {i.key: (i.x, i.y) for i in d.icons()}
    except OSError:
        check("Finder answers", False, "no permission on this machine, or no Finder")
        return
    check("sees the icons", any(k.endswith("Games") for k in before), before)
    print("   size", d.icon_size(), "spacing", d.spacing(), "sorted", d.auto_arranged)
    key = next(k for k in before if k.endswith("Games"))
    T.LEFT_FOR_S = (5, 5)
    b.life.wake(startled=False)
    b.handle_text("steal my Games folder")
    carried = wait(60, lambda: b.thief.carrying)
    wait(1)
    key = next(k for k in before if k.endswith("Games"))
    where = lambda: {i.key: (i.x, i.y) for i in D.desktop().icons()}
    during = where()
    b.pet.grab().save(str(OUT / "carrying.png"))
    system.run("/usr/sbin/screencapture", "-x", str(OUT / "carrying_screen.png"), timeout=20)
    check("it's off the desktop while he carries it", carried and max(abs(a - b) for a, b in zip(during[key], d.hideaway())) < 6, (before[key], during[key], said[-2:]))
    wait(40, lambda: not b.thief.active)
    after = where()
    check("it lands somewhere new", after[key] != before[key] and max(abs(a - b) for a, b in zip(after[key], d.hideaway())) > 100, after[key])
    wait(40, lambda: not b.settings.get("borrowed_icons"))
    wait(1)
    final = where()
    check("everything's home again", all(abs(final[k][0] - x) < 6 and abs(final[k][1] - y) < 6 for k, (x, y) in before.items()),
          {k: (before[k], final.get(k)) for k in before if before[k] != final.get(k)})


for fn in (keychain, readings, talking, volume, apps, extras, stealing):
    part(fn.__name__, fn)
system.run("/usr/sbin/screencapture", "-x", str(OUT / "screen.png"), timeout=20)
print("failed:", bad or "nothing", flush=True)
os._exit(1 if bad else 0)
