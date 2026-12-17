"""Turns what you type (or later, say) into Bofrot's reply.

The handler is plain logic with no Qt, so it can be tested on its own: it
returns a Reply (text, the expression to show after talking, and an optional
action for the app to carry out). The app decides how to animate it.

Commands are tried in order; anything unrecognised gets a confused reply
(stage 9 sends those to the AI brain instead, when it's enabled).
"""
from __future__ import annotations

import random
import re
from datetime import datetime
from typing import Callable

from brain.lines import FACTS, JOKES, pick, pick_from
from brain.mind import Mind
from brain.focus import Focus
from brain.voice_cmds import VoiceCommands
from brain.text_cmds import TextCommands
from brain.productivity import HELP, Productivity
from brain.stats_cmds import StatsCommands
from brain.pc_cmds import PcCommands, plain, two_things
from brain.reply import Card, Reply  # noqa: F401  (Reply is part of this module's API)
from data.memory import Memory
from features.stores import Features


_GREETING = re.compile(
    r"^(?:hi+|hello+|hey+|heya|hiya|yo+|howdy|sup|wassup|what'?s up|good (?:morning|afternoon|evening|day)"
    r"|greetings)\b[\s,!.]*(?:there|bofrot|buddy|friend)?[\s,!.]*",
    re.I)
_NAME_SET = re.compile(r"^(?:my name is|my name'?s|call me|name'?s)\s+(.+)$", re.I)
_BDAY_SET = re.compile(r"^(?:my (?:birthday|bday|b-day)(?: is|'s)?(?: on)?|i was born on|i was born)\s+(.+)$", re.I)
_BDAY_TODAY = re.compile(r"^(?:it'?s|today is|today'?s) my (?:birthday|bday|b-day)\b", re.I)
_BDAY_ASK = re.compile(r"\b(?:when(?:'?s| is) my (?:birthday|bday)|do you know my (?:birthday|bday)"
                       r"|how (?:long|many days) (?:until|till|to) my (?:birthday|bday))\b", re.I)
_HABIT_ADD = re.compile(r"^(?:track|start tracking|new habit|add (?:a )?habit|add habit|habit)[: ]+(?:my )?(.+?)[.!]*$", re.I)
_HABIT_DEL = re.compile(r"^(?:stop tracking|delete (?:the )?habit|remove (?:the )?habit|untrack)[: ]+(.+?)[.!]*$", re.I)
_HABIT_SHOW = re.compile(r"^(?:show |list |see )?(?:me )?(?:my |all )?habits(?: tracker)?[?!.]*$|^how are my habits[?!.]*$"
                         r"|^habit (?:tracker|streaks?)[?!.]*$", re.I)
_HABIT_UNDO = re.compile(r"^(?:undo|i didn'?t (?:actually )?(?:do )?)\s*(.+?)(?: today)?[.!]*$", re.I)
_HABIT_DONE = re.compile(r"^(?:i |just )?(?:did|done|finished|completed|went to|went|had|read|prayed|ran|worked out|"
                         r"meditated|studied|practised|practiced|drank|exercised)\b(.*?)(?: today| just now| this morning|"
                         r" this evening| tonight)?[.!]*$|^(.+?) (?:done|complete|finished)(?: today)?[.!]*$", re.I)
_FOCUS_SCORE = re.compile(r"^(?:(?:my |the |what(?:'s| is) my )?(?:weekly )?focus (?:score|report)|weekly (?:focus )?report"
                          r"|how (?:did i do|focused was i|productive was i) (?:this|last) week|how was my week"
                          r"|(?:give me |show me )?my week(?:ly)? (?:in )?(?:review|report|score))[?!.]*$", re.I)
_BRIEF = re.compile(r"^(?:(?:give me |do )?(?:my |the |a )?(?:morning |daily )?briefing|brief me|what(?:'s| is) on "
                    r"(?:for )?today|what(?:'s| is) (?:on )?my (?:day|schedule)(?: like)?(?: today)?|what do i have "
                    r"(?:on )?today|how(?:'s| does) my day look(?: like)?|plan for today|what(?:'s| is) the plan(?: today)?)[?!.]*$", re.I)
