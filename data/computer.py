"""Which computer he's on, and what to call things there."""
from __future__ import annotations

import re
import sys

MAC = sys.platform == "darwin"
PTT_HOTKEY = "ctrl+alt+space" if MAC else "ctrl+space"          # (Ctrl+Space switches keyboards on a Mac)
PTT_NAME = "Control+Option+Space" if MAC else "Ctrl+Space"

_WORDS = [(r"Ctrl\+Space", "Control+Option+Space"), (r"Windows said no", "Your Mac said no"),
          (r"\b([Tt]his|[Yy]our|[Tt]he|[Mm]y) PC\b", r"\1 Mac"), (r"Recycle Bin", "Trash"), (r"recycle bin", "trash"),
          (r"Right-click the desktop, choose View, and untick \"Auto arrange icons\"",
           "Right-click the desktop, choose Sort By, then None, and switch Stacks off"),
          (r"Right-click the desktop, View, untick \"Auto arrange icons\"", "Right-click the desktop, Sort By, None, and Stacks off"),
          (r"Windows (keeps|undoes)", r"Finder \1"),
          (r"Windows settings, under Time & language, Speech", "System Settings, under Accessibility"),
          (r"Windows privacy settings", "System Settings, under Privacy & Security"),
          (r"sign in to Windows", "sign in"), (r"Windows didn't allow that\. Try again, or add him to Startup yourself\.",
                                               "That didn't work. Drag Bofrot into Applications first, then try again."),
          (r"otherwise to Windows' speech recognition \(Microsoft\)", "and he needs one to understand you")]


def words(text: str) -> str:
    """A line or label written for Windows, in this computer's words."""
    if MAC:
        for pattern, better in _WORDS:
            text = re.sub(pattern, better, text)
    return text


def translate(lines: dict) -> None:
    """The same for every built-in line, in place."""
    for modes in lines.values():
        if isinstance(modes, dict):
            for key, options in modes.items():
                if isinstance(options, list):
                    modes[key] = [words(o) if isinstance(o, str) else o for o in options]
