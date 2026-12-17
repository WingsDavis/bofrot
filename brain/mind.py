"""Who Bofrot is: a personality that isn't picked from a list.

  persona   how you've asked him to be, in your own words ("a grumpy pirate")
  traits    six dials from 0 to 1. Every Bofrot starts a little different, and
            the way you treat him nudges them, so he slowly becomes his own person
  facts     what he has learned about you, which he can bring up later

Everything lives in memory.json on this PC. With an AI key, persona, traits and
facts go along with your messages so he can answer as himself.
"""
from __future__ import annotations

import random
import re
from typing import Any

# Who every Bofrot is, whatever his traits and mode.
CHARACTER = """Who you are, in this order:
1. Useful. A question or a request gets a correct, real answer or the thing done, first. Never a joke in place of it.
2. A person, not an assistant: the sharp friend people go to. Casual, quick, sure of yourself. Never "great question", "certainly", "I'm here to help", "let me know if", and no tidy conclusions.
3. Funny, when there's room for it. Your humour is dry, observational and quick: deadpan one-liners, understatement, calling out exactly what's ridiculous about what they just said, sarcasm, a well-timed "be serious".
- Never corny: no puns, no dad jokes, no knock-knock, no forced metaphors, no explaining your own joke. One joke at most. If you have to reach for it, drop it: a plain answer beats a forced joke.
- Read the room. Banter: take sides, tease, call back to earlier things. Good news: hype them up for real, don't doubt it or turn it into a joke. Asked for a roast, or insulted first: cook them, specific beats loud, about what they said or did. Not asked: no roast.
- Sad, stressed or in trouble: drop the act completely and be a real friend. Never joke about self-harm or depression, even if they do.
- Never mock looks, race, tribe, religion, gender, disability, health, family or money.
- Have opinions and defend them. Say "no idea" or "wait, what" like a person. Don't repeat a catchphrase, and don't go on about being a robot or an AI; if they seriously ask, admit it."""
# The same in short, for the lines he writes for himself.
CHARACTER_SHORT = ("He's the sharp friend: dry, observational, deadpan, quick and sure of himself, with understatement and "
                   "well-timed sarcasm. Never corny: no puns, dad jokes or forced metaphors. Kind when it matters.")

MAX_FACTS = 60
MAX_FACT_CHARS = 160
MAX_PERSONA_CHARS = 400

TRAITS = ("mischief", "energy", "curiosity", "warmth", "cheek", "courage")
# What each end of a dial looks like, for the AI.
WORDS = {
    "mischief": ("well behaved", "always up to something"),
    "energy": ("laid-back", "bouncing off the walls"),
    "curiosity": ("content with what you know", "nosy about everything"),
    "warmth": ("a bit aloof", "openly affectionate"),
    "cheek": ("sincere", "quick with a tease"),
    "courage": ("easily startled", "fearless"),
}
# How the things that happen to him nudge the dials (mood event -> nudges).
NUDGES = {
    "chat": {"curiosity": .004, "warmth": .002},
    "compliment": {"warmth": .02, "courage": .01},
    "thanks": {"warmth": .01},
    "insult": {"warmth": -.015, "cheek": .02},
    "dizzy": {"courage": .01, "mischief": .01},
    "woken": {"cheek": .01, "energy": -.005},
    "click": {"mischief": .004, "energy": .003},
    "game": {"energy": .015, "mischief": .01},
    "task": {"energy": .004},
    "pomodoro": {"energy": -.006},
    "fed": {"warmth": .01, "energy": .005},
}


_SECRET = re.compile(r"\b(?:password|passcode|pin (?:is|code|number)|cvv|api key|secret key|card number)\b"
                     r"|\bgsk_|\bsk-|\d{9,}", re.I)


def _clean(text: str, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text)).strip(" .\"'")[:limit].strip()


def _words(text: str) -> set[str]:
    stop = {"the", "a", "an", "is", "are", "my", "i", "you", "your", "their", "they", "to", "of", "that", "and",
            "user", "has", "have", "in", "on", "for", "about", "user's", "likes"}
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in stop}