_CITY_SET = re.compile(r"^(?:my city is|i live in|i'?m in|i am in|set (?:my )?(?:weather )?city to|"
                       r"my location is|weather city is)\s+(.+?)[.!]*$", re.I)
_WEATHER_ASK = re.compile(r"^(?:what(?:'s| is) the weather(?: like)?(?: today| now| outside)?|how(?:'s| is) the weather"
                          r"(?: today| outside)?|weather|is it (?:hot|cold) (?:outside|today)|what(?:'s| is) the "
                          r"temperature(?: outside)?)[?!.]*$", re.I)
_AGE_ASK = re.compile(r"^(?:how old are you|what(?:'s| is) your age|when were you born|how long have we been "
                      r"(?:together|friends)|how many days (?:old )?are you|your age)[?!.]*$", re.I)
_NAME_ASK = re.compile(r"\b(?:what'?s|what is|do you know|say|tell me) my name\b|^who am i\b", re.I)
_DICE = re.compile(r"\b(\d{1,2})?\s*d(\d{1,3})\b", re.I)
# "I'm (so) tired", "feeling a bit down", ...
_FEEL = r"\b(?:i'?m|im|i am|i feel|feeling|i'?m feeling)\s+(?:so |really |very |a bit |a little |kinda |super |pretty )?"
_YOU_ARE = r"\b(?:you'?re|you are|ur|you look|youre)\s+(?:so |really |very |such an? |an? |the |kinda )?"
_COUNT = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "2": 2, "3": 3, "4": 4, "5": 5}


