"""Bofrot's lines. Every key has a chill and a sass version.

Lines may use {name} (your name, or "chale"/"friend" when he doesn't know
it yet) and other fields the command passes in. Stage 5 grows this into the
full response library.
"""
from __future__ import annotations

import random

LINES: dict[str, dict[str, list[str]]] = {
    "greet": {
        "chill": ["Hey {name}! Good to see you.", "Hello {name}! How's your day going?",
                  "Ei, {name}! Welcome back.", "{greeting}, {name}! I'm right here if you need me."],
        "sass": ["Oh look, it's {name}. Finally.", "{greeting}, {name}. You took your time.",
                 "Herh, {name}! I was just about to start without you.",
                 "Hi {name}. Yes, I'm still adorable. You can say it."],
    },
    "name_set": {
        "chill": ["Nice to meet you, {name}! I'll remember that.", "{name}. Lovely name. Got it saved!"],
        "sass": ["{name}? Okay, okay, fancy. Saved.", "Fine, {name} it is. Don't make me regret it."],
    },
    "name_known": {
        "chill": ["You're {name}, of course! I never forget a friend.", "{name}! How could I forget?"],
        "sass": ["You're {name}. Did you forget your own name? Chale...",
                 "{name}. It's literally saved in my memory. And yours, hopefully."],
    },
    "name_unknown": {
        "chill": ["I don't know your name yet. Tell me: \"my name is ...\""],
        "sass": ["No idea. You never told me. Rude. Try \"my name is ...\""],
    },
    "time": {
        "chill": ["It's {time}.", "The time is {time}. You're doing great."],
        "sass": ["It's {time}. There's a clock on your taskbar, you know.", "{time}. You're welcome."],
    },
    "date": {
        "chill": ["Today is {date}."],
        "sass": ["It's {date}. Write it down this time."],
    },
    "day": {
        "chill": ["It's {day}! Make it a good one."],
        "sass": ["It's {day}. Every day is the same to a robot, but sure."],
    },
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
        "sass": ["{side}. Don't ask me to flip again.", "{side}. The coin has spoken, chale."],
    },
    "dice": {
        "chill": ["You rolled {roll}!", "*rattle rattle*... {roll}!"],
        "sass": ["{roll}. Could be worse. Could be better.", "{roll}. Don't blame me, blame the dice."],
    },
    "help": {
        "chill": ["Here's what I can do so far: greet you, remember your name (\"my name is ...\"), "
                  "tell the time, date or day, tell a joke or a fun fact, flip a coin, roll a dice "
                  "(try \"roll 2d20\"), switch to sass or chill mode, and say bye. More soon!"],
        "sass": ["Fine, here's my CV: greetings, remembering your name (\"my name is ...\"), "
                 "time, date, day, jokes, facts, coin flips, dice (\"roll 2d20\"), sass mode, "
                 "chill mode, and leaving (\"bye\"). Impressive, I know."],
    },
    "bye": {
        "chill": ["Bye bye {name}! See you soon.", "Take care, {name}! I'll be here."],
        "sass": ["Leaving already? Fine. Bye, {name}.", "Ei, you're going? Okay, bye-bye {name}."],
    },
    "thanks": {
        "chill": ["You're welcome, {name}!", "Anytime! That's what I'm here for."],
        "sass": ["I know, I'm amazing.", "Medaase is accepted. Tips also accepted."],
    },
    "how_are_you": {
        "chill": ["I'm doing great, thanks for asking! How about you?", "All good here, just vibing on your desktop."],
        "sass": ["I'm a robot living on your desktop. Living the dream, obviously.",
                 "Better now that you're here. Don't let it go to your head."],
    },
    "who_are_you": {
        "chill": ["I'm Bofrot! Your little desktop buddy. Named after the tastiest Ghanaian snack."],
        "sass": ["I'm Bofrot. Sweet, round, and better than every other desktop app you have."],
    },
    "mode_chill": {
        "chill": ["Already chilling. Deep breaths, {name}."],
        "sass": ["Okay, okay. Chill mode on. I'll be nice."],
    },
    "mode_sass": {
        "chill": ["Ohhh, you want sass? Alright, chale. Sass mode on!"],
        "sass": ["I'm already in sass mode. Keep up."],
    },
    "unknown": {
        "chill": ["Hmm, I don't know that one yet. Type \"help\" to see what I can do.",
                  "Sorry {name}, I didn't get that. Try \"help\"."],
        "sass": ["Chale, I have no idea what that means. Try \"help\".",
                 "That's not a command, that's a mystery. \"help\" exists, you know."],
    },
    "click": {
        "chill": ["Hey! That tickles.", "Hehe, hi!", "Boop!", "Ei! You scared me small.", "Yes? I'm here!"],
        "sass": ["Hey! Hands off the merchandise.", "Do I look like a button to you?", "Herh! Personal space!",
                 "Poke me again and see.", "Yes, yes, I'm real. Stop checking."],
    },
}

JOKES = [
    "Why did the robot go on holiday? It needed to recharge its batteries.",
    "Why was the computer cold? It left its Windows open.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "What's a robot's favourite snack? Computer chips. Well, second favourite. First is bofrot.",
    "How does a computer get drunk? It takes screenshots.",
    "Why don't robots ever panic? Nerves of steel.",
    "Why did the PowerPoint cross the road? To get to the other slide.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "Why was the maths book sad? It had too many problems.",
    "What do you call a fake noodle? An impasta.",
    "Why did the jollof rice go to therapy? Too many people arguing about where it's from.",
    "I told my laptop I needed a break. Now it keeps going to sleep on me.",
    "Why did the scarecrow get an award? He was outstanding in his field.",
    "What do you call a robot that always takes the long way round? R2-Detour.",
]

FACTS = [
    "Octopuses have three hearts.",
    "Botanically, bananas are berries but strawberries aren't.",
    "Lake Volta in Ghana is the largest artificial lake in the world by surface area.",
    "A day on Venus is longer than its whole year.",
    "Kente cloth comes from Ghana, woven by Asante and Ewe weavers.",
    "Ghana became independent on 6 March 1957, one of the first African countries to do so.",
    "Ghana is one of the world's biggest cocoa producers.",
    "Sharks have been around longer than trees.",
    "Wombat poop is cube-shaped.",
    "In 1947 engineers found a real moth stuck in the Harvard Mark II computer: a literal bug.",
    "A group of flamingos is called a flamboyance.",
    "Your brain uses about 20% of your body's energy.",
    "There are more possible games of chess than atoms in the observable universe.",
    "Honey that's sealed and stored well can last for thousands of years.",
]


def pick(key: str, mode: str, rng: random.Random | None = None, **fields: str) -> str:
    """A random line for `key` in `mode`, with {fields} filled in."""
    rng = rng or random
    variants = LINES[key].get(mode) or LINES[key]["chill"]
    return rng.choice(variants).format(**fields)
