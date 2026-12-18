"""Stage 6 commands: reminders, notes, to-dos, countdowns, web search and the
calculator. Each command is a (test, run) pair like the core ones; `run`
may return None to say "not mine after all" so the next command is tried.
"""
from __future__ import annotations

import re
from data.computer import words
from datetime import date
from typing import TYPE_CHECKING, Callable
from urllib.parse import quote_plus

from brain.lines import pick
from brain.reply import Card, Reply
from features import timeparse as tp
from features.calculator import CalcError, calculate
from features.stores import Features

if TYPE_CHECKING:
    from brain.commands import CommandHandler

Command = tuple[Callable[[str], bool], Callable[[str, str], "Reply | None"]]

SITES = {
    "youtube": "https://www.youtube.com", "github": "https://github.com", "gmail": "https://mail.google.com",
    "google": "https://www.google.com", "wikipedia": "https://en.wikipedia.org", "reddit": "https://www.reddit.com",
    "twitter": "https://x.com", "x": "https://x.com", "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com", "linkedin": "https://www.linkedin.com",
    "netflix": "https://www.netflix.com", "spotify": "https://open.spotify.com", "amazon": "https://www.amazon.com",
    "maps": "https://maps.google.com", "google maps": "https://maps.google.com",
    "drive": "https://drive.google.com", "google drive": "https://drive.google.com",
    "calendar": "https://calendar.google.com", "google calendar": "https://calendar.google.com",
    "docs": "https://docs.google.com", "google docs": "https://docs.google.com",
    "outlook": "https://outlook.live.com", "whatsapp": "https://web.whatsapp.com",
    "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai", "stack overflow": "https://stackoverflow.com",
    "stackoverflow": "https://stackoverflow.com", "news": "https://news.google.com", "translate": "https://translate.google.com",
    "google translate": "https://translate.google.com", "twitch": "https://www.twitch.tv", "pinterest": "https://www.pinterest.com",
    "tiktok": "https://www.tiktok.com", "discord": "https://discord.com/app", "notion": "https://www.notion.so",
}
_SITE_NAMES = {"x": "X", "github": "GitHub", "youtube": "YouTube", "linkedin": "LinkedIn", "chatgpt": "ChatGPT",
               "tiktok": "TikTok", "whatsapp": "WhatsApp", "stackoverflow": "Stack Overflow"}

# my/me/I -> your/you/you, for repeating your words back ("call my mum" -> "call your mum").
_SWAP = {"my": "your", "me": "you", "i": "you", "i'm": "you're", "im": "you're", "myself": "yourself",
         "mine": "yours", "i've": "you've", "i'll": "you'll", "am": "are"}


def you_form(text: str) -> str:
    return re.sub(r"\b(?:my|me|i|i'm|im|myself|mine|i've|i'll)\b",
                  lambda m: _SWAP[m.group().lower()], text, flags=re.I)


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _days_text(n: int) -> str:
    if n >= 14 and n % 7 == 0:
        return f"{n // 7} weeks"
    return f"{n} day{'s' * (n != 1)}"