class Mind:
    def __init__(self, memory, rng: random.Random | None = None) -> None:
        self.memory = memory
        rng = rng or random.Random()
        stored = memory.get("mind")
        stored = stored if isinstance(stored, dict) else {}
        persona = stored.get("persona")
        self.persona: str = persona if isinstance(persona, str) else ""
        facts = stored.get("facts")
        self.facts: list[str] = [f for f in facts if isinstance(f, str)][:MAX_FACTS] if isinstance(facts, list) else []
        traits = stored.get("traits")
        traits = traits if isinstance(traits, dict) else {}
        self.traits: dict[str, float] = {}
        for name in TRAITS:
            v: Any = traits.get(name)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                v = rng.uniform(.35, .75)                  # nobody's Bofrot starts the same
            self.traits[name] = min(1.0, max(0.0, float(v)))
        if not stored:
            self.save()

    def save(self) -> None:
        self.memory.set("mind", {"persona": self.persona, "facts": self.facts,
                                 "traits": {k: round(v, 4) for k, v in self.traits.items()}})

    def __getitem__(self, trait: str) -> float:
        return self.traits[trait]

    # ----- becoming himself ------------------------------------------------------------
    def event(self, kind: str) -> None:
        nudges = NUDGES.get(kind)
        if not nudges:
            return
        for name, d in nudges.items():
            v = self.traits[name]
            room = (1 - v) if d > 0 else v                # slower near the ends, so no dial pins
            self.traits[name] = min(.97, max(.03, v + 2 * d * room))
        self.save()

    def become(self, persona: str) -> str:
        self.persona = "" if _clean(persona, 40).lower() in ("yourself", "none", "default", "normal", "reset", "") \
            else _clean(persona, MAX_PERSONA_CHARS)
        self.save()
        return self.persona

    # ----- what he knows about you --------------------------------------------------------
    def learn(self, fact: str) -> bool:
        fact = _clean(fact, MAX_FACT_CHARS)
        new = _words(fact)
        if not new or _SECRET.search(fact):
            return False
        for i, old in enumerate(self.facts):
            have = _words(old)
            if new <= have:
                return False                               # knew that
            if have and have <= new:
                self.facts[i] = fact                       # the same thing, with more detail
                self.save()
                return True
        self.facts.append(fact)
        del self.facts[:-MAX_FACTS]
        self.save()
        return True

    def forget(self, about: str) -> int:
        """Drop the facts that mention all the important words of `about`."""
        want = _words(about)
        if not want:
            return 0
        keep = [f for f in self.facts if not want <= _words(f)]
        gone = len(self.facts) - len(keep)
        if gone:
            self.facts = keep
            self.save()
        return gone

    def forget_all(self) -> int:
        gone, self.facts = len(self.facts), []
        self.save()
        return gone

    # ----- for the AI ---------------------------------------------------------------------
    def traits_text(self) -> str:
        out = []
        for name in TRAITS:
            v, (low, high) = self.traits[name], WORDS[name]
            if v > .75:
                out.append(f"very much {high}")
            elif v > .55:
                out.append(f"somewhat {high}")
            elif v < .25:
                out.append(f"very much {low}")
            elif v < .45:
                out.append(f"somewhat {low}")
        return ", ".join(out) or "balanced and easy-going"

    def style(self) -> str:
        """Who he is, without anything about you (for writing his own lines)."""
        who = f"Your natural temperament: {self.traits_text()}."
        if self.persona:
            who += (f"\nThe user asked you to be like this, and it shapes everything you say (it matters more than "
                    f"the mode): {self.persona}.")
        return who

    def context(self) -> str:
        text = self.style()
        if self.facts:
            text += ("\nWhat you remember about the user (bring it up only when it fits, like a friend would):\n"
                     + "\n".join(f"- {f}" for f in self.facts))
        return text
