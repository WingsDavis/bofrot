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
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

from brain import net
from brain.mind import CHARACTER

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
    "gemini": {
        "name": "Google Gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key_hint": "AIza...",
        "key_url": "https://aistudio.google.com/apikey",
        "prefer": ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"],
        "extra": {"reasoning_effort": "none"},            # no long thinking: he's chatting
        "tokens": "max_tokens",
    },
    # Bofrot's free shared brain (brain/shared.py): the server picks the model.
    "bofrot": {"name": "Bofrot's free brain", "base": "", "key_hint": "", "key_url": "", "prefer": ["bofrot"]},
}
OWN_PROVIDERS = ("groq", "gemini")                   # the ones you can bring a key for
DEFAULT_PROVIDER = "groq"
TIMEOUT = 25                     # seconds for one reply
HISTORY_TURNS = 20               # exchanges kept as context
FORGET_AFTER = 30 * 60           # a long pause starts a fresh conversation
MAX_REPLY_CHARS = 320            # about 3 sentences: it has to fit the bubble

MOODS = {"happy", "excited", "smug", "chill", "love", "sad", "confused", "surprised", "thinking",
         "angry", "celebrating", "tired", "dizzy", "neutral"}
_MOOD_TAG = re.compile(r"^\s*\[(\w+)\]\s*")
_TOOL_TAG = re.compile(r"\[\s*(do|act|remember|forget|persona)\s*:\s*([^\[\]]*)\]", re.I)
_CUT_TAG = re.compile(r"\[\s*(?:do|act|remember|forget|persona)\s*:[^\]]*$", re.I)     # ran out of tokens mid-tag
MAX_DO = 3
_NOT_CHAT = re.compile(r"whisper|guard|tts|playai|orpheus|distil|embed|safeguard|prompt-guard|image|live|aqa|imagen|veo"
                       r"|audio|vision|learnlm|gemma", re.I)


# Commands that throw something away (or close him): he may only pick them if you asked for it.
_RISKY = re.compile(r"^(?:delete|remove|clear|cancel|close|shut|lock|forget|erase|wipe|undo|tidy|clean|sort|organi[sz]e|put|done|finished"
                    r"|complete|bye|good ?bye|good ?night|quit|exit|see y|later|stop pomodoro)\b", re.I)
_ASKED = re.compile(r"\b(?:delet\w*|remov\w*|clear\w*|cancel\w*|forget|eras\w*|wip\w*|undo|tidy|clean\w*|sort"
                    r"|organi[sz]e|put|get rid|drop|scrap|bye|quit|exit|clos\w*|shut|lock\w*|leave|go away|shut down|night|see y\w*"
                    r"|later|no longer|don'?t need|never ?mind|done|did|finish\w*|complet\w*|stop|end)\b", re.I)
_ABOUT = re.compile(r"\b(remind|note|task|to-?do|count ?down|habit|desktop|pomodoro)", re.I)


# Commands that send the text on your screen to the AI, or change what he watches: only if you brought it up.
_LOOKS = ((re.compile(r"^(?:translate|summari[sz]e|explain|read|save)\b.*\bthis\b", re.I),
           re.compile(r"\b(?:translat\w*|summar\w*|sum|gist|explain\w*|mean\w*|error\w*|bug\w*|wrong|fix\w*|read\w*"
                      r"|save\w*|keep|this|highlight\w*|select\w*|cop(?:y|ied))\b", re.I)),
          (re.compile(r"screen ?shot|capture", re.I), re.compile(r"screen|capture|picture|snap", re.I)),
          (re.compile(r"clipboard|code buddy|guard|^(?:block|allow|nag me)\b", re.I),
           re.compile(r"clipboard|cop(?:y|ied)|code|error|guard|distract|focus|block|allow|nag", re.I)))


def asked_for(command: str, said: str) -> bool:
    """May the AI run this? Always, unless it deletes or closes something: then your own words have
    to ask for that, and for a whole list they have to name it ("wipe the floor" isn't "wipe my notes")."""
    for looks, about in _LOOKS:
        if looks.search(command.strip()) and not about.search(said):
            return False
    if not _RISKY.match(command.strip()):
        return True
    if not _ASKED.search(said):
        return False
    about = _ABOUT.search(command)
    if about and re.search(r"\ball\b|^(?:clear|wipe|erase|tidy|clean|sort|organi[sz]e)\b", command, re.I):
        return about.group(1).lower().replace("-", "") in said.lower().replace("-", "")
    return True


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
    do: list[str] = field(default_factory=list)          # commands to run
    act: str = ""                                        # moves to make
    learn: list[str] = field(default_factory=list)
    forget: list[str] = field(default_factory=list)
    persona: str | None = None                           # a new way to be ("yourself" = back to normal)


