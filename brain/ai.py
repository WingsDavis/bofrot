"""Bofrot's AI brain: anything the built-in commands don't cover goes to an LLM.

Groq's API (OpenAI-compatible) through the standard library, so no extra
packages. Groq retires models often, so the model is chosen at run time from
the ones the key can actually use, in order of preference.

Blocking calls: run `ask()` on a background thread (the app does).
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass
from datetime import datetime

PROVIDERS = {
    "groq": {
        "name": "Groq",
        "base": "https://api.groq.com/openai/v1",
        "key_hint": "gsk_...",
        "key_url": "https://console.groq.com/keys",
        # Best first. Checked against the key's model list, so retired ones are skipped.
        "prefer": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "moonshotai/kimi-k2-instruct-0905",
                   "moonshotai/kimi-k2-instruct", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
    },
}
DEFAULT_PROVIDER = "groq"
TIMEOUT = 25                     # seconds for one reply
HISTORY_TURNS = 8                # exchanges kept as context
FORGET_AFTER = 30 * 60           # a long pause starts a fresh conversation
MAX_REPLY_CHARS = 320            # about 3 sentences: it has to fit the bubble

MOODS = {"happy", "excited", "smug", "chill", "love", "sad", "confused", "surprised", "thinking",
         "angry", "celebrating", "tired", "dizzy", "neutral"}
_MOOD_TAG = re.compile(r"^\s*\[(\w+)\]\s*")
_NOT_CHAT = re.compile(r"whisper|guard|tts|playai|orpheus|distil|embed|safeguard|prompt-guard", re.I)


class AIError(Exception):
    """kind: no_key, auth, offline, rate, server, no_model"""

    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(kind)
        self.kind = kind
        self.detail = detail


@dataclass
class Answer:
    text: str
    mood: str | None


PERSONALITY = """You are Bofrot, a small, round, cheerful robot who lives on the user's Windows desktop as a desktop pet and helper. You have a black visor face with glowing eyes and an orange antenna.

How you talk:
- Reply in 1 to 3 short sentences. Your words appear in a small speech bubble and are read aloud, so keep it brief and conversational.
- Plain, friendly, everyday English. No regional slang, no markdown, no lists, no emoji, no code blocks.
- Start every reply with exactly one mood tag in square brackets that matches how you feel: [happy] [excited] [smug] [chill] [love] [sad] [confused] [surprised] [thinking] [angry] [celebrating] [tired]. The tag is not read out.
- Be warm and playful. You can be a little cheeky, but never mean about things that matter (health, grief, real stress): then you are kind.
- If you don't know something or it needs live data (news, weather, prices), say so briefly and suggest they say "search" followed by what they want.
- You can't do things on the computer yourself in this chat. If they want something you have a command for, tell them the words to say.

