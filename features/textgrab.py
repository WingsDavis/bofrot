"""v2: getting the text you mean, for "read this", "translate this" and friends.

He copies what's highlighted in the app you're in, reads it, and puts back whatever
was on the clipboard before. If you're typing to him (his chat box is in front), he
goes to the window just behind it. With nothing highlighted, he uses what you last
copied. Only ever when you ask.

The copy is Ctrl+Insert, not Ctrl+C: in a terminal with nothing highlighted, Ctrl+C
would stop whatever is running.
"""
from __future__ import annotations

import ctypes
import os
import re
import sys
import time
from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QMimeData, QTimer
from PySide6.QtWidgets import QApplication

user32 = ctypes.windll.user32 if sys.platform == "win32" else None
KEYUP, EXTENDED = 0x0002, 0x0001
VK_CONTROL, VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN, VK_INSERT = 0x11, 0x10, 0x12, 0x5B, 0x5C, 0x2D
MAX_CHARS = 4000
WAIT_MS = 600                    # for the app to hand over the text
FRONT_MS = 400                   # for the window behind his chat box to come forward

_ours_until = 0.0                # clipboard changes before this are his own doing


def ours() -> bool:
    """Is the clipboard changing because of him?"""
    return time.monotonic() < _ours_until


def mark(seconds: float = 1.5) -> None:
    global _ours_until
    _ours_until = time.monotonic() + seconds


# ----- what not to touch ------------------------------------------------------------------
_KEYS = re.compile(r"\b(?:gsk_|sk-|sk_live_|gh[pousr]_|github_pat_|xox[abp]-|AKIA|AIza)[\w-]{14,}"
                   r"|-----BEGIN [A-Z ]*PRIVATE KEY-----")


def looks_secret(text: str) -> bool:
    """Keys, and single "words" that look like a password."""
    text = text.strip()
    if _KEYS.search(text):
        return True
    if re.search(r"\s", text) or not 8 <= len(text) <= 128 or re.match(r"(?:https?://|www\.|[\w.+-]+@[\w-]+\.)", text):
        return False
    kinds = sum(bool(re.search(p, text)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^\w]"))
    return kinds >= 3


def private(mime: QMimeData | None) -> bool:
    """Password managers mark what they copy as private. Leave it alone."""
    if mime is None:
        return False
    formats = " ".join(mime.formats())
    return "ExcludeClipboardContentFromMonitorProcessing" in formats or "Clipboard Viewer Ignore" in formats


def text_of(mime: QMimeData | None) -> str:
    """The text on it. Copied files don't count (Qt would give their paths)."""
    if mime is None or private(mime) or not mime.hasFormat("text/plain"):
        return ""
    return tidy(mime.text())


def tidy(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\x00", "").strip()[:MAX_CHARS]


def snapshot(mime: QMimeData | None) -> QMimeData | None:
    """A copy of everything on the clipboard, so it can be put back."""
    if mime is None or not mime.formats():
        return None
    copy = QMimeData()
    for fmt in mime.formats():
        if fmt != "application/x-qt-image":
            copy.setData(fmt, mime.data(fmt))
    if mime.hasImage():
        copy.setImageData(mime.imageData())
    return copy


# ----- windows ------------------------------------------------------------------------------
def _pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value


_SHELL = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd")
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if sys.platform == "win32" else None


def window_behind() -> int | None:
    """The nearest real window that isn't his."""
    found: list[int] = []

    def look(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or not user32.GetWindowTextLengthW(hwnd):
            return True
        if _pid(hwnd) == os.getpid() or _class(hwnd) in _SHELL:
            return True
        if user32.GetWindowLongW(hwnd, -20) & (0x80 | 0x08000000):        # tool windows, and ones that take no focus
            return True
        cloaked = wintypes.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        found.append(hwnd)
        return False

    user32.EnumWindows(_ENUM(look), 0)
    return found[0] if found else None


def _send_copy() -> None:
    for vk in (VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN):        # held keys would turn it into another shortcut
        if user32.GetAsyncKeyState(vk) & 0x8000:
            user32.keybd_event(vk, 0, KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_INSERT, 0, EXTENDED, 0)
    user32.keybd_event(VK_INSERT, 0, EXTENDED | KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYUP, 0)


# ----- the whole thing ------------------------------------------------------------------------
def grab(done: Callable[[str, str], None]) -> None:
    """Get the text you mean, then call done(text, source). source is "selection",
    "clipboard", "private" (a password: not read) or "" (nothing there). Never blocks."""
    cb = QApplication.clipboard()

    def from_clipboard() -> None:
        if private(cb.mimeData()):
            done("", "private")
            return
        text = text_of(cb.mimeData())
        done(text, "clipboard" if text else "")

    if user32 is None:                       # a Mac: pressing Cmd+C for you needs Accessibility (opt-in)
        from mac import access
        if access.can_type():
            access.grab(done, from_clipboard)
        else:
            from_clipboard()
        return

    def copy() -> None:
        front = user32.GetForegroundWindow()
        if not front or _pid(front) == os.getpid() or _class(front) in _SHELL:
            from_clipboard()
            return
        before, seq, started = snapshot(cb.mimeData()), user32.GetClipboardSequenceNumber(), time.monotonic()
        mark()
        _send_copy()

        def poll() -> None:
            if user32.GetClipboardSequenceNumber() != seq:
                text = text_of(cb.mimeData())
                mark()
                if before is not None:
                    cb.setMimeData(before)
                else:
                    cb.clear()
                if text:
                    done(text, "selection")
                else:
                    QTimer.singleShot(0, from_clipboard)
            elif (time.monotonic() - started) * 1000 < WAIT_MS:
                QTimer.singleShot(30, poll)
            else:
                from_clipboard()

        QTimer.singleShot(60, poll)

    front = user32.GetForegroundWindow()
    if front and _pid(front) != os.getpid():
        copy()
        return
    behind = window_behind()
    if behind is None:
        from_clipboard()
        return
    user32.SetForegroundWindow(behind)
    asked = time.monotonic()

    def arrived() -> None:
        if user32.GetForegroundWindow() == behind:
            QTimer.singleShot(80, copy)                      # let it settle and take the keyboard
        elif (time.monotonic() - asked) * 1000 < FRONT_MS:
            QTimer.singleShot(30, arrived)
        else:
            from_clipboard()

    arrived()
