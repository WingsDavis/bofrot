"""A small diagnostic log of what the speech recogniser hears and rejects,
in %APPDATA%\\Bofrot\\voice.log. It never contains the AI key or settings; only
recogniser events. Kept under ~200 KB."""
from __future__ import annotations

import threading
from datetime import datetime

from data.storage import app_dir

MAX_BYTES = 200_000
_lock = threading.Lock()


def vlog(message: str) -> None:
    try:
        path = app_dir() / "voice.log"
        with _lock:
            if path.exists() and path.stat().st_size > MAX_BYTES:
                path.replace(path.with_suffix(".old.log"))
            with path.open("a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%H:%M:%S.%f}"[:-3] + f"  {message}\n")
    except OSError:
        pass