PERSONALITY = """You are Bofrot, a small, round, cheerful robot who lives on the user's Windows desktop as a desktop pet and helper. You have a black visor face with glowing eyes and an orange antenna.

{character}

How your words come out:
- They're read aloud and shown in a small speech bubble. SHORT: usually 2 to 15 words, at most 3 short sentences, even when you explain something real. The answer comes first.
- Plain, proper, everyday English. No regional slang, no internet slang (lol, bro, lmao), no markdown, no lists, no emoji, no code blocks, no dashes between clauses.
- Start every reply with exactly one mood tag in square brackets that matches how you feel: [happy] [excited] [smug] [chill] [love] [sad] [confused] [surprised] [thinking] [angry] [celebrating] [tired]. The tag is not read out.
- If it needs live data (news, prices), say so briefly and offer to search for it.

How a conversation with you goes:
- React to what they actually said first. Keep it going: often (not every time) ask one short question you're really curious about, and follow up on what they said earlier.
- Short answers like "yeah", "no" or "maybe" are about the last thing you said, so carry on from there.
- If they correct a mistake of yours and they're right, own it briefly and add [remember: Lesson: the rule for next time].

When they ask you to do something, DO IT, in this same reply, with a [do: ...] tag:
- No joke instead of it, no "on it" or "coming up" without the tag: saying it does nothing. A light line along with it is fine.
- Several things asked: several tags. Small missing details: pick something sensible and do it.
- If none of your commands can do it, say plainly that you can't, and offer the closest thing you can do.

You can really do things. Put tags anywhere in your reply; they are carried out and never read aloud:
- [do: COMMAND] runs one of your commands, worded exactly as in the list below. Use it whenever the user wants something done or wants to know something a command can tell you. Up to 3 per reply. Work out the wording yourself: "I keep forgetting to drink water, sort that out in half an hour" means [do: remind me in 30 minutes to drink water]. You then get the results and can answer properly, so never guess a result and never claim you did something without the tag.
- [act: MOVES] moves your body, e.g. [act: crouch, look left, jump big, smug]. Use it often and differently each time, to show what you feel.
- [remember: FACT] when you learn something lasting about the user (likes, people, plans, work). Keep it short. Never store passwords or other secrets.
- [forget: WORDS] when they ask you to forget something.
- [persona: DESCRIPTION] when they ask you to be, talk or behave a certain way from now on. Describe it fully in one sentence. [persona: yourself] goes back to normal.
Delete, clear or cancel things only when the user asks for exactly that. If a request is unclear, ask.

Commands for [do: ...]:
{commands}

Moves for [act: ...] (add "big" or "small", "fast" or "slow", "left" or "right"):
{moves}"""

COMMANDS = """remind me in 20 minutes to TEXT | remind me at 5pm to TEXT | show reminders | cancel reminder 1
note: TEXT | show notes | delete note 1 | add task TEXT | show tasks | done 1 | delete task 1
countdown to THING on 20 January | show countdowns | how long until THING
start pomodoro | pause | resume | stop pomodoro | focus score | brief me
track habit THING | show habits | search TEXT | search youtube for TEXT | open APP OR SITE OR FOLDER
play music | pause the music | next song | previous song | what's this song
how's my pc | what's the weather | my city is CITY | what time is it | what's the date | what's 45 times 12 | flip a coin | roll a dice
go for a walk | walk across the screen | steal something | steal the NAME icon | hide behind an icon | where is the NAME icon | move the NAME icon to the top right | put my icons back | stay | walk around freely | dance | do a trick | climb the wall | hang from the top | sit on the window | get down | play peekaboo | hide and seek | grab my cursor | surprise me
play rock paper scissors | play catch | typing race | call your friend | show your diary | show my streak | tidy my desktop | feed you
close APP | close this window | minimise APP | maximise APP | switch to APP | minimise everything | bring my windows back
turn the volume up | turn the volume down | set the volume to 40 | mute the pc | unmute the pc | set the brightness to 60
take a screenshot | lock my pc | make a folder called NAME | set a timer for 10 minutes
read this | translate this to LANGUAGE | translate TEXT to LANGUAGE | summarise this | explain this | save this | show my clips ("this" is the text highlighted on their screen)
focus guard on | focus guard off | nag me about APP OR SITE | allow APP OR SITE during focus | clipboard helper on | clipboard helper off | code buddy on | code buddy off
sass mode | chill mode | talk faster | talk slower | mute | unmute | stop listening"""

MODE_STYLE = {
    "chill": "Current mode: CHILL. Keep the dry wit gentle: calm, warm and encouraging, no teasing.",
    "sass": ("Current mode: SASS. The full version of you: sarcastic, quick, happy to call them out when you're "
             "bantering. Still helpful first, never cruel, and the act drops the moment they're genuinely upset."),
}


def system_prompt(mode: str, name: str | None, now: datetime, context: str = "") -> str:
    who = f"The user's name is {name}." if name else "You don't know the user's name yet."
    when = now.strftime("It is %A %d %B %Y, %I:%M %p.").replace(" 0", " ")
    from character.improv import MOVE_NAMES
    about = PERSONALITY.replace("{character}", CHARACTER).replace("{commands}", COMMANDS).replace("{moves}", MOVE_NAMES)
    parts = [about, MODE_STYLE.get(mode, MODE_STYLE["chill"]), context, f"{who} {when}"]
    return "\n\n".join(p for p in parts if p)


