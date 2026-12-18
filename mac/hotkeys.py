"""System-wide hotkeys through Carbon's RegisterEventHotKey: no permission, no keyboard hook."""
from __future__ import annotations

import ctypes
from typing import Callable

_carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
_P, _U = ctypes.c_void_p, ctypes.c_uint32
MODS = {"cmd": 0x100, "shift": 0x200, "alt": 0x800, "ctrl": 0x1000}
SPACE = 49
KEYS = {"space": SPACE, "b": 11}


def _code(text: str) -> int:
    return int.from_bytes(text.encode("ascii"), "big")


class _Id(ctypes.Structure):
    _fields_ = [("signature", _U), ("id", _U)]


class _Type(ctypes.Structure):
    _fields_ = [("kind", _U), ("event", _U)]


_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, _P, _P, _P)
_carbon.GetEventDispatcherTarget.restype = _P
_carbon.InstallEventHandler.argtypes = [_P, _HANDLER, ctypes.c_ulong, _P, _P, _P]
_carbon.RegisterEventHotKey.argtypes = [_U, _U, _Id, _P, _U, _P]
_carbon.UnregisterEventHotKey.argtypes = [_P]
_carbon.GetEventParameter.argtypes = [_P, _U, _U, _P, ctypes.c_ulong, _P, _P]


class MacHotkeys:
    def __init__(self) -> None:
        self._handlers: dict[int, Callable[[], None]] = {}
        self._refs: list = []
        self._count = 0
        self._callback = _HANDLER(self._pressed)                 # kept, or it would be thrown away
        kinds = (_Type * 1)(_Type(_code("keyb"), 5))             # kEventHotKeyPressed
        _carbon.InstallEventHandler(_carbon.GetEventDispatcherTarget(), self._callback, 1, ctypes.byref(kinds), None, None)

    def _pressed(self, _next, event, _data) -> int:
        which = _Id()
        _carbon.GetEventParameter(event, _code("----"), _code("hkid"), None, ctypes.sizeof(which), None, ctypes.byref(which))
        handler = self._handlers.get(which.id)
        if handler is None:
            return -9874                                         # not his: let it carry on
        handler()
        return 0

    def register(self, combo: str, handler: Callable[[], None]) -> bool:
        *mods, key = combo.lower().split("+")
        self._count += 1
        number, ref = self._count, _P()
        if _carbon.RegisterEventHotKey(KEYS[key], sum(MODS[m] for m in mods), _Id(_code("Bofr"), number),
                                       _carbon.GetEventDispatcherTarget(), 0, ctypes.byref(ref)) != 0:
            print(f"Bofrot: the hotkey {combo} is in use by another app; skipping it.")
            return False
        self._handlers[number] = handler
        self._refs.append(ref)
        return True

    def unregister_all(self) -> None:
        for ref in self._refs:
            _carbon.UnregisterEventHotKey(ref)
        self._refs.clear()
        self._handlers.clear()
