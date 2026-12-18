"""The two Mac permissions he can use but never needs, each asked for only when you switch its
setting on (Settings > Mac):

  Accessibility     "read this" copies what you've highlighted, and "maximise Chrome" works
  Screen Recording  he can see window titles, so he knows it's YouTube and not just Chrome

He never records the screen; macOS just files window titles under that permission.
"""
from __future__ import annotations

import time

import Quartz
from AppKit import NSPasteboard, NSScreen
from ApplicationServices import (AXIsProcessTrustedWithOptions, AXUIElementCopyAttributeValue,
                                 AXUIElementCreateApplication, AXUIElementSetAttributeValue, AXValueCreate,
                                 kAXFocusedWindowAttribute, kAXPositionAttribute, kAXSizeAttribute,
                                 kAXTrustedCheckOptionPrompt, kAXValueCGPointType, kAXValueCGSizeType)

from mac import system

KEYS = False                 # Settings: "let him use the keyboard and windows"
TITLES = False               # Settings: "let him see window titles"
C_KEY = 8


def keys_ok(ask: bool = False) -> bool:
    """Accessibility allowed? `ask` shows macOS's own window that leads to the setting."""
    return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: bool(ask)}))


def titles_ok(ask: bool = False) -> bool:
    if Quartz.CGPreflightScreenCaptureAccess():
        return True
    if ask:
        Quartz.CGRequestScreenCaptureAccess()
    return False


def can_type() -> bool:
    return KEYS and keys_ok()


def can_see_titles() -> bool:
    return TITLES and titles_ok()


# ----- "read this": Cmd+C in the app you're using, then the clipboard is put back -----------------------
def _copy() -> None:
    for down in (True, False):
        event = Quartz.CGEventCreateKeyboardEvent(None, C_KEY, down)
        Quartz.CGEventSetFlags(event, Quartz.kCGEventFlagMaskCommand)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)


def grab(done, from_clipboard) -> None:
    """Like features/textgrab.grab on Windows."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from features import textgrab as tg
    cb = QApplication.clipboard()

    def copy() -> None:
        board = NSPasteboard.generalPasteboard()
        before, count, started = tg.snapshot(cb.mimeData()), board.changeCount(), time.monotonic()
        tg.mark()
        _copy()

        def poll() -> None:
            if board.changeCount() != count:
                text = tg.text_of(cb.mimeData())
                tg.mark()
                if before is not None:
                    cb.setMimeData(before)
                else:
                    cb.clear()
                if text:
                    done(text, "selection")
                else:
                    QTimer.singleShot(0, from_clipboard)
            elif time.monotonic() - started < tg.WAIT_MS / 1000:
                QTimer.singleShot(30, poll)
            else:
                from_clipboard()

        QTimer.singleShot(60, poll)

    if system.front_app() is not None:
        copy()
        return
    last = system.last_app()                       # you're typing to him: the app you were in before
    if last is None:
        from_clipboard()
        return
    last.activateWithOptions_(3)
    QTimer.singleShot(tg.FRONT_MS, copy)


# ----- "maximise Chrome" -------------------------------------------------------------------------------
def maximise(pid: int) -> bool:
    window = AXUIElementCopyAttributeValue(AXUIElementCreateApplication(pid), kAXFocusedWindowAttribute, None)
    err, window = window if isinstance(window, tuple) else (0, window)
    if err or window is None:
        return False
    screen = NSScreen.mainScreen()
    full, room = screen.frame(), screen.visibleFrame()
    top = full.size.height - (room.origin.y + room.size.height)          # windows count from the top, screens from the bottom
    where = AXValueCreate(kAXValueCGPointType, Quartz.CGPoint(room.origin.x, top))
    size = AXValueCreate(kAXValueCGSizeType, Quartz.CGSize(room.size.width, room.size.height))
    return (AXUIElementSetAttributeValue(window, kAXPositionAttribute, where) == 0
            and AXUIElementSetAttributeValue(window, kAXSizeAttribute, size) == 0)