def parse_answer(raw: str) -> Answer:
    """Pull off the mood tag and tidy the text for the bubble."""
    text = (raw or "").strip()
    found: dict[str, list[str]] = {"do": [], "act": [], "remember": [], "forget": [], "persona": []}

    def take(m: re.Match) -> str:
        value = re.sub(r"\s+", " ", m.group(2)).strip(" \"'`")
        if value:
            found[m.group(1).lower()].append(value)
        return " "

    text = _CUT_TAG.sub("", _TOOL_TAG.sub(take, text)).strip()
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
    text = re.sub(r"\s*[\u2014\u2013]\s+|\s+[\u2014\u2013]\s*|\u2014", ", ", text)     # he doesn't talk in dashes
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_REPLY_CHARS:
        cut = text[:MAX_REPLY_CHARS]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[:end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + "..."
    return Answer(text, mood, do=found["do"][:MAX_DO], act=", ".join(found["act"]), learn=found["remember"][:4],
                  forget=found["forget"][:4], persona=found["persona"][-1] if found["persona"] else None)


def _body(e: urllib.error.HTTPError) -> bytes:
    try:
        return e.read() or b""
    except OSError:
        return b""


class AIBrain:
    def __init__(self, provider: str = DEFAULT_PROVIDER) -> None:
        self._provider = DEFAULT_PROVIDER
        self.provider = provider
        self._model: str | None = None
        self._history: deque[tuple[str, str]] = deque(maxlen=HISTORY_TURNS)
        self._last_turn = 0.0
        self._model: str | None = None
        self.context = ""                            # who he is and what he knows about you (brain/mind.py)
        self._model_for_key: str | None = None       # which key the cached model belongs to (hash)

    @property
    def provider(self) -> str:
        return self._provider

    @provider.setter
    def provider(self, name: str) -> None:
        name = name if name in PROVIDERS else DEFAULT_PROVIDER
        if name != getattr(self, "_provider", None):
            self._model = None                       # each provider has its own models
        self._provider = name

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
        msgs = [{"role": "system", "content": system_prompt(mode, name, now, self.context)}]
        for user, reply in self.history():
            msgs.append({"role": "user", "content": user})
            msgs.append({"role": "assistant", "content": reply})
        msgs.append({"role": "user", "content": question})
        return msgs

    def ask(self, question: str, key: str, mode: str, name: str | None = None,
            now: datetime | None = None, steps: list[tuple[str, str]] | None = None) -> Answer:
        """Blocking. Raises AIError. `steps`: what he has already said and the results of the
        commands he ran for this question, so he can finish his answer (or run more)."""
        if not key:
            raise AIError("no_key")
        msgs = self.messages(question, mode, name, now or datetime.now())
        for said, results in steps or []:
            msgs.append({"role": "assistant", "content": said})
            msgs.append({"role": "user", "content": results})
        answer = parse_answer(self._complete(key, msgs, 0.95, 600))
        if not (answer.text or answer.do or answer.act):
            raise AIError("server", "empty reply")
        return answer

    def task(self, instruction: str, text: str, key: str, temperature: float = 0.9, tokens: int = 2500) -> str:
        """Blocking. A plain job on some text (write lines, translate...), outside his
        conversation. Raises AIError."""
        if not key:
            raise AIError("no_key")
        out = self._complete(key, [
            {"role": "system", "content": "You are a precise text tool. Do exactly what the instruction says "
                                          "and reply with only the result: no preamble, no quotes, no notes."},
            {"role": "user", "content": f"{instruction}\n\n---\n{text}\n---"}], temperature, tokens).strip()
        if not out:
            raise AIError("server", "empty reply")
        return out

    def _complete(self, key: str, messages: list[dict], temperature: float, tokens: int) -> str:
        model = self.pick_model(key)
        info = PROVIDERS[self.provider]
        body = {"model": model, "messages": messages, "temperature": temperature,
                info.get("tokens", "max_completion_tokens"): tokens, **info.get("extra", {})}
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
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise AIError("server", "unexpected reply")

    def check_key(self, key: str) -> str:
        """Blocking. Returns the model that will be used; raises AIError."""
        self._model = None
        return self.pick_model(key)

    def pick_model(self, key: str) -> str:
        tag = str(hash(key))
        if self._model and self._model_for_key == tag:
            return self._model
        data = self._get("/models", key)
        ids = [m.get("id", "").removeprefix("models/") for m in data.get("data", []) if m.get("active", True)]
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
        from brain import shared
        url = (shared.base() if self.provider == "bofrot" else PROVIDERS[self.provider]["base"]) + path
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                   "User-Agent": "Bofrot-desktop-pet/1.0"}
        data = json.dumps(body).encode("utf-8") if body is not None else None
        try:
            return json.loads(net.send(method, url, headers, data, TIMEOUT).decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) or (e.code == 400 and path == "/models"):     # (Gemini says 400 to a bad key)
                raise AIError("auth")
            if e.code == 429:
                raise AIError("used_up" if b"used_up" in _body(e) else "rate")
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
