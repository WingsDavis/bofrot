# Bofrot — v2 ideas

Extra features for **after v1 is finished**. Don't build any of these until I pick them. When I do, add each one as its own stage and commit after each.

Difficulty: 🟢 easy · 🟡 medium · 🔴 hard

---

## ⭐ Top picks (build these first)
- 🟡 **Perches on windows:** sits on the title bar of the active window and falls off when it moves, closes or minimises.
- 🟢 **Feed him a bofrot:** drag a bofrot (the snack) onto him. Hunger meter; he gets grumpy if neglected.
- 🟡 **Nightly diary:** at night he writes a funny summary of the day ("You opened Chrome 47 times. Worrying."). Saved as a journal.
- 🟢 **Chaos mode:** an optional toggle for random silly behaviour (see the Chaos section).
- 🟡 **Window awareness:** reacts to the active app (VS Code, YouTube, PDFs, games).
- 🟢 **Time-of-day behaviour:** morning greeting, lunch reminder, "It's 2am. Go to sleep."
- 🟢 **Unplugged mode:** charger unplugged → he yells "Power's out!" and switches to power saving.
- 🟡 **Streaks and unlockables:** Pomodoro/task streaks level him up and unlock new things. (What they unlock is still to decide; accessories were removed from v1.)

---

## Personality and fun
- 🟡 Weather mood: sweating when it's hot, shivering when it's cold (needs a weather API)
- 🟡 Mini games: catch Bofrot (he runs from your cursor), rock-paper-scissors, typing race
- 🟡 Throw him: drag and fling him, and he bounces off screen edges with physics
- 🔴 Bofrot friends: a second Bofrot (another colour) visits sometimes and they chat
- 🟢 Dreams: thought bubble while he sleeps shows what he's dreaming about
- 🟢 Birthday: knows your birthday and throws an on-screen party
- 🟡 Ages over time: unlocks "veteran" animations after 30 days

## Living on the desktop
- 🟡 Hides and peeks out from behind window edges
- 🟡 Climbs screen edges, or hangs from the top of the screen by one arm
- 🟡 Grabs your cursor, drags it a bit, lets go and laughs
- 🟢 Leaves sticky notes when you return from being away ("You left me for 3 hours")
- 🟡 Desktop cleaner: offers to sort messy desktop files into folders (always ask before moving anything)
- 🟢 Waves goodbye when you empty the Recycle Bin

## Reacts to your PC
- 🟢 Carries a little box during big downloads
- 🟢 Wi-Fi drops → antenna droops, he searches for signal
- 🟢 Low disk space → he looks stuffed
- 🟢 Charger plugged in → relieved, fills up like a battery bar
- 🟢 USB inserted → "Ooh, what's this?"
- 🟢 Very loud volume → covers his ears
- 🟢 Laptop wakes from sleep → good-morning stretch

## Productivity and smart features
- 🟡 Clipboard helper: offers to summarise, translate or save copied text
- 🔴 Screenshot buddy: "what's on my screen?", and the AI explains errors it sees
- 🟢 Music control (play/pause/next) and he dances while music plays
- 🟢 Morning briefing: reads out tasks, reminders and countdowns
- 🟡 Focus guard: during Pomodoro, blocks distracting sites/apps and shakes his head
- 🟢 Quick launcher: "open VS Code", "open Downloads"
- 🟡 Study helper: quizzes you from your notes as flashcards
- 🟢 Git nag: reminds you if you haven't committed in 2 hours
- 🟡 Meeting mode: detects Zoom/Teams/Meet and goes quiet ("shh" pose)
- 🟡 Weekly focus score report, roasted in sass mode
- 🟢 Read-aloud: reads highlighted text
- 🟡 Translator: "translate this to French"
- 🔴 Email peek: "You have 3 new emails" and holds up an envelope (needs Gmail/Outlook auth)
- 🔴 Calendar awareness: "Your class starts in 10 minutes. Move!"
- 🟡 Code buddy: spots Python errors and offers to explain them
- 🟢 Habit tracker: gym, reading, prayer times, anything

## Chaos mode (optional toggle)
- 🟢 Randomly dances to nothing
- 🟢 Falls asleep mid-sentence
- 🟢 Shows a fake error popup, then "Just kidding"
- 🔴 "Steals" a desktop icon visually and runs off, then puts it back (visual only, never move real files)
- 🟡 Hide and seek: hides somewhere on screen and you have to find him
- 🟢 Sneezes and shakes

## Social and multiplayer
- 🟢 Export his expressions as WhatsApp stickers
- 🟡 Skin editor: body colour, antenna colour
- 🔴 Pass the Bofrot: send him to "visit" a friend's PC
- 🔴 LAN party: Bofrots on the same Wi-Fi wave at each other
- 🔴 Battle mode: two Bofrots race or play rock-paper-scissors

---

## Rules for v2
- Never delete, move or change real files without asking me first.
- Anything that reads windows, the clipboard or the screen must be toggleable in settings and off by default, except window awareness.
- Keep idle CPU low. New watchers (window, clipboard, network) should poll gently or use OS events.
