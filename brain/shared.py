"""Which AI brain he uses: Bofrot's free shared one, or your own key.

The shared brain is a small server (server/ in this repo) that holds the author's key and
passes requests on to the AI, with a daily allowance for each install. The key itself is
never in the app. Each install sends a random ID, so the allowance can be counted; nothing
else about you is sent with it.
"""
from __future__ import annotations

import os
import uuid

# Filled in once the server is online, e.g. "https://abcd.supabase.co/functions/v1/bofrot".
SERVER = "https://poumwmzasebfrcbkqfyt.supabase.co/functions/v1/bofrot"
GROQ_SPEECH = "https://api.groq.com/openai/v1/audio/transcriptions"


def server() -> str:
    return (os.environ.get("BOFROT_SERVER") or SERVER).rstrip("/")


def available() -> bool:
    return bool(server())


def base() -> str:
    return server() + "/v1"


def using_shared(settings) -> bool:
    return available() and settings.get("ai_source") == "shared"


def install_id(settings) -> str:
    found = settings.get("install_id")
    if not found:
        found = uuid.uuid4().hex
        settings.set("install_id", found)
    return found


def own_key(settings) -> str:
    from brain.secrets import unprotect
    return unprotect(settings.get("ai_key") or "")


def key(settings) -> str:
    """What goes after "Bearer": your key, or this install's ID for the shared brain ("" = no brain)."""
    if using_shared(settings):
        return "bofrot-" + install_id(settings)
    return own_key(settings)


def provider(settings) -> str:
    return "bofrot" if using_shared(settings) else (settings.get("ai_provider") or "groq")


def speech(settings) -> tuple[str, str] | None:
    """(address, key) for turning what you said into text, or None (then he uses the computer's own)."""
    if using_shared(settings):
        return base() + "/audio/transcriptions", key(settings)
    mine = own_key(settings)
    if mine and provider(settings) == "groq":
        return GROQ_SPEECH, mine
    if available():                                  # a Gemini key can't do speech: the shared brain can
        return base() + "/audio/transcriptions", "bofrot-" + install_id(settings)
    return None