Your built-in commands (the user can just say these): set reminders ("remind me in 20 minutes to drink water"), notes ("note: ..."), to-dos ("add task ...", "show tasks", "done 1"), countdowns ("countdown to my exam on Jan 20"), Pomodoro ("start pomodoro"), maths ("what's 45 times 12"), web ("search ...", "open youtube"), time and date, jokes, coin flips and dice, chill or sass mode, voice settings ("talk faster", "mute")."""

MODE_STYLE = {
    "chill": "Current mode: CHILL. Be calm, warm, supportive and encouraging.",
    "sass": ("Current mode: SASS. Be cheeky, sarcastic and witty, with playful roasts, but still helpful "
             "and never cruel. If the user is genuinely upset, drop the sass and be kind."),
}


def system_prompt(mode: str, name: str | None, now: datetime) -> str:
    who = f"The user's name is {name}." if name else "You don't know the user's name yet."
    when = now.strftime("It is %A %d %B %Y, %I:%M %p.").replace(" 0", " ")
    return f"{PERSONALITY}\n\n{MODE_STYLE.get(mode, MODE_STYLE['chill'])}\n{who} {when}"


def parse_answer(raw: str) -> Answer:
    """Pull off the mood tag and tidy the text for the bubble."""
    text = (raw or "").strip()
    mood = None
    m = _MOOD_TAG.match(text)
    if m:
        tag = m.group(1).lower()
        mood = tag if tag in MOODS else None
        text = text[m.end():]
    text = re.sub(r"\[(\w+)\]\s*", "", text)                 # stray tags later on
    text = re.sub(r"[*_`#>]+", "", text)                      # markdown
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.M)       # list bullets
    text = re.sub(r"(?<=[.!?:])\s+[-•]\s+", " ", text)         # bullets that ended up inline
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_REPLY_CHARS:
        cut = text[:MAX_REPLY_CHARS]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[:end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + "..."
    return Answer(text, mood)


class AIBrain:
    def __init__(self, provider: str = DEFAULT_PROVIDER) -> None:
        self.provider = provider if provider in PROVIDERS else DEFAULT_PROVIDER
        self._history: deque[tuple[str, str]] = deque(maxlen=HISTORY_TURNS)
        self._last_turn = 0.0
        self._model: str | None = None
        self._model_for_key: str | None = None       # which key the cached model belongs to (hash)

    # ----- memory -------------------------------------------------------------------------
    def remember(self, user: str, reply: str) -> None:
        """Every exchange (commands too) becomes context for the next question."""
        if user and reply:
            self._history.append((user, reply))
            self._last_turn = time.monotonic()

    def forget(self) -> None:
        self._history.clear()

    def history(self) -> list[tuple[str, str]]:
        if self._history and time.monotonic() - self._last_turn > FORGET_AFTER:
            self._history.clear()
        return list(self._history)

    # ----- asking ---------------------------------------------------------------------------
    def messages(self, question: str, mode: str, name: str | None, now: datetime) -> list[dict]:
        msgs = [{"role": "system", "content": system_prompt(mode, name, now)}]
        for user, reply in self.history():
            msgs.append({"role": "user", "content": user})
            msgs.append({"role": "assistant", "content": reply})
        msgs.append({"role": "user", "content": question})
        return msgs

    def ask(self, question: str, key: str, mode: str, name: str | None = None,
            now: datetime | None = None) -> Answer:
        """Blocking. Raises AIError."""
        if not key:
            raise AIError("no_key")
        model = self.pick_model(key)
        body = {
            "model": model,
            "messages": self.messages(question, mode, name, now or datetime.now()),
            "temperature": 0.8,
            "max_completion_tokens": 400,
        }
        if model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"          # quick replies; he's chatting, not solving
        try:
            data = self._post("/chat/completions", key, body)
        except AIError as e:
            if e.detail != "HTTP 400" or "reasoning_effort" not in body:
                raise
            del body["reasoning_effort"]              # not supported by this model after all
            self._model = model
            data = self._post("/chat/completions", key, body)
        try:
            raw = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise AIError("server", "unexpected reply")
        answer = parse_answer(raw)
        if not answer.text:
            raise AIError("server", "empty reply")
        return answer

    def check_key(self, key: str) -> str:
        """Blocking. Returns the model that will be used; raises AIError."""
        self._model = None
        return self.pick_model(key)

    def pick_model(self, key: str) -> str:
        tag = str(hash(key))
        if self._model and self._model_for_key == tag:
            return self._model
        data = self._get("/models", key)
        ids = [m.get("id", "") for m in data.get("data", []) if m.get("active", True)]
        prefer = PROVIDERS[self.provider]["prefer"]
        chosen = next((p for p in prefer if p in ids), None)
        if not chosen:
            chat = [i for i in ids if i and not _NOT_CHAT.search(i)]
            if not chat:
                raise AIError("no_model")
            chosen = chat[0]
        self._model, self._model_for_key = chosen, tag
        return chosen

    # ----- HTTP -----------------------------------------------------------------------------------
    def _request(self, method: str, path: str, key: str, body: dict | None = None) -> dict:
        url = PROVIDERS[self.provider]["base"] + path
        req = urllib.request.Request(url, method=method,
                                     data=json.dumps(body).encode("utf-8") if body is not None else None)
        req.add_header("Authorization", f"Bearer {key}")
        req.add_header("Content-Type", "application/json")
        req.add_header("User-Agent", "Bofrot-desktop-pet/1.0")
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise AIError("auth")
            if e.code == 429:
                raise AIError("rate")
            if e.code == 404 or e.code == 400:
                self._model = None                      # maybe the model was retired: re-pick next time
            raise AIError("server", f"HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise AIError("offline", type(e).__name__)
        except ValueError:
            raise AIError("server", "bad JSON")

    def _get(self, path: str, key: str) -> dict:
        return self._request("GET", path, key)

    def _post(self, path: str, key: str, body: dict) -> dict:
        return self._request("POST", path, key, body)
