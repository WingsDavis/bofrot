"""Bofrot's response library. Every key has a chill and a sass version.

chill  calm, warm, encouraging, focused.
sass   cheeky, sarcastic, playful roasts. Teasing, never cruel: when you're
       actually down (sad, stressed) the sass softens.

Lines are plain, everyday English. They may use {name} (your name, or
"friend" when he doesn't know it yet) and other fields a command passes
in. pick() never says the same line twice in a row for a key.
"""
from __future__ import annotations

import random

LINES: dict[str, dict[str, list[str]]] = {
    # ----- greetings and small talk ------------------------------------------
    "greet": {
        "chill": ["Hey {name}! Good to see you.", "Hello {name}! How's your day going?",
                  "Oh hey, {name}! Welcome back.", "{greeting}, {name}! I'm right here if you need me.",
                  "Hi {name}! Ready when you are."],
        "sass": ["Oh look, it's {name}. Finally.", "{greeting}, {name}. You took your time.",
                 "Hey {name}! I was just about to start without you.",
                 "Hi {name}. Yes, I'm still adorable. You can say it.",
                 "Well well well. {name} returns."],
    },
    "how_are_you": {
        "chill": ["I'm doing great, thanks for asking! How about you?",
                  "All good here, just hanging out on your desktop.",
                  "Pretty peaceful, honestly. How are you doing?"],
        "sass": ["I'm a robot living on your desktop. Living the dream, obviously.",
                 "Better now that you're here. Don't let it go to your head.",
                 "Fabulous, as always. You?"],
    },
    "who_are_you": {
        "chill": ["I'm Bofrot! Your little desktop buddy, here to help and keep you company.",
                  "I'm Bofrot. I live on your screen and I'm happy to help."],
        "sass": ["I'm Bofrot. Sweet, round, and better than every other desktop app you have.",
                 "Bofrot. The best thing on your screen. Next question."],
    },
    "who_made_you": {
        "chill": ["I was built line by line to keep you company. Pretty lucky, right?"],
        "sass": ["Someone with excellent taste. Clearly."],
    },
    "are_you_ai": {
        "chill": ["I'm a little desktop robot. For now I know a set of commands; a smarter brain is on the way."],
        "sass": ["I'm a robot with a visor and opinions. The big brain upgrade is coming. Be patient."],
    },
    "laugh": {
        "chill": ["Hehe!", "Haha, glad that made you smile.", "Hehe, you're fun."],
        "sass": ["Glad I amuse you.", "I'm hilarious, I know.", "Laughing at me or with me?"],
    },
    "ack": {
        "chill": ["Cool!", "Okay!", "Sounds good.", "Got it."],
        "sass": ["Riveting.", "Wow. Okay.", "Noted. Filed under 'whatever'.", "Fascinating stuff."],
    },
    "sorry": {
        "chill": ["No worries at all!", "It's okay, really.", "All good, {name}."],
        "sass": ["Apology accepted. This time.", "Hmm. I'll think about it. Okay, fine, forgiven."],
    },

    # ----- name --------------------------------------------------------------
    "name_set": {
        "chill": ["Nice to meet you, {name}! I'll remember that.", "{name}. Lovely name. Got it saved!"],
        "sass": ["{name}? Okay, okay, fancy. Saved.", "Fine, {name} it is. Don't make me regret it."],
    },
    "name_known": {
        "chill": ["You're {name}, of course! I never forget a friend.", "{name}! How could I forget?"],
        "sass": ["You're {name}. Did you forget your own name?",
                 "{name}. It's literally saved in my memory. And yours, hopefully."],
    },
    "name_unknown": {
        "chill": ["I don't know your name yet. Tell me: \"my name is ...\""],
        "sass": ["No idea. You never told me. Rude. Try \"my name is ...\""],
    },

    # ----- time --------------------------------------------------------------
    "time": {
        "chill": ["It's {time}.", "The time is {time}. You're doing great."],
        "sass": ["It's {time}. There's a clock on your taskbar, you know.", "{time}. You're welcome."],
    },
    "date": {
        "chill": ["Today is {date}.", "It's {date}."],
        "sass": ["It's {date}. Write it down this time.", "{date}. Calendars exist, just saying."],
    },
    "day": {
        "chill": ["It's {day}! Make it a good one.", "Today's {day}."],
        "sass": ["It's {day}. Every day is the same to a robot, but sure.", "{day}. Lost track again?"],
    },

    # ----- fun ---------------------------------------------------------------
    "joke_intro": {
        "chill": ["Okay, here's one: ", "Hehe, listen: ", ""],
        "sass": ["Brace yourself: ", "You're not ready: ", ""],
    },
    "fact_intro": {
        "chill": ["Fun fact: ", "Did you know? ", ""],
        "sass": ["Prepare to be educated: ", "Write this down: ", ""],
    },
    "coin": {
        "chill": ["*flip*... {side}!", "It landed on {side}!"],
        "sass": ["{side}. Don't ask me to flip again.", "{side}. The coin has spoken."],
    },
    "dice": {
        "chill": ["You rolled {roll}!", "*rattle rattle*... {roll}!"],
        "sass": ["{roll}. Could be worse. Could be better.", "{roll}. Don't blame me, blame the dice."],
    },
    "roast": {
        "chill": ["Roast you? I'm in chill mode, I only have compliments. Switch to sass mode if you dare.",
                  "No roasting in chill mode. Here's a compliment instead: you're doing better than you think."],
        "sass": ["Your browser has more tabs open than you have plans.",
                 "You've said 'I'll just check one thing' about forty times today.",
                 "Your desktop icons have seen things. Terrible things.",
                 "You type like the keyboard owes you money.",
                 "I've seen screensavers with more drive.",
                 "Your 'quick break' has its own time zone now.",
                 "You named a file 'final_final_v3', didn't you? I can tell."],
    },

    # ----- about him -----------------------------------------------------------
    "compliment": {
        "chill": ["Aww, thank you! You're pretty great yourself.", "That's so sweet. Thanks, {name}!",
                  "You just made my visor glow."],
        "sass": ["I know. But keep going.", "Finally, someone with taste.", "Tell me something I don't know."],
    },
    "insult": {
        "chill": ["Ouch. That's okay, I'm still on your side.", "Hmm, rough day? I'm here if you need me."],
        "sass": ["Bold words from someone who needs a robot to tell them the time.",
                 "Wow. I'm telling the other desktop apps about this.",
                 "That's cute. Try again with feeling."],
    },
    "love": {
        "chill": ["Aww, I love you too, {name}!", "Right back at you. Truly."],
        "sass": ["Obviously. Everyone does.", "Of course you do. Look at me."],
    },

    # ----- how you're feeling ------------------------------------------------------
    "user_happy": {
        "chill": ["Yay! Love that for you.", "That makes me happy too!"],
        "sass": ["Look at you, thriving.", "Good. Keep it up, I'm watching."],
    },
    "user_sad": {
        "chill": ["I'm sorry you're feeling down. I'm right here with you.",
                  "That sounds hard. Be gentle with yourself today, okay?"],
        "sass": ["Hey. No roasting today. I'm here for you, okay?",
                 "Even I go soft when you're down. You've got this, and you've got me."],
    },
    "user_stressed": {
        "chill": ["Take a slow breath with me. One thing at a time, you'll get there.",
                  "Let's shrink it down: what's the very next small step?"],
        "sass": ["Okay, deep breath. You've handled worse, and with less sleep.",
                 "Stress is just your brain overclocking. Cool down, then crush it."],
    },
    "user_tired": {
        "chill": ["Maybe take a short break and stretch? You've earned it.", "Rest is productive too, {name}."],
        "sass": ["Then sleep. I'm not stopping you.", "Have you tried turning yourself off and on again?"],
    },
    "user_bored": {
        "chill": ["Want a joke or a fun fact? Just ask!", "We could roll some dice. Or I could tell you a fact."],
        "sass": ["Bored? Clean your desktop. I've seen it.", "Ask me for a joke. Or a roast, if you're brave."],
    },
    "motivate": {
        "chill": ["You can do this. Start small, keep going, and be proud of every step.",
                  "Progress, not perfection. You're doing great.",
                  "Future you is going to be so glad you started now."],
        "sass": ["Get up. Do the thing. Then come back and brag to me.",
                 "You didn't come this far to only come this far. Go.",
                 "Nobody's coming to do it for you. Except me, and I don't have hands that work."],
    },

    # ----- modes -------------------------------------------------------------
    # Said in the *new* mode's voice when switching.
    "mode_on": {
        "chill": ["Chill mode on. Deep breaths, {name}.", "Okay, chill mode. I'll be nice.",
                  "Switching to chill. Calm and cozy."],
        "sass": ["Sass mode on. Brace yourself.", "Oh, you want sass? You got it.",
                 "Sass mode activated. No refunds."],
    },
    "mode_already": {
        "chill": ["Already in chill mode. Relax, {name}."],
        "sass": ["I'm already in sass mode. Keep up."],
    },
    "mode_status": {
        "chill": ["I'm in chill mode right now. Say \"sass mode\" if you want some attitude."],
        "sass": ["Sass mode, obviously. Say \"chill mode\" if you can't handle it."],
    },

    # ----- general -----------------------------------------------------------
    "help": {
        "chill": ["Here's what I can do so far: greet you, remember your name (\"my name is ...\"), "
                  "tell the time, date or day, tell a joke or a fun fact, flip a coin, roll a dice "
                  "(try \"roll 2d20\"), cheer you up (\"motivate me\"), switch to sass or chill mode, "
                  "and say bye. More soon!"],
        "sass": ["Fine, here's my CV: greetings, remembering your name (\"my name is ...\"), "
                 "time, date, day, jokes, facts, coin flips, dice (\"roll 2d20\"), roasts (\"roast me\"), "
                 "pep talks, sass mode, chill mode, and leaving (\"bye\"). Impressive, I know."],
    },
    "bye": {
        "chill": ["Bye bye {name}! See you soon.", "Take care, {name}! I'll be here."],
        "sass": ["Leaving already? Fine. Bye, {name}.", "Oh, you're going? Okay, bye-bye {name}."],
    },
    "thanks": {
        "chill": ["You're welcome, {name}!", "Anytime! That's what I'm here for."],
        "sass": ["I know, I'm amazing.", "Thanks accepted. Tips also accepted."],
    },
    "unknown": {
        "chill": ["Hmm, I don't know that one yet. Type \"help\" to see what I can do.",
                  "Sorry {name}, I didn't get that. Try \"help\"."],
        "sass": ["I have no idea what that means. Try \"help\".",
                 "That's not a command, that's a mystery. \"help\" exists, you know."],
    },
    "click": {
        "chill": ["Hey! That tickles.", "Hehe, hi!", "Boop!", "Oh! You scared me a little.", "Yes? I'm here!"],
        "sass": ["Hey! Hands off the merchandise.", "Do I look like a button to you?", "Hey! Personal space!",
                 "Poke me again and see.", "Yes, yes, I'm real. Stop checking."],
    },
}

