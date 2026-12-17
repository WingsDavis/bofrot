"""Commands that do things on the PC: windows, volume, brightness, screenshots, a new folder,
timers. They only work out what was asked ("pc:..." actions); features/pc.py does it."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from brain.reply import Reply

if TYPE_CHECKING:
    from brain.commands import CommandHandler

# "could you open youtube for me please" -> "open youtube"
_BEFORE = re.compile(r"^(?:(?:please|ok(?:ay)?|so|well|just|now|then|and|yo|right|alright|um+|uh+|actually|quickly)[, ]+"
                     r"|(?:can|could|will|would) you (?:please |just |quickly |maybe |go and |go )*"
                     r"|i (?:want|need) you to |i'?d like you to |go ahead and |go and |try to |try and )+", re.I)
_AFTER = re.compile(r"(?:[, ]+(?:please|for me|right now|now|quickly|real quick|thanks|thank you|bofrot|will you"
                    r"|would you|can you))+[?!. ]*$", re.I)

DO_WORDS = (r"(?:open|close|start|stop|play|pause|skip|set|turn|mute|unmute|launch|search|google|remind|add|delete|remove|cancel"
            r"|minimi[sz]e|maximi[sz]e|switch|move|put|steal|hide|lock|take|create|show|clear|dance|walk|climb|translate"
            r"|summari[sz]e|read|save|tidy|make (?:a |me a )?(?:new )?(?:folder|note|reminder|task|screenshot)|find|bring)")
_TWO = re.compile(rf"(?:\band(?: then)?|\bthen|,) {DO_WORDS}\b", re.I)
_REQUEST = re.compile(rf"^{DO_WORDS}\b", re.I)
# "Opening it now!" when nothing was run would be a lie.
_PROMISE = re.compile(r"\b(?:on it|consider it done|all done|right away|coming (?:right )?up"
                      r"|i(?:'ve| have|'ve just) (?:opened|closed|set|added|turned|moved|saved|deleted|put|created|started)"
                      r"|i(?:'ll| will) (?:open|close|set|add|turn|move|remind|play|start|search|get that|do that|take care))\b"
                      r"|(?:^|[.!?] )(?:done|opening|closing|playing|setting|turning|adding|moving|searching|launching|taking)\b", re.I)


def plain(text: str) -> str:
    """The request without the politeness round it."""
    return _AFTER.sub("", _BEFORE.sub("", text.strip())).strip() or text


def two_things(text: str) -> bool:
    """"Open YouTube and turn it up": more than one job."""
    p = plain(text)
    one = re.match(r"(?:remind|add|search|google|translate|take a note)\b", p, re.I)      # the rest is its text
    return bool(_REQUEST.match(p) and _TWO.search(p)) and not one


def empty_promise(said: str, answer: str) -> bool:
    """You asked for something (or he says he did something), but he ran nothing."""
    return bool(_REQUEST.match(plain(said)) or _PROMISE.search(answer))


_NOISE = r"(?:volume|sound|audio|speakers?)"
_SOUND = rf"(?:the |my )?(?:(?:pc|computer|laptop|system)(?: {_NOISE})?|{_NOISE})"
_UP = re.compile(rf"^(?:(?:turn|crank|bring) (?:{_SOUND}|it) up|turn up {_SOUND}|(?:raise|increase) {_SOUND}|volume up|louder"
                 r"|make it louder)(?: (?:by )?(?P<n>\d{1,3}) ?(?:%|percent)?)?(?: a (?:bit|little|lot))?$")
_DOWN = re.compile(rf"^(?:(?:turn|bring) (?:{_SOUND}|it) down|turn down {_SOUND}|(?:lower|reduce|decrease) {_SOUND}|volume down"
                   r"|quieter|make it quieter)(?: (?:by )?(?P<n>\d{1,3}) ?(?:%|percent)?)?(?: a (?:bit|little|lot))?$")
_LEVEL = re.compile(rf"^(?:(?:set|put|turn|change|make) )?(?:the |my )?(?:(?:pc|computer|laptop|system) )?{_NOISE}(?: up| down)? ?"
                    r"(?:to |at )?(?P<n>\d{1,3}) ?(?:%|percent)?$")
_MUTE = re.compile(rf"^(?P<un>un)?mute {_SOUND}$|^turn (?P<off>off|on) (?:the |my )?(?:(?:pc|computer|laptop|system) )?{_NOISE}$")
_BRIGHT = re.compile(r"^(?:(?:set|put|turn|change|make|raise|increase|lower|reduce|decrease|dim|brighten) )?(?:up |down )?(?:the |my )?"
                     r"(?:screen )?(?:brightness|screen)(?: up| down| brighter| darker| dimmer)?"
                     r"(?: (?:to |at |by )?(?P<n>\d{1,3}) ?(?:%|percent)?)?$")
_MORE = re.compile(r"\b(?:up|brighter|raise|increase|brighten)\b")
_LESS = re.compile(r"\b(?:down|darker|dimmer|lower|reduce|decrease|dim)\b")
_SHOT = re.compile(r"^(?:(?:take|grab|get|make) (?:a |me a )?)?(?:screenshot|screen shot|screen ?grab)(?: of (?:my |the |this )?screen)?$"
                   r"|^(?:capture|screenshot) (?:my |the |this )?screen$")
_LOCK = re.compile(r"^lock (?:my |the |this )?(?:pc|computer|laptop|screen)$")
_DESK = re.compile(r"^(?:minimi[sz]e|hide|put away) (?:all|everything|all (?:of )?(?:my |the )?(?:windows|apps)|(?:my |the )windows)$"
                   r"|^(?:show|go to)(?: me)? (?:my |the )?desktop$")
_UNDESK = re.compile(r"^(?:bring|put|get) (?:back )?(?:all )?(?:my |the )?(?:windows|apps)(?: back)?$|^(?:restore|unminimi[sz]e) "
                     r"(?:all |everything|my |the )*(?:windows|apps)?$")
_WINDOW = re.compile(r"^(?P<how>close|shut|minimi[sz]e|maximi[sz]e|switch to|bring up|focus on) (?P<name>.+)$", re.I)
_NOT_WINDOWS = re.compile(r"^(?:yourself|bofrot|down.*|up|your .*|the (?:diary|card|chat|door)|it|that|everything|all|all .*|my eyes)$")
_FOLDER = re.compile(r"^(?:make|create|add|new)(?: me)?(?: a| an)?(?: new)? ?folder(?: on (?:my |the )?desktop)?"
                     r"(?: (?:called|named|for|with the name))?(?P<name>.*?)(?: on (?:my |the )?desktop)?$", re.I)
_TIMER = re.compile(r"^(?:(?:set|start|put on|give me)(?: me)?(?: a| an)? )?timer (?:for |of )(?P<a>.+)$"
                    r"|^(?:set|start|give me)(?: me)?(?: a| an)? (?P<b>.+?) timer$")


class PcCommands:
    def __init__(self, h: "CommandHandler") -> None:
        self.h = h

    def commands(self) -> list:
        return [(lambda t: self._read(t) is not None, lambda t, raw: Reply("", "happy", "pc:" + self._read(raw))),
                (lambda t: _FOLDER.match(t) is not None, self._folder),
                (lambda t: _TIMER.match(t) is not None, self._timer)]

    @staticmethod
    def _read(text: str) -> str | None:
        t = text.lower().strip(" .!?")
        for rx, sign in ((_UP, "+"), (_DOWN, "-")):
            m = rx.match(t)
            if m:
                return f"volume:{sign}{min(100, int(m.group('n') or 10))}"
        m = _LEVEL.match(t)
        if m:
            return f"volume:{min(100, int(m.group('n')))}"
        m = _MUTE.match(t)
        if m:
            return "volume:unmute" if m.group("un") or m.group("off") == "on" else "volume:mute"
        m = _BRIGHT.match(t)
        if m and (m.group("n") or _MORE.search(t) or _LESS.search(t)):
            if m.group("n") and " by " not in t:
                return f"brightness:{min(100, int(m.group('n')))}"
            return f"brightness:{'-' if _LESS.search(t) else '+'}{min(100, int(m.group('n') or 20))}"
        for rx, what in ((_SHOT, "shot:"), (_LOCK, "lock:"), (_DESK, "desktop:"), (_UNDESK, "undesktop:")):
            if rx.match(t):
                return what
        m = _WINDOW.match(text.strip(" .!?"))
        if not m or _NOT_WINDOWS.match(m.group("name").lower()):
            return None
        name = re.sub(r"^(?:the|my) ", "", m.group("name"), flags=re.I)
        name = re.sub(r"^this(?: (?:window|app|tab|page|program))?$", "this", name, flags=re.I)
        how = m.group("how").lower()
        if how in ("switch to", "bring up", "focus on"):           # also "switch to Hazel", "switch to sass mode"
            from features import pc
            return f"front:{name}" if pc.pick(name, pc.windows()) else None
        return ("close" if how in ("close", "shut") else how[:3]) + f":{name}"

    def _folder(self, t: str, raw: str) -> Reply:
        name = _FOLDER.match(raw.strip(" .!?")).group("name").strip(" \"'")
        return Reply("", "happy", f"pc:folder:{name or 'New folder'}")

    def _timer(self, t: str, raw: str) -> Reply:
        m = _TIMER.match(t)
        ask = f"remind me in {m.group('a') or m.group('b')} to check your timer"
        return self.h.productivity.reminder_set(ask, ask)
