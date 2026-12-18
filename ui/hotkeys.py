"""System-wide hotkeys through the Windows RegisterHotKey API.

No extra package and no keyboard hook: Windows posts a WM_HOTKEY message to
the GUI thread only when the combination is pressed, so this costs nothing
while idle. A combination another app already owns can't be registered;
that's reported once and Bofrot carries on without it.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
_MODS = {"ctrl": MOD_CONTROL, "shift": MOD_SHIFT, "alt": MOD_ALT, "win": MOD_WIN}


def _vk(key: str) -> int | None:
    key = key.upper()
    if len(key) == 1 and key.isalnum():
        return ord(key)
    return {"SPACE": 0x20, "ENTER": 0x0D}.get(key)


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self) -> None:
        super().__init__()
        self._handlers: dict[int, Callable[[], None]] = {}
        self._next_id = 0xB0F0
        self._user32 = ctypes.windll.user32 if sys.platform == "win32" else None
        if self._user32:
            QCoreApplication.instance().installNativeEventFilter(self)

    def register(self, combo: str, handler: Callable[[], None]) -> bool:
        """Register e.g. "ctrl+shift+b". Returns False if it isn't available."""
        if not self._user32:
            return False
        *mods, key = combo.lower().split("+")
        vk = _vk(key)
        if vk is None or any(m not in _MODS for m in mods):
            raise ValueError(f"unsupported hotkey: {combo}")
        flags = MOD_NOREPEAT
        for m in mods:
            flags |= _MODS[m]
        hid = self._next_id
        # hWnd NULL: WM_HOTKEY goes to this (the GUI) thread's message queue.
        if not self._user32.RegisterHotKey(None, hid, flags, vk):
            print(f"Bofrot: the hotkey {combo} is in use by another app; skipping it.")
            return False
        self._next_id += 1
        self._handlers[hid] = handler
        return True

    def unregister_all(self) -> None:
        if self._user32:
            for hid in self._handlers:
                self._user32.UnregisterHotKey(None, hid)
        self._handlers.clear()

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG" or event_type == "windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self._handlers:
                self._handlers[msg.wParam]()
                return True, 0
        return False, 0


if sys.platform == "darwin":
    from mac.hotkeys import MacHotkeys as Hotkeys  # noqa: F811