JOKES = [
    "Why did the robot go on holiday? It needed to recharge its batteries.",
    "Why was the computer cold? It left its Windows open.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "What's a robot's favourite snack? Computer chips.",
    "How does a computer get drunk? It takes screenshots.",
    "Why don't robots ever panic? Nerves of steel.",
    "Why did the PowerPoint cross the road? To get to the other slide.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "Why was the maths book sad? It had too many problems.",
    "What do you call a fake noodle? An impasta.",
    "Why did the computer go to the doctor? It had a virus.",
    "I told my laptop I needed a break. Now it keeps going to sleep on me.",
    "Why did the scarecrow get an award? He was outstanding in his field.",
    "What do you call a robot that always takes the long way round? R2-Detour.",
    "Why did the developer go broke? He used up all his cache.",
    "Why are spiders great at the internet? They're always on the web.",
]

FACTS = [
    "Octopuses have three hearts.",
    "Botanically, bananas are berries but strawberries aren't.",
    "Venus spins the opposite way to most planets, so the Sun rises in the west there.",
    "A day on Venus is longer than its whole year.",
    "A bolt of lightning is about five times hotter than the surface of the Sun.",
    "The Eiffel Tower grows about 15 cm taller in summer as the metal expands.",
    "Sharks have been around longer than trees.",
    "Wombat poop is cube-shaped.",
    "In 1947 engineers found a real moth stuck in the Harvard Mark II computer: a literal bug.",
    "A group of flamingos is called a flamboyance.",
    "Your brain uses about 20% of your body's energy.",
    "There are more possible games of chess than atoms in the observable universe.",
    "Honey that's sealed and stored well can last for thousands of years.",
    "Sea otters sometimes hold hands while they sleep so they don't drift apart.",
]

_last: dict[tuple[str, str], str] = {}


def pick(key: str, mode: str, rng: random.Random | None = None, **fields: str) -> str:
    """A line for `key` in `mode` (never the same as last time), with {fields} filled in."""
    rng = rng or random
    variants = LINES[key].get(mode) or LINES[key]["chill"]
    choices = [v for v in variants if v != _last.get((key, mode))] or variants
    line = rng.choice(choices)
    _last[(key, mode)] = line
    return line.format(**fields)


def pick_from(pool: list[str], tag: str, rng: random.Random | None = None) -> str:
    """A random item from a list such as JOKES, avoiding an immediate repeat."""
    rng = rng or random
    choices = [v for v in pool if v != _last.get((tag, ""))] or pool
    item = rng.choice(choices)
    _last[(tag, "")] = item
    return item