def _norm(text: str) -> str:
    """Tidy spacing, quotes and trailing punctuation (case kept)."""
    text = text.strip().replace("\u2019", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .!?,")


def _tidy_name(raw: str) -> str | None:
    # "Ama, nice to meet you" -> "Ama"; keep at most three words.
    raw = re.split(r"[,.!?;]| and | but ", raw.strip())[0]
    words = [w for w in re.findall(r"[^\W\d_][\w'-]*", raw)][:3]
    if not words:
        return None
    name = " ".join(w[:1].upper() + w[1:] for w in words)
    return name[:30]

_ASK = re.compile(r"^(?:please\s+)?(?:ask(?: the)? (?:ai|brain|groq)|ask(?!\s+me\b)(?: you)?|question)[:,]?\s+(.+)$", re.I)
# Lines that move his mood (features/mood.py EVENTS).
MOOD_EVENTS = {"compliment": "compliment", "love": "compliment", "thanks": "thanks", "sorry": "sorry",
               "insult": "insult", "todo_done": "task", "todo_all_done": "all_tasks"}


_KNOW = re.compile(r"^(?:what|everything) (?:do |have )?you (?:know|remember|learned|learnt) about me$"
                   r"|^what(?:'s| is) in your memory$|^show (?:me )?your memory$")
_FORGET_ALL = re.compile(r"^(?:forget|delete|erase|clear) (?:everything|all|all that|what)(?: that)?(?: you)?"
                         r"(?: know| remember| learned)? about me$|^(?:clear|wipe|erase) your memory$")
_SELF = re.compile(r"^(?:just )?be yourself(?: again)?$|^(?:go )?back to (?:normal|yourself|your old self)$"
                   r"|^act normal(?: again)?$|^reset your personality$")
LOOSE_WORDS = 4                # rules that match a word anywhere only win in messages this short (with an AI key)


def _loose(handler):
    """Mark a rule that matches a word anywhere ("date", "coin"). In a longer message it's
    probably about something else, so the AI gets it when there's a key."""
    def run(t: str, raw: str):
        return handler(t, raw)
    run.loose = True
    return run


def _chat(handler):
    """Mark a chit-chat rule: with an AI key, the AI answers it instead (the
    built-in line is kept as a backup for when the AI can't be reached)."""
    def run(t: str, raw: str):
        return handler(t, raw)
    run.chatty = True
    return run


class CommandHandler:
    def __init__(self, memory: Memory, mode: Callable[[], str],
                 rng: random.Random | None = None, clock: Callable[[], datetime] = datetime.now,
                 features: Features | None = None) -> None:
        self.memory = memory
        self._mode = mode
        self.rng = rng or random.Random()
        self._clock = clock
        self.features = features or Features()          # in-memory unless the app passes saved ones
        self.productivity = Productivity(self, self.features)
        self.focus = Focus(self, self.features)
        self.voice = VoiceCommands(self)
        self.text = TextCommands(self)
        self.pc = PcCommands(self)
        self.stats = StatsCommands(self)
        self.system: Callable[[], object] = lambda: None             # set by the app: latest Snapshot
        self.voice_names: Callable[[], list[str]] = lambda: []      # set by the app
        self.ai_ready: Callable[[], bool] = lambda: False             # set by the app: key present
        self.hunger_level: Callable[[], tuple[str, int]] = lambda: ("full", 0)   # set by the app (v2)
        self.age_days: Callable[[], int] = lambda: 0                         # set by the app (v2)
        self.locate_city: Callable[[str], None] = lambda city: None          # set by the app (v2)
        self.weather_now: Callable[[], dict | None] = lambda: None           # set by the app (v2)
        self.mind = Mind(memory)                                             # who he is, what he knows about you
        self._unknowns = 0
        self._commands: list[tuple[Callable[[str], bool], Callable[[str, str], Reply | None]]] = [
            (lambda t: bool(_KNOW.match(t)), self._mind_show),
            (lambda t: bool(_FORGET_ALL.match(t)), self._mind_wipe),
            (lambda t: bool(_SELF.match(t)), self._be_yourself),
            (lambda t: bool(_BDAY_TODAY.match(t)), self._bday_today),
            (lambda t: bool(_BDAY_SET.match(t)), self._bday_set),
            (lambda t: bool(_BDAY_ASK.search(t)), self._bday_ask),
            *self.text.commands(),
            *self.voice.commands(),
            *self.focus.commands(),
            *self.stats.commands(),
            *self.pc.commands(),
            *self.productivity.commands(),
            (lambda t: bool(_AGE_ASK.match(t)), self._age_ask),
            (lambda t: bool(_HABIT_SHOW.match(t)), self._habits_show),
            (lambda t: bool(_HABIT_ADD.match(t)), self._habit_add),
            (lambda t: bool(_HABIT_DEL.match(t)), self._habit_del),
            (lambda t: self._habit_done_match(t) is not None, self._habit_done),
            (lambda t: self._habit_undo_match(t) is not None, self._habit_undo),
            (lambda t: bool(_FOCUS_SCORE.match(t)), self._focus_score),
            (lambda t: bool(_BRIEF.match(t)), self._briefing),
            (lambda t: bool(_CITY_SET.match(t)), self._city_set),
            (lambda t: bool(_WEATHER_ASK.match(t)), self._weather_ask),
            (lambda t: bool(_NAME_SET.match(t)), self._name_set),
            (lambda t: bool(_NAME_ASK.search(t)), self._name_ask),
            (lambda t: re.fullmatch(r"(?:switch to |go |turn on |enable |use )?(?:sass|sassy)(?: mode)?"
                                    r"|be (?:sassy|mean|rude|savage)", t) is not None,
             lambda t, raw: self._mode_switch("sass")),
            (lambda t: re.fullmatch(r"(?:switch to |go |turn on |enable |use )?chill(?: mode)?"
                                    r"|be (?:nice|calm|kind|chill)|calm down", t) is not None,
             lambda t, raw: self._mode_switch("chill")),
            (lambda t: re.search(r"\b(?:switch|toggle|change|swap|flip) (?:your |the )?(?:mode|personality)\b"
                                 r"|\bother mode\b", t) is not None,
             lambda t, raw: self._mode_switch("chill" if self.mode == "sass" else "sass")),
            (lambda t: re.search(r"\b(?:what|which) mode\b|\bcurrent mode\b|are you in (?:sass|chill)", t)
             is not None,
             lambda t, raw: self._reply("mode_status", "smug" if self.mode == "sass" else "chill")),
            (lambda t: re.fullmatch(r"help|what can you do|commands|what do you do|\?", t) is not None,
             self._help),
            (lambda t: re.match(r"(?:bye|goodbye|good bye|bye bye|quit|exit|see (?:you|ya)|later|good ?night)\b", t)
             is not None, self._bye),
            (lambda t: re.search(r"\b(?:what time|the time|time is it|current time)\b|^time$", t) is not None,
             _loose(lambda t, raw: self._reply("time", None, time=self._now().strftime("%I:%M %p").lstrip("0")))),
            (lambda t: re.search(r"\bwhat day\b|\bwhich day\b|^day$|\bday is it\b|\bday of the week\b", t) is not None,
             _loose(lambda t, raw: self._reply("day", None, day=self._now().strftime("%A")))),
            (lambda t: re.search(r"\bdate\b|\bwhat'?s today\b|\bwhat is today\b", t) is not None,
             _loose(lambda t, raw: self._reply("date", None, date=self._date_text()))),
            (lambda t: re.search(r"\bjoke\b|make me laugh|something funny", t) is not None, _chat(self._joke)),
            (lambda t: re.search(r"\bfacts?\b|tell me something", t) is not None, _chat(self._fact)),
            (lambda t: re.search(r"\bcoin\b|heads or tails", t) is not None, _loose(self._coin)),
            (lambda t: re.search(r"\broll\b|\bdice\b|\bdie\b", t) is not None, _loose(self._dice)),
            (lambda t: re.search(r"how are you|how'?s it going|how do you do|you good|how have you been", t)
             is not None, _chat(lambda t, raw: self._reply("how_are_you", "happy"))),
            (lambda t: re.search(r"who are you|what are you|what'?s your name|what is your name", t) is not None,
             _chat(lambda t, raw: self._reply("who_are_you", "happy"))),
            (lambda t: re.search(r"who (?:made|created|built|programmed) you|who'?s your (?:creator|maker)", t)
             is not None, lambda t, raw: self._reply("who_made_you", "happy")),
            (lambda t: re.search(r"\bare you (?:an? )?(?:ai|robot|real|alive|human|bot|person)\b", t) is not None,
             _chat(lambda t, raw: self._reply("are_you_ai", "thinking"))),
            # Mood and feelings (sad/stressed before happy: "not good" is not good).
            (lambda t: re.search(_FEEL + r"(?:sad|down|lonely|upset|depressed|unhappy|not (?:ok|okay|good|great|well)"
                                 r"|bad|awful|terrible|miserable)\b", t) is not None,
             _chat(lambda t, raw: self._reply("user_sad", "love"))),
            (lambda t: re.search(_FEEL + r"(?:stressed|anxious|overwhelmed|nervous|worried|panicking|freaking out)"
                                 r"|\bstressed out\b|\btoo much work\b", t) is not None,
             _chat(lambda t, raw: self._reply("user_stressed", "chill"))),
            (lambda t: re.search(_FEEL + r"(?:tired|sleepy|exhausted|drained|worn out|knackered)\b", t) is not None,
             _chat(lambda t, raw: self._reply("user_tired", "tired"))),
            (lambda t: re.search(_FEEL + r"bored\b|^bored$|\bso bored\b|\bboring day\b", t) is not None,
             _chat(lambda t, raw: self._reply("user_bored", "thinking"))),
            (lambda t: re.search(_FEEL + r"(?:happy|great|good|awesome|amazing|excited|well|fantastic|wonderful)\b", t)
             is not None, _chat(self._user_happy)),
            (lambda t: re.search(r"\b(?:thanks|thank you|thank u|thx|ty|cheers)\b", t) is not None,
             _loose(lambda t, raw: self._reply("thanks", "love"))),
            (lambda t: re.search(r"\bmotivat|\bencourage me\b|\bpep talk\b|\bcheer me up\b"
                                 r"|\bi can'?t do (?:this|it)\b|\bi give up\b", t) is not None, _chat(self._motivate)),
            (lambda t: re.search(r"\broast\b", t) is not None,
             _chat(lambda t, raw: self._reply("roast", "smug" if self.mode == "sass" else "happy"))),
            # What you think of him.
            (lambda t: re.search(r"\b(?:i )?love (?:you|u)\b|\bilu\b", t) is not None,
             _chat(lambda t, raw: self._reply("love", "love"))),
            (lambda t: re.search(_YOU_ARE + r"(?:dumb|stupid|useless|annoying|ugly|bad|boring|trash|lame|weird|idiot)\b"
                                 r"|\bshut up\b|\bi hate (?:you|u)\b|\bgo away\b", t) is not None,
             _chat(lambda t, raw: self._reply("insult", "smug" if self.mode == "sass" else "sad"))),
            (lambda t: re.search(_YOU_ARE + r"(?:cute|adorable|awesome|great|amazing|best|smart|clever|cool|funny|"
                                 r"nice|sweet|good|helpful|lovely|brilliant)\b"
                                 r"|\bgood (?:job|bot|boy|robot|work)\b|\bwell done\b|\bi like (?:you|u)\b", t)
             is not None, _chat(lambda t, raw: self._reply("compliment", "love"))),
            # Little reactions.
            (lambda t: re.fullmatch(r"(?:lol|lmao|rofl|haha\w*|hehe\w*|xd|:d|that'?s funny)", t) is not None,
             _chat(lambda t, raw: self._reply("laugh", "happy"))),
            (lambda t: re.search(r"\bsorry\b|\bmy bad\b|\bapologi[sz]e", t) is not None,
             _chat(lambda t, raw: self._reply("sorry", "love" if self.mode == "chill" else "smug"))),
            (lambda t: re.fullmatch(r"(?:(?:i'?m |im |i am )?(?:ok|okay|fine|alright)(?: thanks| thank you)?|k|kk|"
                                    r"cool|nice|great|sure|yes|yeah|yep|yup|no|nope|nah|good|awesome|wow|oh|hmm+|"
                                    r"ah|i see)", t) is not None,
             _chat(lambda t, raw: self._reply("ack", None))),
        ]

    # ----- entry point ------------------------------------------------------
    def handle(self, text: str) -> Reply:
        raw = _norm(text)
        t = raw.lower()
        if not t:
            return Reply("")
        # "hey bofrot, what time is it" -> handle the question; a bare "hey" -> greet.
        m = _GREETING.match(t)
        if m:
            raw = raw[m.end():].strip(" ,.!?")
            t = raw.lower()
            if not t:
                return self._greet()
        ask = _ASK.match(raw)
        if ask:
            return self._to_ai(ask.group(1))
        if self.ai_ready() and two_things(raw):           # one job after another: he plans it himself
            return Reply("", "thinking", ai_query=_norm(text))
        bare = plain(raw)                                 # "could you open youtube for me please"
        tries = [(c, t, raw) for c in self._commands]
        if bare != raw:
            tries += [(c, bare.lower(), bare) for c in self._commands]
        for (test, run), t, raw in tries:
            if test(t):
                reply = run(t, raw)
                if reply is not None and getattr(run, "loose", False) and len(t.split()) > LOOSE_WORDS \
                        and self.ai_ready():
                    return Reply("", "thinking", ai_query=_norm(text), mood=reply.mood, fallback=reply)
                if reply is not None and getattr(run, "chatty", False) and self.ai_ready():
                    # Chit-chat: a real answer beats a canned line. Keep the mood
                    # effect, and the canned line in case the AI is unreachable.
                    return Reply("", "thinking", ai_query=raw, mood=reply.mood, fallback=reply)
                if reply is not None:
                    return reply
        reply = self.productivity.calculator(t, raw)
        if reply is not None:
            return reply
        if self.ai_ready():
            return Reply("", "thinking", ai_query=_norm(text))
        self._unknowns += 1
        if self._unknowns % 3 == 1:                    # now and then, say how to get smarter
            return self._reply("unknown_ai_hint", "confused")
        return self._reply("unknown", "confused")

    def run(self, text: str) -> Reply | None:
        """Run a command the AI chose. Only real commands: no chit-chat, and None if it isn't one."""
        raw = plain(_norm(text))
        t = raw.lower()
        for test, run in self._commands:
            if t and not getattr(run, "chatty", False) and test(t):
                reply = run(t, raw)
                if reply is not None:
                    return None if reply.ai_query else reply
        to = re.match(r"(?:switch to|bring up|focus on) (.+)", raw, re.I)
        if to:                                            # not open: he should hear that, not "no such command"
            return Reply("", "happy", "pc:front:" + to.group(1))
        return self.productivity.calculator(t, raw) if t else None

    # ----- who he is, and what he knows about you --------------------------------------------
    def _mind_show(self, t: str, raw: str) -> Reply:
        if not self.mind.facts:
            return self._reply("mind_no_facts", "content")
        reply = self._reply("mind_facts", "smug" if self.mode == "sass" else "happy")
        reply.card = Card("What I know about you", [(f, False) for f in self.mind.facts[-12:]],
                          'Say "forget that ..." or "forget everything about me"')
        return reply

    def _mind_wipe(self, t: str, raw: str) -> Reply:
        self.mind.forget_all()
        return self._reply("mind_forgot", "dizzy")

    def _be_yourself(self, t: str, raw: str) -> Reply:
        self.mind.become("")
        reply = self._reply("persona_reset", "happy")
        reply.action = "persona:changed"
        return reply

    def _to_ai(self, question: str) -> Reply:
        if not self.ai_ready():
            return self._reply("ai_no_key", "sad")
        return Reply("", "thinking", ai_query=question)

    # ----- helpers ---------------------------------------------------------
    @property
    def mode(self) -> str:
        return self._mode() if self._mode() in ("chill", "sass") else "chill"

    def _now(self) -> datetime:
        return self._clock()

    def _date_text(self) -> str:
        d = self._now()
        return f"{d.strftime('%A')}, {d.day} {d.strftime('%B %Y')}"

    def _name(self) -> str:
        return self.memory.name or "friend"

    def _reply(self, key: str, expression: str | None, **fields: str) -> Reply:
        fields.setdefault("name", self._name())
        return Reply(pick(key, self.mode, self.rng, **fields), expression, mood=MOOD_EVENTS.get(key))

    # ----- commands ----------------------------------------------------------
    def _greet(self) -> Reply:
        hour = self._now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        reply = self._reply("greet", "happy", greeting=greeting)
        reply.hop = True
        return reply

    def _help(self, t: str, raw: str) -> Reply:
        reply = self._reply("help", "happy")
        reply.card = HELP
        return reply

    def _name_set(self, t: str, raw: str) -> Reply:
        m = _NAME_SET.match(raw) or _NAME_SET.match(t)
        name = _tidy_name(m.group(1)) if m else None
        if not name:
            return self._reply("unknown", "confused")
        self.memory.set("name", name)
        return self._reply("name_set", "love", name=name)

    # ----- your birthday (v2) ------------------------------------------------------
    def _bday_set(self, t: str, raw: str) -> Reply:
        from features import birthday as B
        m = _BDAY_SET.match(t)
        md = B.parse(m.group(1)) if m else None
        if md is None:
            return self._reply("bday_confused", "confused")
        value = B.store(*md)
        self.memory.set("birthday", value)
        from datetime import date
        if B.is_today(value, date.today()):
            return Reply(pick("bday_today_set", self.mode, self.rng, name=self._name()), "celebrating",
                         "party:now")
        if t.startswith("my "):
            try:
                self.productivity.countdown_statement(t, raw)   # keeps the birthday countdown too
            except Exception:
                pass
        return self._reply("bday_set", "love", date=B.pretty(value),
                           days=str(B.days_until(value, date.today())))

    def _bday_today(self, t: str, raw: str) -> Reply:
        from datetime import date
        from features import birthday as B
        today = date.today()
        self.memory.set("birthday", B.store(today.month, today.day))
        return Reply(pick("bday_today_set", self.mode, self.rng, name=self._name()), "celebrating", "party:now")

    def _bday_ask(self, t: str, raw: str) -> Reply:
        from datetime import date
        from features import birthday as B
        value = self.memory.get("birthday")
        if not B.load(value):
            return self._reply("bday_unknown", "confused")
        days = B.days_until(value, date.today())
        if days == 0:
            return self._reply("bday_is_today", "celebrating")
        return self._reply("bday_known", "happy", date=B.pretty(value), days=str(days))

    # ----- habits (v2) ------------------------------------------------------------
    def _habit_card(self) -> Card:
        from features import habits as H
        today = self._clock().date()
        items = []
        for h in self.features.habits.items:
            s = H.streak(h, today)
            tail = f"{s}-day streak" if s >= 2 else ("done today" if H.done_on(h, today) else "")
            items.append((f"{H.week_marks(h, today)}  {h['name']}" + (f" ({tail})" if tail else ""), False))
        return Card("Habits", items, "the last 7 days, today on the right")

    def _habits_show(self, t: str, raw: str) -> Reply:
        if not self.features.habits.items:
            return self._reply("habit_none", "thinking")
        reply = self._reply("habit_show", "happy")
        reply.card = self._habit_card()
        return reply

    def _habit_add(self, t: str, raw: str) -> Reply:
        name = _HABIT_ADD.match(t).group(1)
        h, new = self.features.habits.add(name)
        reply = self._reply("habit_added" if new else "habit_exists", "happy" if new else "thinking", habit=h["name"])
        reply.card = self._habit_card()
        return reply

    def _habit_del(self, t: str, raw: str) -> Reply:
        h = self.features.habits.remove(_HABIT_DEL.match(t).group(1))
        if h is None:
            return self._reply("habit_unknown", "confused")
        return self._reply("habit_removed", None, habit=h["name"])

    def _habit_done_match(self, t: str) -> dict | None:
        if not self.features.habits.items:
            return None
        m = _HABIT_DONE.match(t.strip())
        if not m:
            return None
        verb = t.split()[0:2]
        what = (m.group(1) if m.group(1) is not None else m.group(2) or "").strip()
        # "I read" / "I prayed" / "I ran": the verb itself can be the habit.
        for candidate in (what, t):
            if candidate:
                h = self.features.habits.find(candidate)
                if h is not None:
                    return h
        return None

    def _habit_done(self, t: str, raw: str) -> Reply:
        from features import habits as H
        h = self._habit_done_match(t)
        today = self._clock().date()
        if not self.features.habits.done(h, today):
            return self._reply("habit_already", "happy", habit=h["name"])
        s = H.streak(h, today)
        key = "habit_streak" if s >= 3 else "habit_done"
        reply = self._reply(key, "celebrating" if s >= 3 else "happy", habit=h["name"], days=str(s))
        reply.hop = True
        reply.mood = "task"
        reply.card = self._habit_card()
        return reply

    def _habit_undo_match(self, t: str) -> dict | None:
        m = _HABIT_UNDO.match(t.strip())
        return self.features.habits.find(m.group(1)) if m and self.features.habits.items else None

    def _habit_undo(self, t: str, raw: str) -> Reply:
        h = self._habit_undo_match(t)
        self.features.habits.undo(h, self._clock().date())
        return self._reply("habit_undone", None, habit=h["name"])

    def focus_report(self, end=None) -> Reply:
        """The focus score for the 7 days ending `end` (default today) (v2)."""
        from features import focusreport as Fr
        end = end or self._clock().date()
        w = Fr.week(self.features.pomodoro.history, end)
        if not w.sessions and not w.prev_minutes:
            return self._reply("focus_week_none", "thinking")
        diff = w.minutes - w.prev_minutes
        trend = "up" if diff > 10 else "down" if diff < -10 else "same"
        reply = self._reply(f"focus_week_{w.grade.lower()}", {"A": "celebrating", "B": "happy", "C": "content",
                                                               "D": "thinking", "F": "grumpy"}[w.grade],
                            score=str(w.score), time=Fr.hm(w.minutes), sessions=str(w.sessions), days=str(w.days))
        extra = self._reply(f"focus_trend_{trend}", None, diff=Fr.hm(abs(diff))).text if w.prev_minutes else ""
        if extra:
            reply.text = f"{reply.text} {extra}"
        reply.card = Fr.card(w)
        return reply

    def _focus_score(self, t: str, raw: str) -> Reply:
        return self.focus_report()

    def briefing(self, morning: bool = False) -> Reply:
        """What's on today (v2). `morning`: the automatic one, after good morning."""
        from features import briefing as Br
        parts, card = Br.build(self.features, self._clock(), self.memory.get("birthday"), self.weather_now())
        if not parts:
            reply = self._reply("brief_empty", "chill" if not morning else "happy")
        else:
            reply = self._reply("brief_morning" if morning else "brief", "happy", today=Br.sentence(parts))
        reply.card = card
        return reply

    def _briefing(self, t: str, raw: str) -> Reply:
        return self.briefing()

    def _city_set(self, t: str, raw: str) -> Reply:
        m = _CITY_SET.match(raw.strip()) or _CITY_SET.match(t)
        city = m.group(1).strip().strip("\"'") if m else ""
        if not city or len(city) > 60:
            return self._reply("unknown", "confused")
        self.locate_city(city)
        return self._reply("weather_looking", "thinking", city=city)

    def _weather_ask(self, t: str, raw: str) -> Reply:
        from features.weather import describe
        now = self.weather_now()
        if now is None:
            return self._reply("weather_need_city", "thinking")
        if now.get("temp") is None:
            return self._reply("weather_unknown", "thinking", city=now["place"])
        sky = describe(now.get("code"))
        return self._reply(f"weather_now_{now['feel']}", {"hot": "hot", "cold": "cold"}.get(now["feel"], "happy"),
                           city=now["place"], temp=f"{round(now['temp'])}°C", sky=sky or "out there")

    def _age_ask(self, t: str, raw: str) -> Reply:
        from features.age import VETERAN_DAYS, describe
        days = self.age_days()
        key = "age_ask_veteran" if days >= VETERAN_DAYS else "age_ask"
        return self._reply(key, "happy", age=describe(days), left=str(max(0, VETERAN_DAYS - days)))

    def _name_ask(self, t: str, raw: str) -> Reply:
        if self.memory.name:
            return self._reply("name_known", "happy")
        return self._reply("name_unknown", "confused")

    def _mode_switch(self, mode: str) -> Reply:
        expression = "smug" if mode == "sass" else "chill"
        if mode == self.mode:
            return self._reply("mode_already", expression)
        # Announced in the new mode's voice.
        reply = Reply(pick("mode_on", mode, self.rng, name=self._name()), expression, f"mode:{mode}")
        return reply

    def _user_happy(self, t: str, raw: str) -> Reply:
        reply = self._reply("user_happy", "celebrating")
        reply.hop = True
        return reply

    def _motivate(self, t: str, raw: str) -> Reply:
        reply = self._reply("motivate", "excited")
        reply.hop = True
        return reply

    def _bye(self, t: str, raw: str) -> Reply:
        reply = self._reply("bye", "happy")          # the waving pose
        reply.action = "quit"
        return reply

    def _joke(self, t: str, raw: str) -> Reply:
        intro = pick("joke_intro", self.mode, self.rng)
        return Reply(intro + pick_from(JOKES, "joke", self.rng), "excited")

    def _fact(self, t: str, raw: str) -> Reply:
        intro = pick("fact_intro", self.mode, self.rng)
        return Reply(intro + pick_from(FACTS, "fact", self.rng), "smug" if self.mode == "sass" else "happy")

    def _coin(self, t: str, raw: str) -> Reply:
        side = self.rng.choice(["Heads", "Tails"])
        return self._reply("coin", "surprised", side=side)

    def _dice(self, t: str, raw: str) -> Reply:
        count, sides = 1, 6
        m = _DICE.search(t)
        if m:
            count, sides = int(m.group(1) or 1), int(m.group(2))
        else:
            w = re.search(r"\b(a|one|two|three|four|five|[2-5])\s+(?:dice|die)\b", t)
            if w:
                count = _COUNT[w.group(1)]
        count, sides = max(1, min(count, 10)), max(2, min(sides, 1000))
        rolls = [self.rng.randint(1, sides) for _ in range(count)]
        roll = str(rolls[0]) if count == 1 else f"{' + '.join(map(str, rolls))} = {sum(rolls)}"
        reply = self._reply("dice", "excited", roll=roll)
        reply.hop = True
        return reply
