"""What Bofrot remembers about you, persisted to %APPDATA%\\Bofrot\\memory.json."""
from __future__ import annotations

from typing import Any

from data.storage import load_json, save_json

FILE = "memory.json"


class Memory:
    def __init__(self, autosave: bool = True) -> None:
        stored = load_json(FILE, {}) if autosave else {}
        self._data: dict[str, Any] = stored if isinstance(stored, dict) else {}
        self._autosave = autosave

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        if self._autosave:
            save_json(FILE, self._data)

    @property
    def name(self) -> str | None:
        return self.get("name")
