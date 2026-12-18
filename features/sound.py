"""Little system sounds. Uses the Windows notification sound, which plays
asynchronously, so it never blocks the UI thread."""
from __future__ import annotations

import sys


def ding() -> None:
    if sys.platform != "win32":
        return
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except (ImportError, RuntimeError):
        pass


if sys.platform == "darwin":
    from mac.system import ding  # noqa: F811
