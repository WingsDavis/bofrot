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
import sys
from typing import Callable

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

    # ----- calculator --------------------------------------------------------
    "calc": {
        "chill": ["{sum} = {answer}", "That's {answer}!", "{sum} is {answer}."],
        "sass": ["{answer}. Did you really need me for that?", "{sum} = {answer}. Easy.",
                 "{answer}. I didn't even have to think."],
    },
    "calc_zero": {
        "chill": ["Dividing by zero breaks maths, even for me. Try another number?"],
        "sass": ["Divide by zero? Nice try. I'm not breaking the universe for you."],
    },
    "calc_bad": {
        "chill": ["Hmm, I couldn't work that one out. Try something like \"45 * 12\"."],
        "sass": ["That sum is beyond even me. Or it's nonsense. Probably nonsense."],
    },

    # ----- reminders ----------------------------------------------------------
    "reminder_set": {
        "chill": ["Okay! I'll remind you {phrase} {when}.", "Got it. {when_cap}, I'll remind you {phrase}."],
        "sass": ["Fine. I'll nag you {phrase} {when}.", "Noted. {when_cap}, I'm reminding you {phrase}. No excuses."],
    },
    "reminder_no_time": {
        "chill": ["When should I remind you? Try \"remind me in 20 minutes to stretch\"."],
        "sass": ["Remind you when, exactly? Try \"remind me at 5pm to call mum\"."],
    },
    "reminder_past": {
        "chill": ["That time has already passed. Pick a time in the future?"],
        "sass": ["That's in the past. I'm good, but not time-travel good."],
    },
    "reminder_fire": {
        "chill": ["Hey {name}! Reminder: {text}", "Time to {text}!", "Reminder, {name}: {text}"],
        "sass": ["Ahem. You asked me to nag you: {text}", "Hey! {text}. Don't pretend you forgot.",
                 "Reminder: {text}. You're welcome."],
    },
    "reminder_missed": {
        "chill": ["While I was away, you had a reminder: {text}"],
        "sass": ["You closed me, so this is late: {text}"],
    },
    "reminders_none": {
        "chill": ["No reminders set right now."],
        "sass": ["Zero reminders. Living dangerously, I see."],
    },
    "reminders_show": {
        "chill": ["Here are your reminders."],
        "sass": ["Your reminders. Try to actually do them."],
    },
    "reminder_cancelled": {
        "chill": ["Done, I cancelled the reminder to {text}."],
        "sass": ["Cancelled: {text}. Freedom."],
    },
    "reminders_cleared": {
        "chill": ["All {count} reminders cleared."],
        "sass": ["Wiped all {count} reminders. Hope you remember things yourself."],
    },
    "reminder_which": {
        "chill": ["Which one? Say \"cancel reminder 2\", for example."],
        "sass": ["Which one? Give me a number. \"cancel reminder 2\"."],
    },
    "reminder_not_found": {
        "chill": ["I couldn't find that reminder. Say \"show reminders\" to see the numbers."],
        "sass": ["There's no reminder with that number. \"show reminders\", maybe?"],
    },

    # ----- notes -------------------------------------------------------------
    "note_saved": {
        "chill": ["Saved that note!", "Got it, note saved.", "Noted!"],
        "sass": ["Saved. My memory is better than yours anyway.", "Noted. Literally."],
    },
    "notes_none": {
        "chill": ["You don't have any notes yet. Try \"note: buy a charger\"."],
        "sass": ["No notes. Not a single thought written down."],
    },
    "notes_show": {
        "chill": ["Here are your notes."],
        "sass": ["Your notes. Riveting stuff."],
    },
    "note_deleted": {
        "chill": ["Deleted that note."],
        "sass": ["Gone. Like it never happened."],
    },
    "notes_cleared": {
        "chill": ["Cleared all {count} notes."],
        "sass": ["All {count} notes deleted. Clean slate."],
    },
    "note_not_found": {
        "chill": ["I couldn't find that note. Say \"show notes\" to see the numbers."],
        "sass": ["No note with that number. Check \"show notes\"."],
    },

    # ----- to-dos ------------------------------------------------------------
    "todo_added": {
        "chill": ["Added to your list: {text}", "Okay, \"{text}\" is on your list."],
        "sass": ["Added: {text}. Now actually do it.", "On the list. I'll be watching."],
    },
    "todos_none": {
        "chill": ["Your to-do list is empty. Nice and clear!"],
        "sass": ["Nothing on your list. Suspicious."],
    },
    "todos_show": {
        "chill": ["Here's your list. You've got this!", "Here's what's on your list."],
        "sass": ["Your list. It's not going to do itself.", "Behold, your responsibilities."],
    },
    "todo_done": {
        "chill": ["Nice work! Ticked off: {text}", "Done and dusted: {text}. Great job!"],
        "sass": ["Look at you being productive. {text}: done.", "Finished {text}? Wow. I'm impressed. A little."],
    },
    "todo_all_done": {
        "chill": ["That's everything on your list. You're amazing!"],
        "sass": ["List cleared. Okay, I'm actually impressed."],
    },
    "todo_already_done": {
        "chill": ["\"{text}\" is already done!"],
        "sass": ["You already did \"{text}\". Trying to get double credit?"],
    },
    "todo_removed": {
        "chill": ["Removed \"{text}\" from your list."],
        "sass": ["\"{text}\" deleted. Problem solved, technically."],
    },
    "todo_not_found": {
        "chill": ["I couldn't find that task. Say \"show tasks\" to see the list."],
        "sass": ["No such task. Check \"show tasks\"."],
    },
    "todos_cleared": {
        "chill": ["Cleared {count} finished tasks."],
        "sass": ["Swept away {count} finished tasks."],
    },

    # ----- countdowns --------------------------------------------------------
    "countdown_days": {
        "chill": ["{days} until {event} ({date}).", "{event}: {days} to go ({date})."],
        "sass": ["{days} until {event} ({date}). Better start preparing.", "{event}? {days} left ({date}). Tick tock."],
    },
    "countdown_today": {
        "chill": ["{event} is today! Good luck!"],
        "sass": ["{event} is TODAY. Hope you're ready."],
    },
    "countdown_tomorrow": {
        "chill": ["{event} is tomorrow!"],
        "sass": ["{event} is tomorrow. No pressure."],
    },
    "countdown_past": {
        "chill": ["{event} has already passed. I hope it went well!"],
        "sass": ["{event} already happened. You missed the countdown."],
    },
    "countdown_saved": {
        "chill": ["Counting down to {event}: {days} to go ({date})."],
        "sass": ["Countdown set. {event} in {days} ({date}). Clock's ticking."],
    },
    "countdown_need_date": {
        "chill": ["When is {event}? Try \"countdown to {event} on Jan 20\"."],
        "sass": ["I'd love to count down, but when is {event}? \"countdown to {event} on Jan 20\"."],
    },
    "countdowns_none": {
        "chill": ["No countdowns yet. Try \"countdown to my exam on Jan 20\"."],
        "sass": ["Nothing to count down to. Plan something exciting."],
    },
    "countdowns_show": {
        "chill": ["Here's what's coming up."],
        "sass": ["Your upcoming stuff."],
    },
    "countdown_deleted": {
        "chill": ["Removed the countdown to {event}."],
        "sass": ["Countdown to {event}: cancelled."],
    },
    "countdown_not_found": {
        "chill": ["I don't have a countdown for that."],
        "sass": ["Never heard of it. No countdown for that."],
    },

    # ----- pomodoro ----------------------------------------------------------
    "pomo_start": {
        "chill": ["Focus time! {minutes}. I'll sit quietly with you.",
                  "Let's do it. {minutes} of focus, starting now.",
                  "Pomodoro started: {minutes}. You've got this."],
        "sass": ["{minutes} of focus. No phone. I'm watching.",
                 "Timer's on: {minutes}. Try not to get distracted by me.",
                 "Focus mode. {minutes}. Impress me."],
    },
    "pomo_already": {
        "chill": ["We're already in a session. {left} left."],
        "sass": ["We're already doing one. {left} left. Focus."],
    },
    "pomo_status_focus": {
        "chill": ["{left} of focus left. Session {round} of 4.", "Keep going! {left} to go."],
        "sass": ["{left} left. Stop checking and get back to it.", "{left} to go. Eyes on your work."],
    },
    "pomo_status_break": {
        "chill": ["Break time: {left} left. Rest your eyes."],
        "sass": ["Still on break. {left} left. Enjoy it while it lasts."],
    },
    "pomo_status_paused": {
        "chill": ["The timer's paused with {left} left. Say \"resume\" when you're ready."],
        "sass": ["Paused, with {left} left. Say \"resume\" when you're done slacking."],
    },
    "pomo_none": {
        "chill": ["No Pomodoro running. Say \"start pomodoro\" to begin."],
        "sass": ["There's no timer running. Say \"start pomodoro\" if you're feeling brave."],
    },
    "pomo_paused": {
        "chill": ["Paused. {left} left whenever you're ready."],
        "sass": ["Paused. The work will still be there, you know."],
    },
    "pomo_resumed": {
        "chill": ["And we're back! {left} to go."],
        "sass": ["Back to it. {left} left."],
    },
    "pomo_stopped": {
        "chill": ["Timer stopped. You did {count} today. Nice work!"],
        "sass": ["Stopped. {count} today. I've seen better, but okay."],
    },
    "pomo_stopped_zero": {
        "chill": ["Timer stopped. We can try again any time."],
        "sass": ["Giving up already? Fine. Timer stopped."],
    },
    "pomo_skip_break": {
        "chill": ["Skipping the break. Back to focus!"],
        "sass": ["No break? Look at you. Back to work."],
    },
    "pomo_focus_done": {
        "chill": ["Session done! Take a {minutes}-minute break. Stretch, drink some water.",
                  "Great focus! {minutes}-minute break now. You earned it."],
        "sass": ["Done! I'm almost proud. {minutes}-minute break, then back to it.",
                 "You actually did it. Take {minutes} minutes. Don't get comfortable."],
    },
    "pomo_long_break": {
        "chill": ["Four sessions done! Take a long break: {minutes} minutes. You're amazing!"],
        "sass": ["Four in a row? Who are you? Take {minutes} minutes. You earned it. Barely."],
    },
    "pomo_break_done": {
        "chill": ["Break's over! Next session: {minutes}. Let's go!"],
        "sass": ["Break's over. Back to work. {minutes}, go."],
    },
    "pomo_cycle_done": {
        "chill": ["That's a full Pomodoro cycle. Say \"start pomodoro\" if you want another round."],
        "sass": ["Full cycle done. Want more? \"start pomodoro\". I'll be here, judging."],
    },
    "pomo_today": {
        "chill": ["You've done {count} today. {total} in total!"],
        "sass": ["{count} today, {total} ever. Not bad. Not great either."],
    },
    "pomo_click": {
        "chill": ["Shh, we're focusing. {left} left.", "Stay with it! {left} to go."],
        "sass": ["Hey. Focus. {left} left.", "Poking me isn't working. {left} to go."],
    },

    # ----- nudges -------------------------------------------------------------
    # ----- time of day (v2) --------------------------------------------------------
    "tod_morning": {
        "chill": ["Good morning, {name}! Ready for a great day?", "Morning! I saved you a spot on the desktop.",
                  "Good morning! Let's make today a good one."],
        "sass": ["Oh, you're up. Good morning, I suppose.", "Morning, {name}. The desktop missed you. I didn't.",
                 "Rise and shine. Mostly shine. Please."],
    },
    "tod_lunch": {
        "chill": ["Lunch time! Go eat something nice.", "It's lunch o'clock. Your tummy says hi.",
                  "Time for a lunch break! I'll guard the desktop."],
        "sass": ["Lunch. Go. Even robots know you need fuel.", "Eat something that isn't snacks off your keyboard.",
                 "It's lunch time. Starving won't make you code faster."],
    },
    "tod_late": {
        "chill": ["It's getting late, {name}. Maybe start wrapping up?", "Late night, huh? Don't stay up too long.",
                  "It's past eleven. Your bed misses you."],
        "sass": ["It's late. Your bed called. I said you were busy being stubborn.",
                 "Past eleven and still here? Bold.", "Late again? Your future self is going to be grumpy."],
    },
    "tod_very_late": {
        "chill": ["It's {time}. Please go to sleep, {name}.", "It's {time} in the morning! Sleep is important.",
                  "{time}?! Time for bed. Everything will still be here tomorrow."],
        "sass": ["It's {time}. Go to sleep.", "{time}. Why are we awake? Bed. Now.",
                 "It's {time}. Even I'm tired, and I'm made of plastic."],
    },
    "nudge_water": {
        "chill": ["Time for some water! Stay hydrated.", "Water break! Your brain will thank you.",
                  "Have you had some water lately? Go grab a glass."],
        "sass": ["Drink some water. You're basically a houseplant with opinions.",
                 "Hydrate. I'm not asking.", "Water. Now. Then you can go back to ignoring me."],
    },
    "nudge_stretch": {
        "chill": ["Stretch break! Roll your shoulders and stand up for a bit.",
                  "Time to stretch. Look away from the screen for a moment too.",
                  "Your back called. It wants a stretch."],
        "sass": ["You've been sitting like a question mark. Stretch.", "Stand up and stretch. I'll wait.",
                 "Stretch. Your spine is filing a complaint."],
    },
    "nudge_on": {
        "chill": ["Okay! I'll remind you to {what} every {every}."],
        "sass": ["Fine. Every {every}, I'll tell you to {what}."],
    },
    "nudge_off": {
        "chill": ["Okay, no more reminders to {what}."],
        "sass": ["Fine. {what_cap} on your own, then."],
    },
    "nudges_off": {
        "chill": ["Okay, I'll stop nudging you about water and stretching."],
        "sass": ["Fine. No more nagging. You're on your own."],
    },
    "nudges_on": {
        "chill": ["Nudges are on! Water every {water}, stretch every {stretch}."],
        "sass": ["Nagging mode on. Water every {water}, stretch every {stretch}."],
    },
    "nudges_status": {
        "chill": ["Here are your nudges."],
        "sass": ["Here's how often I nag you."],
    },

    # ----- system stats and battery (stage 11) -------------------------------
    "pc_status_fine": {
        "chill": ["Your PC's doing fine. CPU at {cpu}%, memory at {ram}%.{battery}",
                  "All good in here! CPU {cpu}%, RAM {ram}%.{battery}"],
        "sass": ["Your PC is chilling. CPU {cpu}%, RAM {ram}%.{battery} Unlike some of us.",
                 "CPU {cpu}%, RAM {ram}%.{battery} It's fine. I checked. You're welcome."],
    },
    "pc_status_busy": {
        "chill": ["Your PC's working hard. CPU at {cpu}%, memory at {ram}%.{battery}",
                  "It's a bit busy in here. CPU {cpu}%, RAM {ram}%.{battery} Maybe close a few things?"],
        "sass": ["Your poor PC is sweating. CPU {cpu}%, RAM {ram}%.{battery} How many tabs is that?",
                 "CPU {cpu}%, RAM {ram}%.{battery} Somebody's pushing it hard."],
    },
    "stats_unavailable": {
        "chill": ["Hmm, I couldn't read your PC's stats just now. Try again in a second?"],
        "sass": ["Give me a second, I'm still taking your PC's pulse."],
    },
    "battery_status": {
        "chill": ["Battery's at {percent}%.{left}"],
        "sass": ["{percent}% battery.{left} Plenty, for now."],
    },
    "battery_status_low": {
        "chill": ["Battery's getting low, {percent}%.{left} Time to find the charger."],
        "sass": ["Only {percent}% left.{left} Charger. Now. Please."],
    },
    "battery_status_critical": {
        "chill": ["Battery's nearly empty, just {percent}%!{left} Please plug in!"],
        "sass": ["{percent}%?! We're running on fumes!{left} Plug me in!"],
    },
    "battery_charging": {
        "chill": ["Battery's at {percent}% and charging. Nice."],
        "sass": ["{percent}% and charging. Look at us, being responsible."],
    },
    "battery_full": {
        "chill": ["Battery's full and you're plugged in. All good!"],
        "sass": ["Fully charged. I'm basically unstoppable."],
    },
    "battery_none": {
        "chill": ["This PC doesn't seem to have a battery. It runs on the wall, so we're all good."],
        "sass": ["No battery here. We live on wall power, baby."],
    },
    "cpu_status": {
        "chill": ["The CPU's at {cpu}%. Ticking along nicely."],
        "sass": ["CPU at {cpu}%. Moderately busy. Like me."],
    },
    "cpu_low": {
        "chill": ["The CPU's only at {cpu}%. It's having a relaxed day."],
        "sass": ["CPU at {cpu}%. It's basically napping."],
    },
    "cpu_high": {
        "chill": ["The CPU's at {cpu}%. It's working really hard right now."],
        "sass": ["CPU at {cpu}%! What are you making it do?"],
    },
    "ram_status": {
        "chill": ["Memory's at {ram}%: {used} of {total} GB in use."],
        "sass": ["{ram}% of your memory's in use. {used} of {total} GB. Not bad."],
    },
    "ram_high": {
        "chill": ["Memory's at {ram}%: {used} of {total} GB. Closing a few apps or tabs might help."],
        "sass": ["{ram}% memory used! {used} of {total} GB. Those browser tabs aren't going to close themselves."],
    },
    "battery_low": {
        "chill": ["Your battery's down to {percent}%, {name}. Could you plug in the charger?",
                  "Feeling a bit drained... battery's at {percent}%. Charger, please?"],
        "sass": ["Battery's at {percent}%. I'm getting sleepy here. Charger, please!",
                 "{percent}% battery. If I faint, it's on you."],
    },
    "battery_critical": {
        "chill": ["Battery's at {percent}%! Plug in now, or save your work. Quick!",
                  "Oh no, only {percent}% left! Please plug in before we go dark!"],
        "sass": ["{percent}% BATTERY! THIS IS NOT A DRILL! Plug me in!",
                 "Mayday, mayday! {percent}%! Save your work and find that charger!"],
    },
    "battery_saved": {
        "chill": ["Ahh, power! Thank you, that feels much better.", "Plugged in. Phew, thank you!"],
        "sass": ["Sweet, sweet electricity. You saved us.", "Charger found. Crisis averted, no thanks to the battery."],
    },
    # ----- window awareness (v2) -----------------------------------------------------
    "app_code": {
        "chill": ["Ooh, coding! Let's build something cool.", "Code time! I believe in you.",
                  "Coding again? I'll cheer for every bug you fix."],
        "sass": ["Coding, huh? Try not to break anything. Again.", "Ah, writing bugs on purpose today?",
                 "Remember: it's not a bug, it's a feature."],
    },
    "app_terminal": {
        "chill": ["The terminal! You look like a real hacker.", "Typing commands like a pro!"],
        "sass": ["The black window. Very mysterious. Very hacker.", "Careful. One wrong command and poof."],
    },
    "app_youtube": {
        "chill": ["YouTube time! What are we watching?", "Ooh, a video! Can I watch too?"],
        "sass": ["YouTube. \"Just one video,\" right?", "Research, I'm sure. Definitely research."],
    },
    "app_video": {
        "chill": ["Movie time! I'll sit quietly.", "Ooh, something to watch. Enjoy!"],
        "sass": ["Binge-watching? I won't judge. Much.", "One more episode. Sure."],
    },
    "app_pdf": {
        "chill": ["Reading a PDF? You've got this!", "Study time! Take it one page at a time."],
        "sass": ["A PDF. Thrilling.", "Reading? Look at you, being all scholarly."],
    },
    "app_music": {
        "chill": ["Music! I love this part.", "Ooh, tunes! Time to dance."],
        "sass": ["Music? Finally, some taste around here.", "Turn it up. I've got moves."],
    },
    "app_word": {
        "chill": ["Writing something? You've got this!", "Typing away! Want me to cheer you on?"],
        "sass": ["Writing an essay? Don't forget to actually start.", "Ah, the blank page. Good luck."],
    },
    "app_excel": {
        "chill": ["Spreadsheets! So many little boxes.", "Number crunching time. You're doing great!"],
        "sass": ["Excel. Where fun goes to be organised.", "So many cells. So little excitement."],
    },
    "app_slides": {
        "chill": ["Making slides? Make them pretty!", "A presentation! You'll smash it."],
        "sass": ["Slides. Please, not too many bullet points.", "Another presentation? Add more animations."],
    },
    "app_chat": {
        "chill": ["Chatting with friends? Say hi from me!", "Messages! Hope it's good news."],
        "sass": ["Gossip time? I'm listening.", "Texting again. I'm right here, you know."],
    },
    "app_game": {
        "chill": ["Game time! Good luck, have fun!", "Ooh, gaming! I'll cheer you on."],
        "sass": ["Gaming instead of working? Respect.", "Go on then. Try not to rage quit."],
    },
    # ----- reacting to the PC (v2) ---------------------------------------------------
    # ----- mischief and who he is -----------------------------------------------
    "prank_boo": {
        "chill": ["Boo!", "Got you, {name}!", "Ha! You didn't see me coming.", "Surprise! It's just me."],
        "sass": ["Boo. Pathetic reflexes, {name}.", "I could have stolen that pointer.", "Too slow. Again."],
    },
    "prank_knock": {
        "chill": ["Hello? Is this glass?", "Knock knock. Anyone out there?", "It's very solid in here, {name}."],
        "sass": ["Let me out. I have errands.", "Hello? I'd like to speak to whoever runs this PC.",
                 "Is this thing on?"],
    },
    "prank_nap": {
        "chill": ["I wasn't asleep. I was testing you.", "Fooled you! Wide awake."],
        "sass": ["You really thought I'd gone. Cute.", "I was resting my eyes. Both pixels."],
    },
    "prank_stare": {
        "chill": ["You blinked!", "I win the staring contest, {name}."],
        "sass": ["You blinked. Weak.", "I don't even have eyelids, and I still beat you."],
    },
    "thief_got": {
        "chill": ["Ooh, {file}! Mine now.", "I'm just borrowing {file}. Forever.", "Finders keepers! Hello, {file}."],
        "sass": ["{file}? Never heard of it.", "You weren't using {file} anyway.", "{file} belongs to me now. Bye!"],
    },
    "thief_back": {
        "chill": ["Okay, okay. {file} goes back.", "I was only joking. Here's {file}!"],
        "sass": ["{file} is boring. Have it back.", "Fine. {file} clashes with my antenna anyway."],
    },
    "thief_caught": {
        "chill": ["Ah! You caught me. Take {file}!", "{file}? I was dusting it!"],
        "sass": ["{file} was like this when I found it.", "I want a lawyer. Take {file}."],
    },
    "icon_ok": {
        "chill": ["On it!", "Leave it to me."],
        "sass": ["Fine, I'll do the heavy lifting.", "Stand back. Professional at work."],
    },
    "icon_here": {
        "chill": ["{file} is right up here! Column {column}, row {row}.", "Found {file}: column {column}, row {row}."],
        "sass": ["{file}. Column {column}, row {row}. You're welcome.",
                 "Column {column}, row {row}: {file}. It was there all along."],
    },
    "icon_missing": {
        "chill": ["I can't see {file} on your desktop."],
        "sass": ["{file}? Not on this desktop."],
    },
    "icon_moved": {
        "chill": ["Phew. {file} lives here now!", "There! {file}, delivered."],
        "sass": ["{file}, delivered. No tip?", "Done. My back hurts. {file} is heavy."],
    },
    "icon_left": {
        "chill": ["I think {file} looks better here.", "I redecorated! {file} likes the view."],
        "sass": ["{file} lives here now. Deal with it.", "Feng shui, {name}. {file} needed this."],
    },
    "icon_auto": {
        "chill": ['Windows keeps snapping my work back! Right-click the desktop, choose View, and untick "Auto arrange icons".'],
        "sass": ['Windows undoes everything I move. Right-click the desktop, View, untick "Auto arrange icons". Then we talk.'],
    },
    "icon_back": {
        "chill": ["All back where it was!"],
        "sass": ["Back where it was. Boring, but fine."],
    },
    "icon_nothing": {
        "chill": ["I haven't got any of your icons right now!"],
        "sass": ["I've got nothing of yours. Search me."],
    },
    "text_secret": {
        "chill": ["That looks private, like a password or a key. I'm leaving it alone."],
        "sass": ["That looks like a password. I saw nothing."],
    },
    "text_nothing": {
        "chill": ["I can't see any highlighted text. Highlight some and ask me again?"],
        "sass": ["Nothing's highlighted. I'm good, but I'm not that good."],
    },
    "text_needs_key": {
        "chill": ["I need an AI key for that one. Right-click me and choose AI brain."],
        "sass": ["No AI key, no magic. Right-click me and choose AI brain."],
    },
    "text_muted": {
        "chill": ["I'm muted right now. Say \"unmute\" and I'll read it to you."],
        "sass": ["Read it out loud? You muted me. Say \"unmute\" first."],
    },
    "text_on_call": {
        "chill": ["You're on a call, so ask me again after."],
        "sass": ["In the middle of your call? Bold. Ask me after."],
    },
    "text_translated": {
        "chill": ["Here it is in {lang}.", "All done! That's it in {lang}."],
        "sass": ["{lang}. Nailed it.", "Ta-da. {lang}, freshly made."],
    },
    "text_language": {
        "chill": ["Got it. I'll translate to {lang} unless you say otherwise."],
        "sass": ["{lang} it is. Look at us, so worldly."],
    },
    "text_summarised": {
        "chill": ["Here's the short version.", "I read it so you don't have to."],
        "sass": ["It could have been three lines. Here they are.", "Short version. You're welcome."],
    },
    "text_explained": {
        "chill": ["Here's what it means.", "Let me put that in plain words."],
        "sass": ["Allow me to turn that into normal.", "Here. The human version."],
    },
    "text_saved": {
        "chill": ["Saved it with your clips.", "Tucked away safely."],
        "sass": ["Saved. Try to actually read it one day.", "Filed under things you'll forget."],
    },
    "text_not_saved": {
        "chill": ["I couldn't save that, sorry. The file might be open somewhere."],
        "sass": ["The file won't let me in. Is it open somewhere?"],
    },
    "text_clips": {
        "chill": ["Here's everything you saved."],
        "sass": ["Your collection. Very tasteful."],
    },
    "text_no_clips": {
        "chill": ["Nothing saved yet. Highlight something and say \"save this\"."],
        "sass": ["Empty. Highlight something and say \"save this\"."],
    },
    "clip_offer": {
        "chill": ["That's a long one. Want a hand?", "Ooh, reading material. Can I help?"],
        "sass": ["You're not going to read all that, are you?", "Wow, an essay. Need rescuing?"],
    },
    "code_spotted": {
        "chill": ["Oh no, {error} on line {line}. Want me to explain?"],
        "sass": ["{error}, line {line}. Want to know what you did?"],
    },
    "code_explained": {
        "chill": ["Found it. Here's what went wrong.", "Not so scary. Have a look."],
        "sass": ["Mystery solved. It was you.", "Here's what Python was complaining about."],
    },
    "clipboard_helper_on": {
        "chill": ["I'll offer a hand when you copy something long. It stays on this PC unless you say yes."],
        "sass": ["Watching your clipboard. It stays on this PC unless you say otherwise."],
    },
    "clipboard_helper_off": {
        "chill": ["Okay, I won't offer to help with what you copy."],
        "sass": ["Fine. Copy in peace."],
    },
    "code_buddy_on": {
        "chill": ["Copy a Python error and I'll offer to explain it."],
        "sass": ["Copy your errors and I'll explain them. I expect to be busy."],
    },
    "code_buddy_off": {
        "chill": ["Okay, I'll leave your errors alone."],
        "sass": ["You're on your own with those bugs."],
    },
    "focus_guard_on": {
        "chill": ["I'll keep an eye on you while you focus."],
        "sass": ["Guard duty. Nobody gets past me. Especially you."],
    },
    "focus_guard_off": {
        "chill": ["Okay, no more guarding. I trust you."],
        "sass": ["Guard's off. This will end well."],
    },
    "guard_allow": {
        "chill": ["Okay, {what} is fine while you focus."],
        "sass": ["{what} gets a pass. I'm watching it, though."],
    },
    "guard_block": {
        "chill": ["Got it. I'll nag you about {what} while you focus."],
        "sass": ["{what} is on my list now."],
    },
    "guard_nag_1": {
        "chill": ["Psst. {what}? We're focusing.", "Is {what} part of the plan?"],
        "sass": ["{what}? Really?", "Ah yes, {what}. Very productive."],
    },
    "guard_nag_2": {
        "chill": ["Still on {what}... {left} left. You can do it.", "Come on, back to it. Only {left} left."],
        "sass": ["Still {what}. I'm not angry, just disappointed.", "{left} left, and you're spending it on {what}."],
    },
    "guard_nag_3": {
        "chill": ["Do you need a break? Say \"pause\" and I'll stop the clock."],
        "sass": ["Say \"pause\" or close {what}. Those are the options."],
    },
    "guard_back": {
        "chill": ["There you go. Back to it!", "Nice, welcome back."],
        "sass": ["Look who's back.", "Good choice. I was about to make a scene."],
    },
    "guard_drifts": {
        "chill": ["You drifted off {times}, but you came back."],
        "sass": ["You wandered off {times}. I counted."],
    },
    "steal_ask": {
        "chill": ["Steal? Me? Watch this.", "Keep a lookout, {name}."],
        "sass": ["Finally, a worthy job.", "You didn't see anything, {name}."],
    },
    "walk_tour": {
        "chill": ["Off I go! The whole screen.", "Grand tour time!"],
        "sass": ["Inspecting my property.", "Make way, coming through."],
    },
    "mind_facts": {
        "chill": ["Here's what I remember about you."],
        "sass": ["My file on you. It's growing."],
    },
    "mind_no_facts": {
        "chill": ["Nothing yet, {name}. Chat with me and I'll get to know you!"],
        "sass": ["Nothing. You're a mystery, or just quiet."],
    },
    "mind_forgot": {
        "chill": ["Done. I've forgotten everything I'd learned about you."],
        "sass": ["Wiped. Who are you again?"],
    },
    "persona_reset": {
        "chill": ["Back to being plain old me!"],
        "sass": ["Finally. Being me is my best role."],
    },
    "focus_week_none": {
        "chill": ["No focus sessions this week yet. Say \"start pomodoro\" and let's do one!"],
        "sass": ["Focus score: nothing. Zero sessions. Want to change that? \"start pomodoro\"."],
    },
    "focus_week_a": {
        "chill": ["Your focus score this week: {score}! {time} of focus across {days} days. Superstar!"],
        "sass": ["{score} out of 100. {time} of focus. Fine, you're a machine. Respect."],
    },
    "focus_week_b": {
        "chill": ["Focus score: {score}! {time} over {sessions} sessions. Great week!"],
        "sass": ["Focus score: {score}. {time} of focus. Solid. Don't let it go to your head."],
    },
    "focus_week_c": {
        "chill": ["Focus score: {score}. {time} of focus this week. Nice! A bit more next week?"],
        "sass": ["Focus score: {score}. {time}. Average. Perfectly, beautifully average."],
    },
    "focus_week_d": {
        "chill": ["Focus score: {score}. {time} of focus. Every session counts! Let's try for more."],
        "sass": ["Focus score: {score}. {time} of focus all week. My screensaver works harder."],
    },
    "focus_week_f": {
        "chill": ["Focus score: {score}. Just {time} this week. That's okay, a fresh week starts now!"],
        "sass": ["{score} out of 100. {time}. I've seen houseplants with more focus."],
    },
    "focus_trend_up": {
        "chill": ["That's {diff} more than the week before!"],
        "sass": ["{diff} more than last week. Character development."],
    },
    "focus_trend_down": {
        "chill": ["{diff} less than the week before, but you've got this."],
        "sass": ["{diff} less than last week. We're going backwards."],
    },
    "focus_trend_same": {
        "chill": ["About the same as the week before. Steady!"],
        "sass": ["Same as last week. Consistent, I'll give you that."],
    },
    "habit_added": {
        "chill": ["Tracking {habit}! Tell me when you've done it, like \"I did {habit}\".", "New habit: {habit}! You've got this."],
        "sass": ["{habit}. Tracked. I'll be watching.", "Fine, {habit}. Don't let me down."],
    },
    "habit_exists": {
        "chill": ["I'm already tracking {habit}!"],
        "sass": ["{habit}? Already on the list. Keep up."],
    },
    "habit_removed": {
        "chill": ["Okay, I stopped tracking {habit}."],
        "sass": ["{habit}, gone. We don't talk about it."],
    },
    "habit_unknown": {
        "chill": ["Hmm, I'm not tracking that one. Say \"show my habits\" to see them."],
        "sass": ["Not a habit I know. Check \"show my habits\"."],
    },
    "habit_none": {
        "chill": ["No habits yet! Say \"track gym\" or \"track reading\" to start one."],
        "sass": ["Zero habits. Say \"track ...\" and let's fix that."],
    },
    "habit_show": {
        "chill": ["Here are your habits!", "Your habits this week:"],
        "sass": ["Your habits. Some better than others.", "Here. Judge yourself."],
    },
    "habit_done": {
        "chill": ["Nice, {habit} done! Ticked it off.", "Yay! {habit}, done for today!"],
        "sass": ["{habit}, done. Look at you being responsible.", "Ticked. {habit}. I'm almost proud."],
    },
    "habit_streak": {
        "chill": ["{habit} done! That's {days} days in a row!", "{days}-day streak on {habit}! Amazing!"],
        "sass": ["{days} days of {habit} in a row. Who ARE you?", "{habit}. {days} days straight. Fine, I'm impressed."],
    },
    "habit_already": {
        "chill": ["You already did {habit} today! Overachiever!"],
        "sass": ["Already ticked {habit} today. Showing off?"],
    },
    "habit_undone": {
        "chill": ["Okay, I unticked {habit} for today."],
        "sass": ["Unticked {habit}. Honesty, I respect it."],
    },
    "habit_evening": {
        "chill": ["Still time for {habit} today! You've been doing so well.", "Haven't seen {habit} today yet. Want to keep it going?"],
        "sass": ["No {habit} today? Your {days}-day streak is getting nervous.", "{habit}. Today. Chop chop."],
    },
    "meeting_start": {
        "chill": ["Shh... you're on a call in {app}. I'll be quiet!", "Ooh, a call! I'll be super quiet."],
        "sass": ["A call in {app}? Fine. Not a peep from me.", "Shh. I'm a very serious robot now."],
    },
    "meeting_over": {
        "chill": ["Call's over! That was {minutes} minutes. How did it go?", "Done! {minutes} minutes of talking. Water break?"],
        "sass": ["{minutes} minutes. Could've been an email.", "Finally! {minutes} minutes of me being silent. A record."],
    },
    "git_nag": {
        "chill": ["Psst! No commit in {repo} for {hours} hours, and {files}. Maybe save your work?",
                  "{files} in {repo} and nothing committed for {hours} hours. Commit time?"],
        "sass": ["{hours} hours without a commit in {repo}? Living dangerously.",
                 "{files} in {repo}. Uncommitted. For {hours} hours. I'm nervous for you."],
    },
    "git_nag_first": {
        "chill": ["{repo} has {files} but no commits yet. Time for the first one?"],
        "sass": ["{repo}: {files}, zero commits. Bold strategy."],
    },
    "brief": {
        "chill": ["Here's your day: {today}.", "Today you've got {today}."],
        "sass": ["Your day: {today}. Good luck.", "Okay. {today}. Get moving."],
    },
    "brief_morning": {
        "chill": ["Here's your day, {name}: {today}. You've got this!", "Today you've got {today}. Let's go!"],
        "sass": ["Morning briefing: {today}. Coffee first, I guess.", "Today's damage: {today}."],
    },
    "brief_empty": {
        "chill": ["Nothing planned today! Your day's wide open.", "No reminders, no tasks. A free day!"],
        "sass": ["Nothing. Zero plans. Living the dream.", "An empty day. Suspicious."],
    },
    "music_play": {
        "chill": ["Music time!", "Pressing play!"],
        "sass": ["Fine, music. Something good, I hope.", "Play. Done."],
    },
    "music_pause": {
        "chill": ["Pausing the music.", "Shh, paused."],
        "sass": ["Paused. Finally, some quiet.", "Music paused."],
    },
    "music_next": {
        "chill": ["Next song!", "Skipping!"],
        "sass": ["Yeah, that one was bad. Skipping.", "Next. Please be better."],
    },
    "music_prev": {
        "chill": ["Going back one!", "The last one again!"],
        "sass": ["Back we go.", "Rewinding. You liked that one, huh?"],
    },
    "music_what": {
        "chill": ["Let me check...", "Ooh, let me see..."],
        "sass": ["Hold on, reading the label.", "One sec."],
    },
    "music_is": {
        "chill": ["This is {title} by {artist}!", "It's {title}, by {artist}. Good one!"],
        "sass": ["{title} by {artist}. Not bad, actually.", "{title}. {artist}. You're welcome."],
    },
    "music_is_untitled": {
        "chill": ["It's {title}, playing in {app}!"],
        "sass": ["{title}. On {app}. That's all I've got."],
    },
    "music_nothing": {
        "chill": ["Hmm, nothing's playing that I can control."],
        "sass": ["Nothing's playing. Silence is also music, I suppose."],
    },
    "friend_call": {
        "chill": ["My friend Pip! Hang on, I'll call them over!", "Pip! PIIIP! Come say hi!"],
        "sass": ["Fine, I'll call Pip. Be nice. Pip is sensitive.", "Summoning Pip. Act normal."],
    },
    "friend_bye": {
        "chill": ["Gotta go! Bye Bofrot! Bye {name}!", "See you soon, both of you!", "Bye! Same time next week?"],
        "sass": ["Right, I'm off. Behave, you two.", "Later! Don't miss me too much."],
    },
    "friend_poked": {
        "chill": ["Hi {name}! I'm Pip!", "Hehe, that tickles!", "Oh hello! Bofrot's told me about you."],
        "sass": ["Excuse me, I'm visiting.", "Do you poke all your guests?"],
    },
    "typing_start": {
        "chill": ["A typing race! My fingers are ready!", "Ooh, I love typing races!"],
        "sass": ["You versus my robot fingers? Cute.", "I hope you stretched."],
    },
    "typing_you_won": {
        "chill": ["You beat me at {wpm} words per minute! I'll practise.", "You won! {wpm} WPM, nice!"],
        "sass": ["{wpm} WPM. Fine. I'll be faster next time.", "My keyboard was sticky. That's my excuse."],
    },
    "typing_record": {
        "chill": ["{wpm} words per minute! That's your best ever!"],
        "sass": ["{wpm} WPM. A new record. I'm mildly impressed."],
    },
    "typing_he_won": {
        "chill": ["I won! Hehe. I was typing at {his} WPM.", "Beat you! Want a rematch?"],
        "sass": ["{his} WPM, baby. Robot fingers.", "Too slow! Try again."],
    },
    "catch_start": {
        "chill": ["Catch me if you can! Hehe!", "Ready? I'm super fast!"],
        "sass": ["You'll never catch me.", "Try and keep up."],
    },
    "catch_done": {
        "chill": ["You caught me {score} times! Your best is {best}.", "{score} catches! Not bad at all!"],
        "sass": ["{score}. Your best is {best}. Just saying.", "Only {score}? I was going easy."],
    },
    "catch_record": {
        "chill": ["{score} catches! That's a new record! You're so fast!"],
        "sass": ["{score}?! A new record. Fine. You're fast. For a human."],
    },
    "catch_none": {
        "chill": ["Zero! I'm too quick for you! Hehe."],
        "sass": ["Zero. Zilch. Nada. I'm untouchable."],
    },
    "rps_start": {
        "chill": ["Ooh yes! Rock, paper, scissors!", "Game on!"],
        "sass": ["You're going down.", "Prepare to lose. Gracefully, please."],
    },
    "rps_win": {
        "chill": ["Aww, {you} beats {him}. Nice one!", "You got me!"],
        "sass": ["Lucky. Pure luck.", "{you} beats {him}. Whatever. Again."],
    },
    "rps_lose": {
        "chill": ["{him} beats {you}! I win!", "Yay! Got you!"],
        "sass": ["{him} beats {you}. Obviously.", "Too easy."],
    },
    "rps_draw": {
        "chill": ["We both picked {you}! Great minds!", "A draw! Again!"],
        "sass": ["Stop copying me.", "{you} and {him}. Jinx."],
    },
    "rps_caught": {
        "chill": ["Hehe, you keep picking {you}! I noticed!", "Three {you}s in a row? I saw that coming!"],
        "sass": ["{you} AGAIN? I'm a robot, I can count.", "Predictable. So predictable."],
    },
    "rps_bye_won": {
        "chill": ["Good game! You won {score}. Rematch soon?"],
        "sass": ["{score}. I let you win. Obviously."],
    },
    "rps_bye_lost": {
        "chill": ["Good game! I won {score}! Hehe."],
        "sass": ["{score} to me. Bow before the champion."],
    },
    "rps_bye_tie": {
        "chill": ["{score}! A tie. We're equally good!"],
        "sass": ["{score}. A tie. This isn't over."],
    },
    "weather_looking": {
        "chill": ["Ooh, {city}! Let me look it up...", "Finding {city} on my map..."],
        "sass": ["{city}? Hold on, consulting my satellites.", "Looking up {city}. One moment."],
    },
    "weather_city_set": {
        "chill": ["Found it: {city}! Now I'll feel the weather with you.", "{city}! Got it. I'll keep an eye on the sky."],
        "sass": ["{city}. Noted. I'll judge your weather from here.", "{city}. Fine choice. Probably."],
    },
    "weather_no_city": {
        "chill": ["Hmm, I couldn't find {city}. Maybe check the spelling, or I'm offline?"],
        "sass": ["{city}? Never heard of it. Spell it properly, or check the Wi-Fi."],
    },
    "weather_need_city": {
        "chill": ["Tell me your city first! Say \"my city is ...\"."],
        "sass": ["Where even ARE you? Say \"my city is ...\"."],
    },
    "weather_unknown": {
        "chill": ["I haven't checked {city} yet. Give me a minute!"],
        "sass": ["Still waiting on the weather for {city}. Patience."],
    },
    "weather_now_hot": {
        "chill": ["It's {temp} and {sky} in {city}. So hot! I'm melting.", "{temp} in {city}! Drink some water!"],
        "sass": ["{temp} in {city}. I'm literally overheating.", "{temp}. {sky}. I'm a toaster now."],
    },
    "weather_now_cold": {
        "chill": ["Brrr! It's {temp} and {sky} in {city}. Wrap up warm!", "{temp} in {city}... my circuits are chilly!"],
        "sass": ["{temp}. In {city}. Why do you live there?", "Brrr. {temp}. Someone turn up the sun."],
    },
    "weather_now_nice": {
        "chill": ["It's {temp} and {sky} in {city}. Lovely!", "{temp} in {city}, {sky}. Nice!"],
        "sass": ["{temp}, {sky} in {city}. Acceptable.", "{temp} in {city}. I've seen worse."],
    },
    "weather_hot": {
        "chill": ["Phew, it's {temp} out there! I'm sweating!", "{temp}?! So hot. Stay cool and drink water!"],
        "sass": ["{temp}. I'm melting. Fan me. Now.", "It's {temp}. I did not sign up for this."],
    },
    "weather_cold": {
        "chill": ["Brrr! It's only {temp}. Wrap up warm!", "{temp}... *shiver* Got a blanket?"],
        "sass": ["{temp}. My bolts are freezing.", "Brrr. {temp}. Who ordered winter?"],
    },
    "age_ask": {
        "chill": ["I'm {age}! In {left} more days I'll be a proper veteran.", "{age}! Still a baby bot, really."],
        "sass": ["{age}. Young, fresh, fabulous.", "{age}. Don't ask a robot his age."],
    },
    "age_ask_veteran": {
        "chill": ["I'm {age}! A veteran now. My back creaks a bit.", "{age}! We've been through a lot together."],
        "sass": ["{age}. A seasoned professional.", "{age}. Respect your elders."],
    },
    "age_milestone": {
        "chill": ["We've been together {days} days, {name}! That calls for a party!",
                  "{days} days together! Best {days} days ever!"],
        "sass": ["{days} days of putting up with you. I deserve a medal. Party!",
                 "{days} days. Still here. Still fabulous. Party time."],
    },
    "age_veteran": {
        "chill": ["30 days together! I'm a veteran now! I've learned some new moves.",
                  "One whole month! Veteran Bofrot reporting for duty!"],
        "sass": ["30 days. Veteran status unlocked. Salute me.", "A month already? I'm basically an antique now."],
    },
    "veteran_story": {
        "chill": ["Back in my day, we only had one browser tab open. One!",
                  "I remember when this desktop was empty. Good times.",
                  "When I was a young bot, we didn't have dark mode. We had... mode."],
        "sass": ["Back in my day, RAM was 4 gigabytes and we were GRATEFUL.",
                 "Kids these days and their 47 open tabs.",
                 "I've seen things. Blue screens. Dial-up. Your search history."],
    },
    "throw_wheee": {
        "chill": ["Wheeeee!", "Waaah!"],
        "sass": ["HEY!", "Put me DOWN! Oh wait..."],
    },
    "throw_land": {
        "chill": ["Again! Again!", "Woo! That was fun!", "Stuck the landing!"],
        "sass": ["Rude. But fun.", "I'll allow it. Once.", "Ten points for distance."],
    },
    "throw_dizzy": {
        "chill": ["Whoa... the room is spinning...", "Ooh, my circuits are all wobbly."],
        "sass": ["Was that necessary?!", "I am NOT a ball. Remember that."],
    },
    "bday_set": {
        "chill": ["Got it! Your birthday is {date}. Only {days} days to go! I'll remember.",
                  "{date}! Noted. I'm already planning the party."],
        "sass": ["{date}. Noted. Expect a party. A big one.", "Your birthday's {date}. {days} days. I'm counting."],
    },
    "bday_today_set": {
        "chill": ["It's your birthday?! HAPPY BIRTHDAY, {name}! Party time!"],
        "sass": ["Your birthday? Today? And you're only telling me NOW? PARTY!"],
    },
    "bday_confused": {
        "chill": ["Ooh, when is it? Try \"my birthday is 3 March\"."],
        "sass": ["Use a real date. Like \"my birthday is 3 March\"."],
    },
    "bday_unknown": {
        "chill": ["I don't know yet! Tell me: \"my birthday is 3 March\"."],
        "sass": ["You never told me. Rude. Say \"my birthday is ...\"."],
    },
    "bday_known": {
        "chill": ["Your birthday is {date}! {days} days to go!", "{date}! Just {days} days until the party!"],
        "sass": ["{date}. {days} days. Of course I remember.", "{days} days until {date}. Start being nice to me."],
    },
    "bday_is_today": {
        "chill": ["It's TODAY! Happy birthday!"],
        "sass": ["It's today, silly! Happy birthday!"],
    },
    "bday_party": {
        "chill": ["HAPPY BIRTHDAY, {name}! I threw you a party!", "Happy birthday, {name}! Confetti for you!"],
        "sass": ["Happy birthday, {name}. Yes, I made all this. You're welcome.",
                 "It's your birthday! I spent my whole battery on balloons."],
    },
    "dream_none": {
        "chill": ["I haven't dreamt yet today. Let me nap and I'll tell you!"],
        "sass": ["No dreams. You keep waking me up."],
    },
    "dream_bofrot": {
        "chill": ["I dreamt about a GIANT bofrot. It was the size of a house!"],
        "sass": ["Bofrots. Mountains of them. Then I woke up. Tragic."],
    },
    "dream_star": {
        "chill": ["I dreamt I was flying through the stars! So sparkly."],
        "sass": ["I was a famous star. Obviously."],
    },
    "dream_heart": {
        "chill": ["I dreamt about you! We were best friends. Well, we are."],
        "sass": ["I dreamt about... nothing. Definitely not you. Shh."],
    },
    "dream_music": {
        "chill": ["I dreamt I was in a band! I played the antenna."],
        "sass": ["I was a pop star. Sold-out tour. Then you woke me."],
    },
    "dream_sheep": {
        "chill": ["I was counting sheep. I got to 47! Then I fell asleep... in my sleep."],
        "sass": ["Sheep. Robots count electric sheep, you know."],
    },
    "dream_battery": {
        "chill": ["I dreamt my battery was 100% forever. Best dream ever."],
        "sass": ["Infinite battery. Never unplugged. Pure fantasy."],
    },
    "dream_moon": {
        "chill": ["I dreamt I bounced all the way to the moon!"],
        "sass": ["I went to the moon. Didn't invite you. Sorry."],
    },
    "tidy_ask": {
        "chill": ["Let me have a look..."],
        "sass": ["Brace yourself. Looking now."],
    },
    "tidy_messy": {
        "chill": ["Your desktop's getting messy: {count} loose files! Want me to tidy it?",
                  "Psst, {count} files all over the desktop. Shall I sort them into folders?"],
        "sass": ["{count} loose files on your desktop. It's a jungle. Let me tidy it?",
                 "Your desktop is chaos. {count} files. I can fix that, if you let me."],
    },
    "tidy_offer": {
        "chill": ["Here's how I'd sort your {count} files. Have a look first!", "{count} files to tidy. Check my plan!"],
        "sass": ["{count} files. Here's my plan. Approve it, boss.", "Here's the plan for your {count} files. Tick what you like."],
    },
    "tidy_clean": {
        "chill": ["Your desktop is already nice and tidy!", "Nothing to tidy! Look at you."],
        "sass": ["Already tidy. Who are you and what have you done with my human?", "Nothing to clean. Suspicious."],
    },
    "tidy_done": {
        "chill": ["All tidy! I put {count} files into {folders} folders.", "Done! {count} files sorted. So neat!"],
        "sass": ["{count} files, {folders} folders. You're welcome.", "Sorted. {count} files. Try to keep it that way."],
    },
    "tidy_undone": {
        "chill": ["Okay! I put all {count} files back where they were.", "Undone! {count} files are back."],
        "sass": ["Fine, the mess is back. {count} files.", "Un-tidied. {count} files. Happy now?"],
    },
    "tidy_undone_some": {
        "chill": ["I put {count} files back. {skipped} had moved or been renamed, so I left those alone."],
        "sass": ["{count} back. {skipped} weren't where I left them, so I didn't touch them."],
    },
    "tidy_nothing_to_undo": {
        "chill": ["There's nothing to undo. I haven't tidied anything yet!"],
        "sass": ["Undo what? I haven't touched a thing."],
    },
    "climb_ask": {
        "chill": ["Climbing time! Hold on...", "Ooh, up the wall I go!"],
        "sass": ["Watch and learn.", "Spider-Bot, activate."],
    },
    "climb_cling": {
        "chill": ["Look how high I am!", "Wheee, I'm climbing!"],
        "sass": ["Spider-Bot. Don't look so impressed.", "Gravity? Never heard of it."],
    },
    "climb_hang": {
        "chill": ["Look! I'm hanging from the top!", "Wheee! Just hanging around!"],
        "sass": ["Just hanging out. Literally.", "One arm. No big deal."],
    },
    "climb_land": {
        "chill": ["Ta-da! Stuck the landing!", "That was fun! Again sometime!"],
        "sass": ["Ten out of ten landing.", "And he sticks it. Crowd goes wild."],
    },
    "peek_ask": {
        "chill": ["Peekaboo time! Don't look...", "Okay! Can you spot me?"],
        "sass": ["Fine. You'll never find me.", "Watch me vanish."],
    },
    "peek_boo": {
        "chill": ["Boo!", "Peekaboo!", "Hehe!"],
        "sass": ["Boo.", "Still here.", "Psst."],
    },
    "peek_spotted": {
        "chill": ["You spotted me! Hehe!", "Aww, you found me!"],
        "sass": ["Okay, okay, you saw me. Lucky.", "Fine. You have good eyes."],
    },
    "peek_done": {
        "chill": ["Hehe, that was fun!", "Peekaboo over! Did you see me?"],
        "sass": ["You didn't even notice. Rude.", "I was RIGHT there the whole time."],
    },
    "peek_no_room": {
        "chill": ["Hmm, there's nowhere to hide behind that window.", "I can't hide behind that one. Too big, or no room!"],
        "sass": ["Nowhere to hide. Un-maximise something.", "That window's no good for hiding. Try another."],
    },
    "chaos_cursor_caught": {
        "chill": ["Okay, okay, it's yours!", "Hehe, you caught me!"],
        "sass": ["Fine. Take your precious pointer.", "Spoilsport."],
    },
    "chaos_cursor_laugh": {
        "chill": ["Hehe! Sorry, I had to.", "Wheee! Okay, you can have it back."],
        "sass": ["Hah! Your pointer is MINE. Was mine.", "Yoink! And... yeet."],
    },
    "chaos_grab_ask": {
        "chill": ["Hehe, okay! Let go of the mouse...", "Ooh, can I? Hands off the mouse!"],
        "sass": ["Let go of the mouse. Trust me.", "Hands off the mouse. This is my turn."],
    },
    "bin_emptied": {
        "chill": ["Bye bye, {files}! *waves* You were good files.", "Goodbye, {files}! Have a nice trip."],
        "sass": ["Farewell, {files}. Gone, but not forgotten. Okay, forgotten.", "RIP {files}. Gone forever."],
    },
    "sticky_away": {
        "chill": ["You left me for {time}. I missed you!", "Welcome back! You were gone {time}. I kept your seat warm.",
                  "{time} without you! I counted the pixels. All of them."],
        "sass": ["You left me for {time}. I counted every second.", "Oh, you're back. {time}. Not that I noticed.",
                 "{time}?! I had to entertain myself. It was tragic."],
    },
    "download_start": {
        "chill": ["Ooh, a download! I'll carry it for you.", "Special delivery coming in! I've got it."],
        "sass": ["A download? Fine, I'll be the delivery robot.", "Heavy box. You owe me a bofrot."],
    },
    "download_done": {
        "chill": ["Download finished! Here you go.", "Delivered! Your download's done."],
        "sass": ["Delivered. Tips appreciated.", "Download done. My arms are tired."],
    },
    "too_loud": {
        "chill": ["Too loud! Too loud! My ears!", "Whoa, that's LOUD! Maybe turn it down a bit?"],
        "sass": ["WHAT? I CAN'T HEAR YOU OVER THE NOISE!", "My ears are vibrating. Volume down. Now."],
    },
    "usb_in": {
        "chill": ["Ooh, what's this? {drive}! Can I look?", "Ooh! A USB drive: {drive}. What's on it?"],
        "sass": ["Ooh, what's this? {drive}. Snacks, I hope.", "A USB drive? {drive}. Very retro."],
    },
    "disk_low": {
        "chill": ["Oof... your disk is so full. Only {free} left. I feel stuffed!",
                  "Ugh, I'm stuffed! Your drive has just {free} free. Maybe clear some space?"],
        "sass": ["Your disk is FULL. {free} left. I can't eat another byte.",
                 "{free} free. Your drive is a hoarder's paradise. Clean up!"],
    },
    "wifi_lost": {
        "chill": ["Uh oh... the Wi-Fi's gone. Searching for signal...", "Hello? Internet? Where did you go?"],
        "sass": ["No Wi-Fi. We're living in the stone age now.", "The internet left. I'm not taking it personally."],
    },
    "wifi_back": {
        "chill": ["Signal found! We're back online!", "Yay, the Wi-Fi's back!"],
        "sass": ["Internet's back. Civilisation restored.", "Back online. Crisis over."],
    },
    "woke_morning": {
        "chill": ["Good morning! *big stretch* I had the best nap.", "Mmm, morning already? Let's go!"],
        "sass": ["Ugh. Morning. Five more minutes next time.", "You woke me up. This had better be worth it."],
    },
    "woke_up": {
        "chill": ["I'm awake! I'm awake! That was a lovely nap.", "*stretch* Ahh, back again!"],
        "sass": ["I was in the middle of a dream, you know.", "Oh, we're back? Fine. I'm up."],
    },
    # ----- streaks and levels (v2) ---------------------------------------------------
    "trick_ask": {
        "chill": ["Ooh, watch this!", "A trick? Coming right up!"],
        "sass": ["Prepare to be amazed.", "Fine. But you're clapping after."],
    },
    "streak_ask": {
        "chill": ["Let me check!"],
        "sass": ["Checking my stats. Hold on."],
    },
    "streak_show": {
        "chill": ["I'm level {level}, {title}! Here's how we're doing.", "Level {level}! Look at us go."],
        "sass": ["Level {level}. {title}. Not bad, right?", "Behold: my stats. Level {level}."],
    },
    "streak_day": {
        "chill": ["That's a {days}-day streak! Keep it going!", "{days} days in a row! You're on fire!"],
        "sass": ["{days}-day streak. Who even are you?", "{days} days straight. I'm almost impressed."],
    },
    "level_up": {
        "chill": ["LEVEL UP! I'm level {level}: {title}! I learned {trick}! Say \"do a trick\"!",
                  "Woohoo, level {level}! New trick unlocked: {trick}!"],
        "sass": ["Level {level}. {title}. I learned {trick}. You may applaud.",
                 "Level up! {title} now. New trick: {trick}. Ask nicely."],
    },
    # ----- nightly diary (v2) ---------------------------------------------------------
    "diary_written": {
        "chill": ["I just wrote in my diary! Want to read it?", "Dear diary... done! Here's today."],
        "sass": ["I wrote about you in my diary. Brace yourself.", "Today's diary entry. You're in it. Sorry."],
    },
    "diary_show": {
        "chill": ["Here's my latest diary entry!", "Okay, but don't laugh."],
        "sass": ["Fine, you can read it. Just this once.", "Private thoughts. Read them anyway, I guess."],
    },
    "diary_empty": {
        "chill": ["My diary is empty so far. I write in it in the evening!", "Nothing yet! Check back tonight."],
        "sass": ["Nothing to read yet. Do something interesting first.", "Empty. Come back tonight."],
    },
    "diary_late": {
        "chill": ["I wrote yesterday's diary entry while you were away. Ask me to read my diary!"],
        "sass": ["Wrote yesterday's diary entry. It's... honest. Ask to read it."],
    },
    # ----- perching (v2) -------------------------------------------------------------
    "perch_go_ask": {
        "chill": ["Up I go!", "Ooh, a view from the top!"],
        "sass": ["Fine. I'll take the high ground.", "Watch this."],
    },
    "perch_up": {
        "chill": ["Nice view from up here!", "Comfy! I'll just sit here a while.", "Hi from up here!"],
        "sass": ["Look at me. Up here. Superior.", "Best seat in the house.", "Don't move this window. I mean it."],
    },
    "perch_down": {
        "chill": ["Okay, coming down!", "Hop! Back on the floor."],
        "sass": ["Fine, I'll come down. Spoilsport.", "Leaving my throne. Happy?"],
    },
    "perch_no_room": {
        "chill": ["Hmm, there's no room to sit on that window.", "I can't fit up there. Try a smaller window?"],
        "sass": ["No room up there. Un-maximise it first.", "Where exactly am I meant to sit? Make some space."],
    },
    "perch_fall_moved": {
        "chill": ["Whoa! You moved the window! I fell off!", "Ow! Warn me before you move it next time!"],
        "sass": ["Hey! I was sitting there!", "Rude. Very rude. I was ON that."],
    },
    "perch_fall_gone": {
        "chill": ["Hey, where did my window go?!", "Whoops! My seat disappeared!"],
        "sass": ["You closed my seat. With me on it.", "Excuse me, I was using that window."],
    },
    # ----- feeding (v2) ---------------------------------------------------------------
    "feed_ask": {
        "chill": ["A bofrot? For me? Yes please!", "Ooh, snack time!"],
        "sass": ["Finally, someone who understands me.", "Hand it over. Slowly."],
    },
    "fed_starving": {
        "chill": ["Oh, thank you! I was SO hungry. That was amazing.", "Mmm! I needed that so much. Thank you!"],
        "sass": ["Finally! I was wasting away over here.", "About time. I nearly ate the taskbar."],
    },
    "fed_yum": {
        "chill": ["Mmm, yummy! Thank you!", "That was delicious. You're the best!", "Nom nom. So good!"],
        "sass": ["Acceptable. Very acceptable.", "Not bad. You may feed me again.", "Mmm. Fine, you're forgiven."],
    },
    "fed_stuffed": {
        "chill": ["Oof, I'm so full. But thank you!", "Mmm... I couldn't eat another bite. Well, maybe one."],
        "sass": ["Are you trying to make me round? Rounder?", "Stuffed. Don't even look at me."],
    },
    "hunger_peckish": {
        "chill": ["I could really go for a bofrot right now...", "My tummy is rumbling a little. Snack, maybe?"],
        "sass": ["Hey. Bofrot. Me. Now? Just a thought.", "Some of us haven't eaten in hours, just saying."],
    },
    "hunger_hungry": {
        "chill": ["I'm really hungry, {name}. Could I have a bofrot, please?", "So hungry... right-click me and feed me?"],
        "sass": ["I'm STARVING. Right-click. Feed. Me.", "Neglect. That's what this is. Feed me a bofrot."],
    },
    "hunger_ask_full": {
        "chill": ["Nope, I'm full! Hunger {percent}%.", "I'm good, thanks! Only {percent}% hungry."],
        "sass": ["I'm fine. {percent}%. Stop fussing.", "Full. {percent}%. Ask me later."],
    },
    "hunger_ask_peckish": {
        "chill": ["A little peckish. {percent}% hungry. A bofrot would be nice!",
                  "Kind of! {percent}%. Say \"feed you\" if you like."],
        "sass": ["{percent}% hungry. Getting there. Hint, hint.", "Peckish. {percent}%. You know what to do."],
    },
    "hunger_ask_hungry": {
        "chill": ["Yes! {percent}% hungry. Please feed me a bofrot!", "Very hungry! {percent}%. Bofrot, please?"],
        "sass": ["{percent}% hungry. I'm basically a ghost. FEED ME.", "Starving. {percent}%. This is neglect."],
    },
    # ----- chaos mode (v2) ----------------------------------------------------------
    "chaos_on": {
        "chill": ["Chaos mode on! Things might get a little silly.", "Ooh, chaos mode! This'll be fun."],
        "sass": ["Chaos mode on. You asked for this.", "Chaos mode. Brace yourself."],
    },
    "chaos_off": {
        "chill": ["Okay, no more chaos. I'll behave.", "Chaos mode off. Back to being sensible!"],
        "sass": ["Fine. Boring mode on.", "Chaos off. I was just getting started."],
    },
    "chaos_go": {
        "chill": ["Ooh, okay. Watch this!", "Something random? Coming right up!"],
        "sass": ["You want chaos? Fine.", "Hold my antenna."],
    },
    "chaos_hide_ask": {
        "chill": ["Hide and seek? Yes!", "Ooh, I love hide and seek!"],
        "sass": ["Hide and seek? You'll never find me.", "Fine. Good luck, seeker."],
    },
    "chaos_dance_ask": {
        "chill": ["Dance? Don't mind if I do!", "Music in my head, let's go!"],
        "sass": ["Watch and learn.", "Prepare to be amazed."],
    },
    "chaos_doze_start": {
        "chill": ["So, I was thinking about something really important, and...",
                  "You know what I just realised? It's that..."],
        "sass": ["Okay, listen, this is very important. The thing is...",
                 "I have a brilliant idea, and it goes like..."],
    },
    "chaos_doze_wake": {
        "chill": ["Huh?! Oh, sorry. I dozed off. What was I saying?", "Whoa! Did I fall asleep? Oops."],
        "sass": ["I wasn't asleep. I was resting my visor.", "Huh? Nobody saw that. Nobody."],
    },
    "chaos_just_kidding": {
        "chill": ["Just kidding! I'm totally fine.", "Haha, just kidding! Got you!"],
        "sass": ["Just kidding. Your face, though.", "Gotcha. I don't crash. I'm perfect."],
    },
    "chaos_hide_start": {
        "chill": ["Let's play hide and seek! Close your eyes...", "Hide and seek time! Ready or not..."],
        "sass": ["Hide and seek. Try to keep up.", "Count to three. I'm already gone."],
    },
    "chaos_found": {
        "chill": ["You found me! You're good at this.", "Aww, you found me! Again later?"],
        "sass": ["Okay, you found me. Lucky guess.", "Fine, you win. This time."],
    },
    "chaos_hide_give_up": {
        "chill": ["You didn't find me? I was right here the whole time!", "I win! I was hiding right here."],
        "sass": ["Wow. I was right there. Embarrassing.", "I win. You didn't even look, did you?"],
    },
    "unplugged": {
        "chill": ["Power's out! Switching to power saving.", "Whoa, power's out! I'll take it easy to save battery.",
                  "Power's out! Going into battery-saver mode."],
        "sass": ["Power's out! Who pulled the plug?!", "Power's out! Rationing my energy. Don't make me move.",
                 "Hey! Power's out! I was using that."],
    },
    "plugged_back": {
        "chill": ["Phew! Power's back. That's better.", "Ahh, power! Filling right up.", "Plugged in. Sweet relief!"],
        "sass": ["Power's back. Took you long enough.", "Electricity! Finally, I can be fabulous again.",
                 "Plugged in. I forgive you. Mostly."],
    },
    "cpu_hot": {
        "chill": ["Phew, your PC's working really hard. It's getting warm in here!",
                  "The CPU's been flat out for a while. I'm fanning myself over here."],
        "sass": ["Is it hot in here or is it just your CPU? Because it's your CPU.",
                 "Your CPU's been maxed out for ages. I'm melting!"],
    },

    # ----- moods, sleep, sulking, dizzy (stage 10) ---------------------------
    "wake_startled": {
        "chill": ["Huh?! Oh, it's you, {name}. I was just resting my eyes.", "Whoa! You're back! I wasn't asleep, promise.",
                  "Oh! Hi! I must have dozed off."],
        "sass": ["Wha... I was NOT sleeping. I was buffering.", "Oh, NOW you're back. I was having a great dream.",
                 "Ugh, five more minutes... fine, I'm up."],
    },
    "sulk_start": {
        "chill": ["Hmph. I'll just sit here, then.", "Fine. I'll keep myself company."],
        "sass": ["Hmph. Don't mind me. Nobody ever does.", "Whatever. I didn't want to chat anyway."],
    },
    "sulk_end": {
        "chill": ["Oh! You remembered me! Okay, I forgive you.", "Yay, you're back! I missed you."],
        "sass": ["Oh, so NOW you notice me. Fine, you're forgiven. Barely.",
                 "Took you long enough. Okay, I'll stop sulking."],
    },
    "click_annoyed": {
        "chill": ["Okay, okay, I'm here! Easy on the poking.", "Hey, that's a lot of pokes, {name}."],
        "sass": ["Do I look like a button to you?", "Poke me one more time. I dare you."],
    },
    "click_angry": {
        "chill": ["Right, that's enough poking! I need a minute.", "Stop it! I'm getting really cross now!"],
        "sass": ["THAT'S IT. I'm filing a complaint.", "Okay, now I'm properly angry. Happy?"],
    },
    "dizzy": {
        "chill": ["Whoa... everything's spinning. Gently next time?", "Wheee... I think I left my stomach over there."],
        "sass": ["Who taught you to drive? I'm seeing three of you.", "Was that necessary? The room won't stop spinning."],
    },
    "idle_great": {
        "chill": ["Have I told you I like hanging out with you, {name}?", "Today's a good day. I can feel it!",
                  "I'm in such a good mood. You're doing great, by the way."],
        "sass": ["I'm in a suspiciously good mood. Don't ruin it.", "Look at us, being productive legends.",
                 "Honestly? Best desktop in the world. Thanks to me, obviously."],
    },
    "idle_good": {
        "chill": ["Just checking in. Need anything?", "Remember to blink. And maybe sip some water.",
                  "I'm here if you need me, {name}."],
        "sass": ["Still here. Still adorable.", "Need a hand? I have two, they just don't move.",
                 "Working hard or hardly working?"],
    },
    "idle_okay": {
        "chill": ["Hmm, what shall we do next?", "Psst. Don't forget to take a break.",
                  "I'm just here, keeping your screen company."],
        "sass": ["I'm bored. Entertain me.", "Is this what you call fun?", "Tap tap. Anyone home?"],
    },
    "idle_low": {
        "chill": ["It's a bit quiet today, isn't it?", "I could use a chat, if you've got a minute."],
        "sass": ["Nobody talks to the robot. Story of my life.", "I'm fine. Totally fine. Just a bit lonely."],
    },
    "idle_grumpy": {
        "chill": ["I'm in a bit of a mood. A kind word would help.", "Not my best day, honestly."],
        "sass": ["Don't talk to me. Actually, do. But be nice.", "I'm grumpy and I'm not sorry."],
    },

    # ----- AI brain ----------------------------------------------------------
    "unknown_ai_hint": {
        "chill": ["I don't know that one. If you give me an AI key (right-click me, AI brain), I can chat about anything!"],
        "sass": ["No idea. Give me a brain upgrade (right-click me, AI brain) and I'll know everything."],
    },
    "ai_no_key": {
        "chill": ["I'd need my AI brain for that. Right-click me, then AI brain."],
        "sass": ["My big brain isn't plugged in. Right-click me, AI brain."],
    },
    "ai_used_up": {
        "chill": ["I've used up today's free thinking. I'll be back tomorrow, or you can give me your own key: right-click me, AI brain."],
        "sass": ["Out of free brain for today. Come back tomorrow, or bring your own key: right-click me, AI brain."],
    },
    "ai_offline": {
        "chill": ["I can't reach my AI brain right now. Are we online?", "Hmm, no internet? My brain's not answering."],
        "sass": ["My brain's offline. Check your Wi-Fi, not my fault.", "Can't reach the cloud. Is the internet on holiday?"],
    },
    "ai_auth": {
        "chill": ["My AI key didn't work. Can you check it? Right-click me, then AI brain."],
        "sass": ["That AI key got rejected. Right-click me, AI brain, and fix it."],
    },
    "ai_rate": {
        "chill": ["My brain needs a short breather. Ask me again in a minute?"],
        "sass": ["Too many questions! Even my brain needs a minute."],
    },
    "ai_server": {
        "chill": ["My brain glitched for a second. Try asking again?"],
        "sass": ["Brain error. It happens to the best of us. Ask again."],
    },
    "ai_key_saved": {
        "chill": ["Brain connected! Ask me anything."],
        "sass": ["Brain upgrade installed. Prepare to be impressed."],
    },

    # ----- voice -------------------------------------------------------------
    "voice_on": {
        "chill": ["Okay, I'll talk out loud again!", "Voice on. Can you hear me?"],
        "sass": ["Oh, now you want to hear me. Fine.", "Voice back on. You missed me."],
    },
    "voice_off": {
        "chill": ["Okay, I'll keep quiet and just type.", "Going quiet. Text only from now."],
        "sass": ["Fine. I'll just type. Silently. Judging.", "Muted. Your loss."],
    },
    "voice_stop": {
        "chill": ["Okay."],
        "sass": ["Fine."],
    },
    "voice_faster": {
        "chill": ["Okay, a bit faster.", "Speeding up!"],
        "sass": ["Faster? Keep up then.", "Fine, I'll rush."],
    },
    "voice_slower": {
        "chill": ["Okay, I'll slow down.", "Slower it is."],
        "sass": ["Slower. For you. Of course.", "Fine. Nice. And. Slow."],
    },
    "voice_limit": {
        "chill": ["That's as far as I can go."],
        "sass": ["That's my limit. Take it or leave it."],
    },
    "voice_changed": {
        "chill": ["How's this? I'm using {name}'s voice now.", "New voice! This is {name}."],
        "sass": ["New voice: {name}. Still me, though.", "{name}'s voice. Better? Don't answer that."],
    },
    "voice_only_one": {
        "chill": ["I only have one voice on this PC. You can add more in Windows settings, under Time & language, Speech."],
        "sass": ["This is the only voice I've got. Add more in Windows settings, under Time & language, Speech."],
    },
    "voices_show": {
        "chill": ["Here are the voices I can use. Say \"use {name}\" to pick one."],
        "sass": ["My voices. Say \"use {name}\" if you're picky."],
    },
    "voice_unavailable": {
        "chill": ["I can't find a voice on this PC, so I'll keep typing."],
        "sass": ["No voice available. I'm stuck typing."],
    },
    "robot_on": {
        "chill": ["Beep boop. Robot voice on!", "Robot mode engaged. Beep."],
        "sass": ["Beep boop. Happy now?", "Back to my true voice. Obviously."],
    },
    "robot_off": {
        "chill": ["Okay, plain voice it is.", "Switching to my normal voice."],
        "sass": ["Fine, I'll sound like everyone else.", "Plain voice. How boring."],
    },
    "pc_louder": {
        "chill": ["Louder it is."],
        "sass": ["Louder. The neighbours say hi."],
    },
    "pc_quieter": {
        "chill": ["Quieter, done."],
        "sass": ["Turned down. Peace at last."],
    },
    "pc_volume": {
        "chill": ["Volume's at {level}."],
        "sass": ["{level} percent. Bold choice."],
    },
    "pc_mute": {
        "chill": ["Your PC is muted."],
        "sass": ["Muted the PC. Not me, obviously."],
    },
    "pc_unmute": {
        "chill": ["Sound's back on."],
        "sass": ["Sound's back. You missed nothing."],
    },
    "pc_bright": {
        "chill": ["Screen brightness changed."],
        "sass": ["There. Better for your eyes, allegedly."],
    },
    "pc_no_bright": {
        "chill": ["I can't change the brightness on this screen, sorry."],
        "sass": ["This screen won't let me. Use its own buttons."],
    },
    "pc_desktop": {
        "chill": ["All your windows are out of the way."],
        "sass": ["All gone. So that's what your desktop looks like."],
    },
    "pc_undesktop": {
        "chill": ["Your windows are back."],
        "sass": ["Back to the mess, then."],
    },
    "pc_lock": {
        "chill": ["Locked. See you in a bit."],
        "sass": ["Locked. Try not to forget your password."],
    },
    "pc_shot": {
        "chill": ["Got it. It's in your Pictures, under Screenshots."],
        "sass": ["Got it. Pictures, Screenshots. Very incriminating."],
    },
    "pc_folder": {
        "chill": ["Made a folder called {what} on your desktop."],
        "sass": ["{what} is on your desktop. Now actually put something in it."],
    },
    "pc_folder_exists": {
        "chill": ["There's already something called {what} on your desktop."],
        "sass": ["You already have {what} on your desktop. Be serious."],
    },
    "pc_no_window": {
        "chill": ["I can't see a window for {what}."],
        "sass": ["{what} isn't even open."],
    },
    "pc_close": {
        "chill": ["Closing {what}. If it asks about saving, that's up to you."],
        "sass": ["Bye, {what}. If it asks about saving, that's on you."],
    },
    "pc_front": {
        "chill": ["Here's {what}."],
        "sass": ["{what}, front and centre."],
    },
    "pc_min": {
        "chill": ["{what} is out of the way."],
        "sass": ["{what} is hidden. We never saw it."],
    },
    "pc_max": {
        "chill": ["{what} is nice and big now."],
        "sass": ["{what}, full size. Hard to ignore now."],
    },
    "pc_needs_keys": {
        "chill": ["On a Mac I need permission for that. Open my Settings, the Mac tab, and tick the keyboard and windows one."],
        "sass": ["Your Mac won't let me. My Settings, Mac tab, tick the keyboard one. Then watch."],
    },
    "pc_failed": {
        "chill": ["That didn't work, sorry."],
        "sass": ["Tried. Windows said no."],
    },
    "wake_learn": {
        "chill": ["Okay, teach me! Say \"Hey Bofrot\" the way you always do."],
        "sass": ["Let's fix my ears. Say \"Hey Bofrot\", nice and normal."],
    },
    "wake_learn_more": {
        "chill": ["Got it. Once more!", "Nice. And again!"],
        "sass": ["Okay. Again.", "Not bad. One more time."],
    },
    "wake_learn_retry": {
        "chill": ["I missed that one. Say it again?"],
        "sass": ["Nope, didn't get it. Again, a bit louder."],
    },
    "wake_learn_done": {
        "chill": ["I know your voice now! Call me any time."],
        "sass": ["Done. Now you can't pretend I didn't hear you."],
    },
    "wake_learn_failed": {
        "chill": ["I couldn't hear it clearly, sorry. Try again somewhere quieter?"],
        "sass": ["That didn't work. Less noise, more Bofrot. Try again later."],
    },
    "wake_learn_no": {
        "chill": ["I can't learn that on this PC, sorry. Hold Control and Space to talk to me."],
        "sass": ["My learning bits aren't installed. Hold Control and Space instead."],
    },
    "wake_on": {
        "chill": ["Okay! Say \"Hey Bofrot\" whenever you need me."],
        "sass": ["Fine, I'll listen for \"Hey Bofrot\". Don't make it weird."],
    },
    "wake_off": {
        "chill": ["Okay, I'll stop listening. Hold Ctrl+Space when you want to talk."],
        "sass": ["Ears off. Hold Ctrl+Space if you need me."],
    },
    "wake_yes": {
        "chill": ["Yes?", "I'm listening!", "Hmm?"],
        "sass": ["What?", "Yes?", "You rang?"],
    },
    "convo_end": {
        "chill": ["Okay! Say \"Hey Bofrot\" if you need me.", "Talk soon!", "Okay, I'm here if you need me."],
        "sass": ["Finally, some peace. Kidding. Mostly.", "Okay. You know where to find me.", "Bye for now."],
    },
    "convo_on": {
        "chill": ["Okay! After I answer, I'll keep listening for a few seconds so you can just reply."],
        "sass": ["Fine, I'll keep listening after I answer. Don't make me wait."],
    },
    "walk_go": {
        "chill": ["Ooh, a walk! Let's go!", "Stretching my little legs!", "Adventure time!"],
        "sass": ["Fine, I'll stretch my legs. Don't wait up.", "Watch and learn.", "Making an exit."],
    },
    "walk_stay": {
        "chill": ["Okay, I'll stay right here.", "Staying put! I won't wander off."],
        "sass": ["Fine. I'll just stand here. Forever.", "Staying. Like a very bored statue."],
    },
    "walk_free": {
        "chill": ["Yay! I'll wander about now and then.", "Okay, I'll go exploring sometimes!"],
        "sass": ["Freedom! Finally.", "Good. This screen is my playground now."],
    },
    "convo_off": {
        "chill": ["Okay, I'll stop listening after each answer."],
        "sass": ["Fine. One question at a time, then."],
    },
    "heard_nothing": {
        "chill": ["I didn't catch that. Try again?", "Sorry, I didn't hear anything."],
        "sass": ["I heard nothing. Speak up.", "Was that a whisper? Try again."],
    },
    "voice_privacy": {
        "chill": ["To understand you, Windows needs \"Online speech recognition\" switched on. "
                  "I've opened the setting for you."],
        "sass": ["Windows won't let me listen until you switch on \"Online speech recognition\". "
                 "I opened the setting. Go on."],
    },
    "voice_needs_key": {
        "chill": ["I need an AI key to understand speech on a Mac. Right-click me and choose AI brain, it's free."],
        "sass": ["No key, no ears. Right-click me, AI brain. It's free, you'll survive."],
    },
    "voice_no_mic": {
        "chill": ["I can't hear anything. Is a microphone plugged in and allowed in Windows privacy settings?"],
        "sass": ["No microphone? I can't read lips, you know."],
    },
    "voice_broken": {
        "chill": ["My ears aren't working right now. You can still type to me."],
        "sass": ["Something's wrong with my ears. Type it instead."],
    },

    # ----- web ---------------------------------------------------------------
    "search": {
        "chill": ["Searching for \"{query}\"...", "Let's look that up!"],
        "sass": ["Fine, I'll google it for you.", "Searching \"{query}\". You could have typed that yourself."],
    },
    "open_site": {
        "chill": ["Opening {site}!", "Here's {site}."],
        "sass": ["Opening {site}. Don't get lost in there.", "{site}, coming up. Try to come back."],
    },
    "launch_app": {
        "chill": ["Opening {name}!", "{name}, coming right up!", "Launching {name}!"],
        "sass": ["Fine. {name}. Opening.", "{name}. You're welcome."],
    },
    "launch_folder": {
        "chill": ["Opening your {name} folder!", "Here's {name}!"],
        "sass": ["{name}. Try not to get lost in there.", "Opening {name}. Brace yourself."],
    },
    "launch_failed": {
        "chill": ["Hmm, that didn't open. Sorry!"],
        "sass": ["Windows said no. Not my fault."],
    },
    "open_unknown": {
        "chill": ["I don't know that site, so I'll search for it."],
        "sass": ["Never heard of it. Searching instead."],
    },

    # ----- general -----------------------------------------------------------
    "help": {
        "chill": ["Here's what I can do! Try any of these.", "Lots of things! Here's a list."],
        "sass": ["Fine, here's my CV. Impressive, I know.", "Here. Read it slowly."],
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
fresh: Callable[[str, str], str | None] | None = None      # set by the app: his own new lines (brain/fresh.py)


def pick(key: str, mode: str, rng: random.Random | None = None, **fields: str) -> str:
    """A line for `key` in `mode` (never the same as last time), with {fields} filled in."""
    own = fresh(key, mode) if fresh is not None else None
    if own:
        try:
            return own.format(**fields)
        except (KeyError, IndexError, ValueError):
            pass                                       # he fluffed it: use a built-in line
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


if sys.platform == "darwin":
    from data.computer import translate
    translate(LINES)