class Productivity:
    def __init__(self, h: "CommandHandler", features: Features) -> None:
        self.h = h
        self.f = features

    def _r(self, key: str, expression: str | None = None, **fields: str) -> Reply:
        reply = self.h._reply(key, expression, **fields)
        # Fields like "your exam" can land at the start of a sentence.
        reply.text = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), reply.text)
        return reply

    # ----- the command table ------------------------------------------------------
    def commands(self) -> list[Command]:
        R = re.compile
        reminders_list = R(r"^(?:show|list|view|see|open|check|what are)\s+(?:me\s+)?(?:my\s+|all\s+)?reminders$"
                           r"|^(?:my\s+)?reminders$|^(?:do i have|any) (?:any )?reminders$")
        notes_list = R(r"^(?:show|list|view|see|open|read)\s+(?:me\s+)?(?:my\s+|all\s+)?notes$|^(?:my\s+)?notes$"
                       r"|^what are my notes$")
        todos_list = R(r"^(?:show|list|view|see|open|check)\s+(?:me\s+)?(?:my\s+|all\s+|the\s+)?"
                       r"(?:tasks|to-?dos|to-?do list|list)$|^(?:my\s+)?(?:tasks|to-?dos|to-?do list)$"
                       r"|^what(?:'s| is| are)? on my (?:list|to-?do list)$|^what do i (?:have|need) to do$")
        countdowns_list = R(r"^(?:show|list|view|see)\s+(?:me\s+)?(?:my\s+|all\s+)?(?:countdowns|events)$"
                            r"|^(?:my\s+)?countdowns$")
        return [
            # reminders
            (lambda t: re.match(r"^(?:please\s+)?(?:remind me|set (?:a |an )?(?:reminder|alarm)|reminder)\b", t)
             is not None and not reminders_list.match(t), self.reminder_set),
            (lambda t: reminders_list.match(t) is not None, self.reminders_show),
            (lambda t: re.match(r"^(?:cancel|delete|remove|clear|stop)\s+(?:all\s+)?(?:my\s+|the\s+)?"
                                r"(?:reminders?|alarms?)\b", t) is not None, self.reminder_cancel),
            # notes
            (lambda t: notes_list.match(t) is not None, self.notes_show),
            (lambda t: re.match(r"^(?:delete|remove|forget|clear)\s+(?:all\s+)?(?:my\s+)?notes?\b", t) is not None,
             self.note_delete),
            (lambda t: re.match(r"^(?:take a note|make a note|add (?:a )?note|write down|jot down|save (?:a )?note"
                                r"|note)(?:\s*[:\-,]\s*|\s+)\S", t) is not None, self.note_add),
            # to-dos
            (lambda t: todos_list.match(t) is not None, self.todos_show),
            (lambda t: re.match(r"^(?:clear|remove|delete)\s+(?:all\s+)?(?:the\s+)?(?:done|completed|finished)"
                                r"(?:\s+(?:tasks|to-?dos))?$", t) is not None, self.todos_clear_done),
            (lambda t: re.match(r"^(?:delete|remove)\s+(?:task|to-?do)\s+\S", t) is not None, self.todo_remove),
            (lambda t: re.match(r"^(?:add (?:a )?(?:task|to-?do)|new (?:task|to-?do)|to-?do|task)(?:\s*[:\-,]\s*|\s+)\S", t)
             is not None or re.match(r"^(?:add|put)\s+.+\s+(?:to|on)\s+(?:my\s+)?(?:to-?do(?:\s+list)?|tasks?|list)$", t)
             is not None, self.todo_add),
            (lambda t: re.match(r"^(?:done|finished|complete|completed|tick off|check off|tick|mark|i (?:did|finished|"
                                r"completed|have finished|'ve finished))\s+\S", t) is not None, self.todo_done),
            # countdowns
            (lambda t: countdowns_list.match(t) is not None, self.countdowns_show),
            (lambda t: re.match(r"^(?:delete|remove|cancel|stop)\s+(?:the\s+|my\s+)?count ?down", t) is not None,
             self.countdown_delete),
            (lambda t: re.match(r"^(?:start |add |set |make |create )?(?:a |an )?count ?down\s+(?:to|for|until|till)\s+\S", t)
             is not None, self.countdown_set),
            (lambda t: re.match(r"^(?:how (?:long|many days|many weeks)\s+(?:is it\s+|are there\s+|left\s+)?"
                                r"(?:until|till|to|before)|days (?:until|till|to|left (?:until|till|to|for)|left)"
                                r"|time (?:until|till)|when is)\s+\S", t) is not None, self.countdown_query),
            (lambda t: re.match(r"^(?:my|the|our)\s+.+\s+is\s+(?:on\s+)?\S", t) is not None, self.countdown_statement),
            # web
            (lambda t: re.match(r"^(?:search youtube for|youtube search(?: for)?|search on youtube for|"
                                r"search youtube|youtube)\s+\S|^play\s+.+\s+on youtube$", t) is not None, self.youtube),
            (lambda t: re.match(r"^(?:search(?: the web| google| online| for)*|google(?: for)?|look up|bing)\s+\S", t)
             is not None, self.search),
            (lambda t: re.match(r"^(?:open|go to|launch|visit|take me to)\s+\S", t) is not None, self.open_site),
        ]

    # ----- reminders ----------------------------------------------------------------
    def reminder_set(self, t: str, raw: str) -> Reply:
        now = self.h._now()
        rest = re.sub(r"^(?:please\s+)?(?:remind me|set (?:a |an )?(?:reminder|alarm)|reminder)\s*(?:to\s+do\s+)?",
                      "", raw, flags=re.I)
        found = tp.find_moment(rest, now)
        if not found:
            return self._r("reminder_no_time", "confused")
        due, spans = found
        if due <= now:
            return self._r("reminder_past", "confused")
        what = tp.cut(rest, spans).strip(" ,.!?")
        what = re.sub(r"^(?:for|at|on)\s+(?=to\b|that\b|about\b)", "", what, flags=re.I)   # "for 6pm to cook"
        what = re.sub(r"\s+(?:please|pls)$", "", what, flags=re.I)
        m = re.match(r"^(to|that|about|of)\s+(.*)$", what, flags=re.I)
        connector, core = (m.group(1).lower(), m.group(2)) if m else ("to", what)
        core = you_form(core.strip()) or "check in"
        if connector == "of":
            connector = "about"
        self.f.reminders.add(core, due)
        when = tp.when_text(due, now)
        reply = self._r("reminder_set", "happy", phrase=f"{connector} {core}", when=when, when_cap=_cap(when))
        reply.reminders_changed = True
        return reply

    def _reminder_card(self) -> Card:
        now = self.h._now()
        items = []
        for i, r in enumerate(self.f.reminders.pending(), 1):
            due = self.f.reminders.due_of(r)
            days = (due.date() - now.date()).days
            when = tp.clock_text(due) if days == 0 else (f"Tomorrow {tp.clock_text(due)}" if days == 1
                                                         else f"{tp.date_text(due.date())}, {tp.clock_text(due)}")
            items.append((f"{i}. {when}: {r['text']}", False))
        return Card("Reminders", items)

    def reminders_show(self, t: str, raw: str) -> Reply:
        if not self.f.reminders.items:
            return self._r("reminders_none", None)
        reply = self._r("reminders_show", "happy")
        reply.card = self._reminder_card()
        return reply

    def reminder_cancel(self, t: str, raw: str) -> Reply:
        num = re.search(r"\b(\d+)\b", t)
        if num:
            item = self.f.reminders.remove(int(num.group(1)))
            if not item:
                return self._r("reminder_not_found", "confused")
            reply = self._r("reminder_cancelled", None, text=item["text"])
        elif re.search(r"\ball\b", t) or (len(self.f.reminders) and re.search(r"reminders\b|alarms\b", t)
                                          and len(self.f.reminders) == 1):
            count = self.f.reminders.clear()
            if not count:
                return self._r("reminders_none", None)
            reply = self._r("reminders_cleared", None, count=str(count))
        elif len(self.f.reminders) == 1:
            item = self.f.reminders.remove(1)
            reply = self._r("reminder_cancelled", None, text=item["text"])
        elif not self.f.reminders.items:
            return self._r("reminders_none", None)
        else:
            reply = self._r("reminder_which", "thinking")
            reply.card = self._reminder_card()
            return reply
        reply.reminders_changed = True
        return reply

    def fired_text(self, item: dict, missed: bool = False) -> str:
        """What he says when a reminder goes off."""
        return pick("reminder_missed" if missed else "reminder_fire", self.h.mode, self.h.rng,
                    text=item["text"], name=self.h._name())

    # ----- notes ----------------------------------------------------------------------
    def note_add(self, t: str, raw: str) -> Reply:
        text = re.sub(r"^(?:take a note|make a note|add (?:a )?note|write down|jot down|save (?:a )?note|note)"
                      r"(?:\s*[:\-,]\s*|\s+)(?:that\s+)?", "", raw, flags=re.I).strip()
        if not text:
            return self._r("notes_none", None)
        self.f.notes.add(text)
        return self._r("note_saved", "happy")

    def notes_show(self, t: str, raw: str) -> Reply:
        if not self.f.notes.items:
            return self._r("notes_none", None)
        reply = self._r("notes_show", "happy")
        reply.card = Card("Notes", [(f"{i}. {n['text']}", False) for i, n in enumerate(self.f.notes.items, 1)])
        return reply

    def note_delete(self, t: str, raw: str) -> Reply:
        if re.search(r"\ball\b|notes$", t) and not re.search(r"\d", t):
            count = self.f.notes.clear()
            return self._r("notes_cleared", None, count=str(count)) if count else self._r("notes_none", None)
        num = re.search(r"\b(\d+)\b", t)
        item = self.f.notes.remove(int(num.group(1))) if num else None
        return self._r("note_deleted", None) if item else self._r("note_not_found", "confused")

    # ----- to-dos ---------------------------------------------------------------------
    def _todo_card(self) -> Card:
        items = [(f"{i}. {x['text']}", x["done"]) for i, x in enumerate(self.f.todos.items, 1)]
        left = len(self.f.todos.open_items())
        return Card("To-do", items, f"{left} left" if left else "All done!")

    def todo_add(self, t: str, raw: str) -> Reply:
        m = re.match(r"^(?:add|put)\s+(.+?)\s+(?:to|on)\s+(?:my\s+)?(?:to-?do(?:\s+list)?|tasks?|list)$", raw, re.I)
        text = m.group(1) if m else re.sub(r"^(?:add (?:a )?(?:task|to-?do)|new (?:task|to-?do)|to-?do|task)"
                                            r"(?:\s*[:\-,]\s*|\s+)", "", raw, flags=re.I)
        text = text.strip(" .")
        self.f.todos.add(text)
        reply = self._r("todo_added", "happy", text=text)
        reply.card = self._todo_card()
        return reply

    def todos_show(self, t: str, raw: str) -> Reply:
        if not self.f.todos.items:
            return self._r("todos_none", None)
        reply = self._r("todos_show", "happy")
        reply.card = self._todo_card()
        return reply

    def todo_done(self, t: str, raw: str) -> Reply | None:
        ref = re.sub(r"^(?:done|finished|complete|completed|tick off|check off|tick|mark|i (?:did|finished|completed|"
                     r"have finished|'ve finished))\s+(?:with\s+)?(?:task\s+|number\s+|no\.?\s*)?", "", t)
        ref = re.sub(r"\s+(?:as\s+)?(?:done|complete|completed|finished|off)$", "", ref).strip()
        item = self.f.todos.find(ref)
        if not item:
            # "i finished my lunch" isn't about the list; numbers and "done X" clearly are.
            if ref.isdigit() or re.match(r"^(?:done|tick|mark|complete|check off)", t):
                return self._r("todo_not_found", "confused")
            return None
        if item["done"]:
            return self._r("todo_already_done", None, text=item["text"])
        self.f.todos.mark_done(str(self.f.todos.items.index(item) + 1))
        key = "todo_all_done" if not self.f.todos.open_items() else "todo_done"
        reply = self._r(key, "celebrating", text=item["text"])
        reply.hop = True
        reply.card = self._todo_card()
        return reply

    def todo_remove(self, t: str, raw: str) -> Reply:
        ref = re.sub(r"^(?:delete|remove)\s+(?:task|to-?do)\s+", "", t)
        item = self.f.todos.remove(ref)
        if not item:
            return self._r("todo_not_found", "confused")
        reply = self._r("todo_removed", None, text=item["text"])
        if self.f.todos.items:
            reply.card = self._todo_card()
        return reply

    def todos_clear_done(self, t: str, raw: str) -> Reply:
        count = self.f.todos.clear_done()
        reply = self._r("todos_cleared", "happy", count=str(count))
        if self.f.todos.items:
            reply.card = self._todo_card()
        return reply

    # ----- countdowns -----------------------------------------------------------------
    def _event(self, name: str) -> str:
        return you_form(name.strip(" ?.!"))

    def _countdown_reply(self, name: str, when: date, saved: bool = False) -> Reply:
        today = self.h._now().date()
        n = (when - today).days
        event = self._event(name)
        fields = {"event": event, "date": tp.date_text(when), "days": _days_text(n)}
        if n < 0:
            return self._r("countdown_past", None, **fields)
        if n == 0:
            return self._r("countdown_today", "celebrating", **fields)
        if n == 1 and not saved:
            return self._r("countdown_tomorrow", "excited", **fields)
        return self._r("countdown_saved" if saved else "countdown_days", "happy" if saved else None, **fields)

    def countdown_set(self, t: str, raw: str) -> Reply:
        rest = re.sub(r"^(?:start |add |set |make |create )?(?:a |an )?count ?down\s+(?:to|for|until|till)\s+",
                      "", raw, flags=re.I)
        today = self.h._now().date()
        found = tp.find_date(rest, today)
        if found:
            name = re.sub(r"\s+(?:on|is|at|which is)$", "", tp.cut(rest, [(found.start, found.end)]), flags=re.I)
            if name:
                self.f.countdowns.set(name, found.value)
                return self._countdown_reply(name, found.value, saved=True)
        known = self.f.countdowns.get(rest, today)
        if known:
            return self._countdown_reply(*known)
        return self._r("countdown_need_date", "thinking", event=self._event(rest))

    def countdown_query(self, t: str, raw: str) -> Reply | None:
        name = re.sub(r"^(?:how (?:long|many days|many weeks)\s+(?:is it\s+|are there\s+|left\s+)?(?:until|till|to|before)"
                      r"|days (?:until|till|to|left (?:until|till|to|for)|left)|time (?:until|till)|when is)\s+",
                      "", raw, flags=re.I)
        name = re.sub(r"\s+(?:left|to go)$", "", name.strip(" ?.!"), flags=re.I)
        today = self.h._now().date()
        known = self.f.countdowns.get(name, today)
        if known:
            return self._countdown_reply(*known)
        if t.startswith("when is"):
            return None                                  # "when is it" etc. isn't ours
        return self._r("countdown_need_date", "thinking", event=self._event(name))

    def countdown_statement(self, t: str, raw: str) -> Reply | None:
        """ "my exam is on Jan 20" saves a countdown, if the rest really is a date."""
        m = re.match(r"^((?:my|the|our)\s+.+?)\s+is\s+(?:on\s+)?(.+)$", raw, re.I)
        if not m:
            return None
        today = self.h._now().date()
        found = tp.find_date(m.group(2), today)
        if not found or tp.cut(m.group(2), [(found.start, found.end)]):
            return None
        self.f.countdowns.set(m.group(1), found.value)
        return self._countdown_reply(m.group(1), found.value, saved=True)

    def countdowns_show(self, t: str, raw: str) -> Reply:
        today = self.h._now().date()
        items = []
        for c in self.f.countdowns.items:
            d = date.fromisoformat(c["date"])
            n = (d - today).days
            left = "today" if n == 0 else "tomorrow" if n == 1 else "passed" if n < 0 else _days_text(n)
            items.append((f"{_cap(self._event(c['name']))}: {left} ({tp.date_text(d)})", n < 0))
        if not items:
            return self._r("countdowns_none", None)
        reply = self._r("countdowns_show", "happy")
        reply.card = Card("Countdowns", items)
        return reply

    def countdown_delete(self, t: str, raw: str) -> Reply:
        name = re.sub(r"^(?:delete|remove|cancel|stop)\s+(?:the\s+|my\s+)?count ?down\s*(?:to\s+|for\s+|until\s+)?",
                      "", raw, flags=re.I)
        item = self.f.countdowns.remove(name) if name else None
        if not item:
            return self._r("countdown_not_found", "confused")
        return self._r("countdown_deleted", None, event=self._event(item["name"]))

    # ----- web ------------------------------------------------------------------------
    def search(self, t: str, raw: str) -> Reply:
        query = re.sub(r"^(?:search(?: the web| google| online| for)*|google(?: for)?|look up|bing)\s+", "",
                       raw, flags=re.I).strip()
        reply = self._r("search", "thinking", query=query)
        reply.url = "https://www.google.com/search?q=" + quote_plus(query)
        return reply

    def youtube(self, t: str, raw: str) -> Reply:
        m = re.match(r"^play\s+(.+)\s+on youtube$", raw, re.I)
        query = m.group(1) if m else re.sub(r"^(?:search youtube for|youtube search(?: for)?|search on youtube for|"
                                            r"search youtube|youtube)\s+", "", raw, flags=re.I)
        reply = self._r("search", "thinking", query=query.strip())
        reply.url = "https://www.youtube.com/results?search_query=" + quote_plus(query.strip())
        return reply

    def open_site(self, t: str, raw: str) -> Reply:
        name = re.sub(r"^(?:open|go to|launch|visit|take me to)\s+(?:the\s+)?", "", t).strip(" .!")
        name = re.sub(r"\s+(?:website|site|please|for me)$", "", name)
        # v2 quick launcher: your folders and installed apps first ("open downloads", "open vs code")
        from features import launcher
        try:
            apps = None
            if name in SITES:        # a site name: only an app with exactly that name beats the website
                apps = {n: p for n, p in launcher.shortcuts().items() if n == launcher.norm(name)
                        and not launcher.is_web_app(p)}
            hit = launcher.resolve(name, apps)
        except Exception:
            hit = None
        if hit is not None:
            kind, label, target = hit
            reply = self._r("launch_folder" if kind == "folder" else "launch_app", "happy", name=label)
            reply.launch = target
            return reply
        if name in SITES:
            reply = self._r("open_site", "happy", site=_SITE_NAMES.get(name, name.title()))
            reply.url = SITES[name]
            return reply
        if re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/\S*)?", name):
            reply = self._r("open_site", "happy", site=name)
            reply.url = "https://" + name
            return reply
        try:
            item = launcher.on_desktop(name)
        except Exception:
            item = None
        if item is not None:
            reply = self._r("launch_app", "happy", name=re.sub(r"[{}]", "", item[0]))
            reply.launch = item[1]
            return reply
        if len(name.split()) > 3 and self.h.ai_ready():        # a whole sentence, not a name: he can work it out
            return Reply("", "thinking", ai_query=raw)
        reply = self._r("open_unknown", "thinking")
        reply.url = "https://www.google.com/search?q=" + quote_plus(name)
        return reply

    # ----- calculator (tried last) -----------------------------------------------------
    def calculator(self, t: str, raw: str) -> Reply | None:
        try:
            result = calculate(raw)
        except ZeroDivisionError:
            return self._r("calc_zero", "confused")
        except (CalcError, ValueError, OverflowError):
            return self._r("calc_bad", "confused")
        if result is None:
            return None
        written, answer = result
        return self._r("calc", "smug" if self.h.mode == "sass" else "happy", sum=written, answer=answer)


HELP = Card("Things I can do", [
    ("Chat: hi, how are you, my name is ...", False),
    ("Time: what time is it, what's the date", False),
    ("Fun: tell me a joke, fun fact, flip a coin, roll 2d20", False),
    ("Maths: what's 45 * 12, 15% of 200", False),
    ("Reminders: remind me in 20 minutes to stretch", False),
    ("Notes: note: buy a charger, show notes", False),
    ("To-dos: add task finish report, show tasks, done 1", False),
    ("Countdowns: countdown to my exam on Jan 20", False),
    ("Focus: start pomodoro, pause, how long left, stop pomodoro", False),
    ("Nudges: water every 45 minutes, stretch off, show nudges", False),
    ("Highlighted text: read this, translate this to French, summarise this", False),
    (words("Voice: hold Ctrl+Space to talk, mute, faster, change your voice"), False),
    ("Web: search cute robots, open youtube", False),
    ("Moods: roast me, motivate me, I'm tired", False),
    ("Modes: sass mode, chill mode", False),
    ("Anything else: just ask (with an AI key)", False),
    ("Bye: closes me", False),
], "Double-click me or press Ctrl+Shift+B to chat")
