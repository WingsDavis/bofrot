"""v2 commands for text you point at, and for the focus guard.

"Read this", "translate this to French", "summarise this", "explain this error",
"save this": the app fetches the highlighted text (features/textgrab.py) and
features/textbuddy.py does the job. Actions:
  text:VERB:ARG:TEXT   VERB read, translate, summarise, explain, save, clips
  set:SETTING:VALUE    clipboard_helper, code_buddy, focus_guard, translate_to
  guard:allow:NAME, guard:block:NAME
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from brain.reply import Reply
from features.focusguard import APPS, SITES, tidy_name

if TYPE_CHECKING:
    from brain.commands import CommandHandler

LANGUAGES = ("afrikaans albanian amharic arabic armenian bengali bosnian bulgarian burmese catalan chinese croatian "
             "czech danish dutch english esperanto estonian ewe fante filipino finnish french ga georgian german greek "
             "gujarati hausa hebrew hindi hungarian icelandic igbo indonesian irish italian japanese kannada kazakh "
             "khmer korean latin latvian lithuanian malay malayalam maltese mandarin marathi mongolian nepali norwegian "
             "pashto persian polish portuguese punjabi romanian russian serbian sinhala slovak slovenian somali spanish "
             "swahili swedish tagalog tamil telugu thai turkish twi ukrainian urdu uzbek vietnamese welsh xhosa yoruba "
             "zulu").split()
_LANG = rf"(?:(?:brazilian|simplified|traditional|british|american) )?(?:{'|'.join(LANGUAGES)})"
_PLEASE = r"(?:please |can you |could you |bofrot,? )*"
_HERE = (r"(?:this|(?:this |the |my )?(?:highlighted|selected|copied) (?:text|bit|part)|(?:this |the |my )"
         r"(?:selection|clipboard)|(?:this|the) (?:text|paragraph|page|article|message|email|passage)"
         r"|what i(?:'ve| have)? (?:just )?(?:highlighted|selected|copied))")
_END = r"(?: for me| to me)?(?: please)?[?!.]*$"
_READ = re.compile(rf"^{_PLEASE}read (?:out |aloud )?(?:{_HERE}|that|it)(?: (?:out loud|aloud|out))?{_END}"
                   rf"|^read (?:aloud|out loud){_END}")
_READ_TEXT = re.compile(r"^read (?:this|aloud|out loud|this out loud) ?: ?(?P<text>.+)$", re.I | re.S)
_TRANSLATE = re.compile(rf"^{_PLEASE}translate(?: {_HERE})?(?: (?:in)?to (?P<lang>{_LANG}))?{_END}")
_TRANSLATE_TEXT = re.compile(rf"^{_PLEASE}translate (?:in)?to (?P<lang>{_LANG}) ?: ?(?P<text>.+)$"
                             rf"|^{_PLEASE}translate (?P<text2>.+) (?:in)?to (?P<lang2>{_LANG})(?: please)?$"
                             rf"|^how (?:do|would) (?:you|i|we) say (?P<text3>.+) in (?P<lang3>{_LANG})$",
                             re.I | re.S)
_LANG_SET = re.compile(rf"^translate (?:everything |things )?(?:in)?to (?P<lang>{_LANG}) (?:by default|from now on|always)$"
                       rf"|^always translate (?:things |everything )?(?:in)?to (?P<lang2>{_LANG})$")
_SUMMARISE = re.compile(rf"^{_PLEASE}(?:summari[sz]e|sum up|give me (?:a |the )?(?:short )?(?:summary|gist) of|shorten"
                        rf"|tl;?dr)(?: {_HERE})?{_END}")
_EXPLAIN = re.compile(rf"^{_PLEASE}(?:explain|help (?:me )?(?:with|understand)|fix|debug) (?:{_HERE}|(?:this|that|the|my) "
                      rf"(?:(?:python )?error|code|traceback|exception|bug))(?: error| code| traceback| means)?{_END}"
                      rf"|^what(?:'s| is) (?:this|that) error(?: mean| about)?{_END}"
                      rf"|^what does this (?:error |code |text )?(?:mean|do){_END}"
                      rf"|^what(?:'s| is) wrong with (?:this|my) code{_END}")
_SAVE = re.compile(rf"^{_PLEASE}(?:save|keep|clip) {_HERE}(?: text)?(?: for later)?{_END}")
_CLIPS = re.compile(r"^(?:show|open|see|read|list)(?: me)? (?:my |the )?(?:saved )?(?:clips|clippings|saved text"
                    r"|saved things)[?!.]*$|^(?:my )?clips$")
_THINGS = {"clipboard_helper": r"clipboard (?:helper|buddy|watcher|watching)",
           "code_buddy": r"(?:code buddy|error (?:helper|buddy|watcher))",
           "focus_guard": r"(?:focus )?guard(?:ing)?"}
_CLIP_ON = re.compile(r"^(?:watch|keep an eye on) my clipboard$")
_CLIP_OFF = re.compile(r"^(?:stop watching|leave|ignore|don'?t watch) my clipboard(?: alone)?$")
_WHEN = r"(?: (?:while|when) i(?:'m| am) (?:working|focus+ing|studying)| during (?:focus|pomodoros?)(?: sessions?| time)?)"
_ALLOW = re.compile(rf"^(?:allow|unblock|don'?t (?:nag|bug) me about) (?P<a>.+?){_WHEN}?$"
                    rf"|^(?P<b>.+?) is (?:fine|ok|okay|allowed){_WHEN}$"
                    rf"|^(?P<c>.+?) (?:isn'?t|is not) (?:distracting|a distraction){_WHEN}?$")
_BLOCK = re.compile(rf"^(?:block|nag me about|guard me from|keep me off(?: of)?|keep me away from) (?P<a>.+?){_WHEN}?$"
                    rf"|^(?P<b>.+?) is (?:distracting|a distraction)(?: me| for me)?{_WHEN}?$")
_VAGUE = {"it", "this", "that", "me", "you", "everything", "all", "life", "he", "she", "someone", "work"}


def _switch(t: str) -> tuple[str, bool] | None:
    if _CLIP_ON.match(t):
        return "clipboard_helper", True
    if _CLIP_OFF.match(t):
        return "clipboard_helper", False
    for key, name in _THINGS.items():
        m = re.match(rf"^(?:(?:turn |switch )?(?P<a>on|off|enable|disable|start|stop) (?:the |your |my )?{name}"
                     rf"|(?:turn |switch )?(?:the |your |my )?{name} (?P<b>on|off))(?: please)?$", t)
        if m:
            return key, (m.group("a") or m.group("b")) in ("on", "enable", "start")
    return None


def _named(m: re.Match | None) -> str | None:
    """The app or site meant: a few words at most, and not "it" or "everything"."""
    if m is None:
        return None
    name = tidy_name(next(g for g in m.groups() if g))
    if not name or len(name.split()) > 3 or name in _VAGUE:
        return None
    return "games" if name == "gaming" else name


class TextCommands:
    def __init__(self, h: "CommandHandler") -> None:
        self.h = h

    def commands(self) -> list:
        return [
            (lambda t: _switch(t) is not None, self._set),
            (lambda t: _LANG_SET.match(t) is not None, self._language),
            (lambda t: _READ_TEXT.match(t) is not None,
             lambda t, raw: self._do("read", text=_READ_TEXT.match(raw)["text"])),
            (lambda t: _READ.match(t) is not None, lambda t, raw: self._do("read")),
            (lambda t: _TRANSLATE.match(t) is not None,
             lambda t, raw: self._do("translate", _TRANSLATE.match(t)["lang"] or "")),
            (lambda t: _TRANSLATE_TEXT.match(t) is not None, self._translate_text),
            (lambda t: _SUMMARISE.match(t) is not None, lambda t, raw: self._do("summarise")),
            (lambda t: _EXPLAIN.match(t) is not None, lambda t, raw: self._do("explain")),
            (lambda t: _CLIPS.match(t) is not None, lambda t, raw: self._do("clips")),
            (lambda t: _SAVE.match(t) is not None, lambda t, raw: self._do("save")),
            (lambda t: _named(_ALLOW.match(t)) is not None, lambda t, raw: self._list(_ALLOW, t, "allow")),
            (lambda t: _named(_BLOCK.match(t)) is not None, lambda t, raw: self._list(_BLOCK, t, "block")),
        ]

    @staticmethod
    def _do(verb: str, arg: str = "", text: str = "") -> Reply:
        # No words yet: he has to look at the text first.
        return Reply("", "thinking", f"text:{verb}:{arg}:{text}")

    def _translate_text(self, t: str, raw: str) -> Reply:
        m = _TRANSLATE_TEXT.match(raw)
        text = m["text"] or m["text2"] or m["text3"]
        lang = m["lang"] or m["lang2"] or m["lang3"]
        return self._do("translate", lang.lower(), text.strip(" \"'"))

    def _language(self, t: str, raw: str) -> Reply:
        m = _LANG_SET.match(t)
        lang = (m["lang"] or m["lang2"]).title()
        reply = self.h._reply("text_language", "happy", lang=lang)
        reply.action = f"set:translate_to:{lang}"
        return reply

    def _set(self, t: str, raw: str) -> Reply:
        key, on = _switch(t)
        reply = self.h._reply(f"{key}_{'on' if on else 'off'}", "happy" if on else "content")
        reply.action = f"set:{key}:{'on' if on else 'off'}"
        return reply

    def _list(self, rx: re.Pattern, t: str, how: str) -> Reply:
        name = _named(rx.match(t))
        shown = SITES.get(name) or next((a for a in APPS.values() if a.lower() == name), name[:1].upper() + name[1:])
        reply = self.h._reply(f"guard_{how}", "content" if how == "allow" else "smug", what=shown)
        reply.action = f"guard:{how}:{name}"
        return reply
