"""Stage 11 commands: "how's my PC?", battery, CPU, RAM.

The numbers come from the app's sampler (features/stats.py) through
`CommandHandler.system`. Replies carry action "stats", so the app also
shows the readings as tiny bars on his visor.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from brain.reply import Reply
from features.stats import CRITICAL, LOW, Snapshot, time_left

if TYPE_CHECKING:
    from brain.commands import CommandHandler

_DEVICE = r"(?:pc|computer|laptop|system|machine|device)"
_ALL = re.compile(rf"\bhow'?s (?:my |the )?{_DEVICE}\b|\bhow is (?:my |the )?{_DEVICE}\b"
                  rf"|\b(?:{_DEVICE}|system) (?:stats|status|health|info|check)\b"
                  rf"|\bcheck (?:my |the )?{_DEVICE}\b|\bhow'?s (?:my |the )?{_DEVICE} doing\b"
                  rf"|^stats$|^(?:show )?(?:me )?(?:my )?(?:system )?stats$")
_BATTERY = re.compile(r"\bbattery\b|\bam i (?:charging|plugged in)\b|\bhow much (?:charge|power)\b|\bis it charging\b")
_CPU = re.compile(r"\bcpu\b|\bprocessor\b")
_RAM = re.compile(r"\bram\b|\bmemory (?:usage|use|used|left|free)\b|\bhow much memory\b|^memory$")


def _gb(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


class StatsCommands:
    def __init__(self, handler: "CommandHandler") -> None:
        self.h = handler

    def commands(self) -> list:
        return [
            (lambda t: bool(_ALL.search(t)), self.all),
            (lambda t: bool(_BATTERY.search(t)), self.battery),
            (lambda t: bool(_CPU.search(t)), self.cpu),
            (lambda t: bool(_RAM.search(t)), self.ram),
        ]

    def _snap(self) -> Snapshot | None:
        return self.h.system()

    def _r(self, key: str, expression: str | None, **fields: str) -> Reply:
        reply = self.h._reply(key, expression, **fields)
        reply.action = "stats"
        return reply

    @staticmethod
    def _face(s: Snapshot) -> str:
        b = s.battery
        if b and not b.plugged and b.percent < LOW:
            return "tired"
        if s.cpu >= 85 or s.ram >= 90:
            return "tired"
        if s.cpu < 50 and s.ram < 80:
            return "happy"
        return None

    def all(self, t: str, raw: str) -> Reply:
        s = self._snap()
        if s is None:
            return self.h._reply("stats_unavailable", "confused")
        cpu, ram = f"{s.cpu:.0f}", f"{s.ram:.0f}"
        verdict = "busy" if s.cpu >= 70 or s.ram >= 90 else "fine"
        b = s.battery
        if b is None:
            return self._r(f"pc_status_{verdict}", self._face(s), cpu=cpu, ram=ram, battery="")
        bat = f"{b.percent}%" + (" and charging" if b.plugged else "")
        return self._r(f"pc_status_{verdict}", self._face(s), cpu=cpu, ram=ram,
                       battery=f" Battery's at {bat}.")

    def battery(self, t: str, raw: str) -> Reply:
        s = self._snap()
        if s is None:
            return self.h._reply("stats_unavailable", "confused")
        b = s.battery
        if b is None:
            return self._r("battery_none", "confused")
        pct = str(b.percent)
        if b.plugged:
            return self._r("battery_full" if b.percent >= 99 else "battery_charging", "happy", percent=pct)
        left = time_left(b.seconds_left)
        left = f" About {left} left." if left else ""
        if b.percent < CRITICAL:
            return self._r("battery_status_critical", "surprised", percent=pct, left=left)
        if b.percent < LOW:
            return self._r("battery_status_low", "tired", percent=pct, left=left)
        return self._r("battery_status", None, percent=pct, left=left)

    def cpu(self, t: str, raw: str) -> Reply:
        s = self._snap()
        if s is None:
            return self.h._reply("stats_unavailable", "confused")
        key = "cpu_high" if s.cpu >= 70 else "cpu_low" if s.cpu < 25 else "cpu_status"
        return self._r(key, "tired" if s.cpu >= 85 else None, cpu=f"{s.cpu:.0f}")

    def ram(self, t: str, raw: str) -> Reply:
        s = self._snap()
        if s is None:
            return self.h._reply("stats_unavailable", "confused")
        key = "ram_high" if s.ram >= 85 else "ram_status"
        return self._r(key, None, ram=f"{s.ram:.0f}", used=_gb(s.ram_used_gb), total=_gb(s.ram_total_gb))
