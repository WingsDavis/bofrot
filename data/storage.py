"""JSON storage in %APPDATA%\\Bofrot.

Writes are atomic (temp file + os.replace) so a crash mid-save never
leaves a half-written settings or notes file behind.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(
        Path.home() / ("Library/Application Support" if sys.platform == "darwin" else "AppData/Roaming"))
    path = Path(base) / "Bofrot"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_json(name: str, default: Any) -> Any:
    path = app_dir() / name
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, json.JSONDecodeError):
        # Keep the unreadable file for inspection instead of overwriting it.
        try:
            path.replace(path.with_suffix(path.suffix + ".corrupt"))
        except OSError:
            pass
        return default


def save_json(name: str, data: Any) -> None:
    folder = app_dir()
    fd, tmp = tempfile.mkstemp(prefix=name, suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, folder / name)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
