# Bofrot

A small robot that lives on your desktop: animated, chatty, helpful, and a bit of a thief. For Windows and Mac.

![Bofrot: idle, waving, happy, smug, asleep and dizzy](docs/bofrot.png)

Free and open source under the [MIT licence](LICENSE). It's a work in progress; see the
status below.

Bofrot is built from the reference artwork. Standing still he
plays an AI-animated idle clip (breathing, antenna sway) with his eyes and mouth drawn in
code on the moving visor, and he waves with a second clip. He sits on top of your windows
in a transparent frameless window and is alive: he blinks, follows your cursor with his
eyes, squashes, stretches and hops, and he walks and plays along the bottom of the screen.
Everything is adjustable in a Settings window.
He has 17 expressions. Nine are poses straight from the sticker sheet (waving, excited,
smug, sitting, sleeping, angry, surprised, confused, celebrating); the rest use the puppet
with code-drawn faces. Effects: Zzz, stars, "!", "?", hearts, anger mark, steam, sound
waves, dizzy stars, sweat.
You can drag him around, he remembers where you left him, and he has a tray icon and
right-click menu. You can chat with him: he answers in a comic speech bubble, typing it
out while he talks. He is also useful: a calculator, reminders, notes, a to-do list,
countdowns, web search and site shortcuts, all saved between runs. He runs Pomodoro focus
sessions with a little timer beside him, and nudges you to drink water and stretch.
He talks out loud and you can talk to him: hold Ctrl+Space, click the mic in the chat box,
or say "Hey Bofrot". With an AI key he can chat about anything.

## Download

Get him from the [releases page](https://github.com/ramzyq/bofrot/releases/latest). You don't need Python.

- **Windows 10 or 11:** `Bofrot-Setup.exe`. Windows may say "Windows protected your PC", because the
  app isn't signed with a paid certificate. Click **More info**, then **Run anyway**.
- **Mac with an Apple chip (M1 or newer):** `Bofrot-Mac-AppleSilicon.dmg`
- **Mac with an Intel chip:** `Bofrot-Mac-Intel.dmg`

On a Mac, drag him into Applications and open him. macOS will say it can't check him, for the same
reason. Click **Done**, then go to System Settings > Privacy & Security and click **Open Anyway**.

The microphone stays off until you switch it on. He chats using Bofrot's free shared AI brain,
with nothing to set up. Developers (or anyone who talks to him a lot) can use their own free
Groq or Gemini key instead: right-click him and choose **AI brain...**.

**On a Mac:** hold Control+Option+Space to talk. He notices calls (macOS 14.4 or newer), dances
to Spotify or Apple Music once you've let him control it, and changes the brightness of built-in
screens. Two things need a permission you can switch on in **Settings > Mac**: "read this" copying
what you've highlighted and maximising other apps (Accessibility), and seeing window titles
(Screen Recording; he never records the screen). The Mac version is new: please report anything odd.

The rest of this page is written for Windows and for running him from the code.

## Requirements

- Windows 10 or 11
- Python 3.11 or newer
- About 430 MB of free disk space for the dependencies (PySide6-Essentials, pyttsx3, WinRT speech)
- A microphone, if you want to talk to him
- Only for the clip tools in `tools/`: ffmpeg

## Setup

```powershell
git clone https://github.com/ramzyq/bofrot.git
cd bofrot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```powershell
python main.py
```

Use `pythonw main.py` to run without a console window.

## Using him

- **Click** him: he squishes, looks surprised and says something about it.
- **Double-click** him, or press **Ctrl+Shift+B** anywhere, to open the chat box. Type and
  press Enter; the box stays open so you can keep chatting. Esc or clicking elsewhere
  closes it, Up/Down recall what you typed. Click a speech bubble to skip the typing or
  close it; otherwise it hides itself after a few seconds.
- **Drag** him with the left mouse button: he leans against the motion and his antenna
  swings, then he thumps down when dropped. He remembers where you dropped him.
- **Right-click** him for the menu: hide, hop, chill/sass mode, settings, quit.
- **Settings** (right-click > Settings…): size, personality, sounds, start with Windows,
  water/stretch intervals, voice, and the AI brain. Changes apply at once.
- **Right-click > Try an expression** previews each expression for a few seconds:
  neutral, happy, excited, smug, chill, talking, listening, sleeping, angry, surprised,
  confused, love, celebrating, dizzy, thinking, sad, tired.
- His **eyes follow your cursor** anywhere on screen. Leave the mouse still for a few
  seconds and he looks back at you.
- **Tray icon:** left-click shows or hides him; right-click opens the same menu.
- Only one Bofrot runs at a time.

### Things to say

| Try | He... |
|---|---|
| `hi`, `hello`, `good morning` | greets you (by name once he knows it) |
| `my name is Ama`, `call me Kofi` | remembers your name (saved), `what's my name` |
| `what time is it`, `what's the date`, `what day is it` | tells you |
| `tell me a joke`, `fun fact` | jokes and facts |
| `flip a coin`, `roll a dice`, `roll two dice`, `roll 2d20` | flips and rolls |
| `sass mode`, `chill mode`, `be nice`, `be mean`, `switch mode`, `what mode are you in` | switches personality |
| `roast me`, `motivate me`, `cheer me up` | roasts (sass) or pep talks |
| `I'm tired / sad / stressed / bored / happy` | reacts and encourages you |
| `you're cute`, `good job`, `I love you`, `shut up`, `lol`, `sorry`, `ok` | reacts in character |
| `who made you`, `are you real`, `how are you` | small talk |
| `help` | holds up a card listing what he can do |
| `bye` | waves goodbye and quits |

### Voice

He reads every bubble out loud while it types, in a small, high, friendly robot voice:
a Windows voice (through pyttsx3) that's spoken slower, sped back up and given a soft
toy-like ring. Switch it to the plain Windows voice in Settings > Voice or by saying "use
your normal voice". His mouth keeps moving exactly as long as he's speaking. A new line cuts off the old
one; clicking the bubble stops him.

**Talking to him:**
- **Hold Ctrl+Space** anywhere, speak, and let go. Or just **tap** it and speak: he
  stops listening after your sentence (tap again to finish sooner). It goes through the
  same commands as typing.
- **Click the mic** in the chat box: he listens until you pause.
- **"Hey Bofrot"** (on by default; switch it off in the right-click menu under Voice, or say
  "stop listening"). Say it all in one breath ("Hey Bofrot, what time is it?"), or just his
  name: he says "Yes?" and listens. Say it while he's talking to interrupt him.
- **Does he miss his name?** Say or type "learn my voice" (or use the button in Settings >
  Voice) and say "Hey Bofrot" three times, so he learns how you say it.
- **Conversation mode** (on by default): after he answers something you said, he keeps
  listening for about nine seconds, so you can just reply without "Hey Bofrot" or a key. If
  you asked him to do something, he listens again once he's done. Go
  quiet, click him or start typing and the conversation ends. Say "bye", "that's all" or
  "never mind" to end it out loud; that doesn't close him (say "quit" for that).
- While listening he shows the listening pose, with a glowing antenna and sound waves.
- **Voice first:** what he shows in his bubble he also says, with the words appearing as he
  speaks. If you're talking, he waits his turn. He only stays silent when he's muted, when
  you're on a call, or for a translation into a language his voice can't read.

**How he hears you:** with a Groq key (the same one as the AI brain), he records the mic
himself and sends just what you said to Groq's Whisper speech-to-text. It's fast and
accurate, and no recording is saved (what he understood is noted in `voice.log` on your PC).
Without a key
he uses Windows' speech recognition, which needs **Settings > Privacy & security >
Speech > Online speech recognition** switched on (that sends your speech to Microsoft).
While the wake word is on, the mic stays open and a small speech model on your PC
(sherpa-onnx, in `assets/wake/`) listens for his name. It keeps only the last two seconds, in
memory. Nothing is sent until he thinks he heard his name; then, with a key, those two seconds
and what you say next go to Groq. Switch the wake word off and the mic closes.

| Try | He... |
|---|---|
| `mute`, `be quiet`, `voice off` / `voice on`, `unmute` | stops or starts talking out loud |
| `stop` | stops the current sentence |
| `talk faster`, `slow down` | changes his speed |
| `change your voice`, `use Zira`, `what voices do you have` | switches between the Windows voices installed |
| `listen for hey Bofrot`, `stop listening` | turns the wake word on or off |
| `learn my voice` | learns how you say "Hey Bofrot" |
| `conversation mode off`, `keep listening` | turns conversation mode off or on |
| `use your normal voice`, `robot voice on` | switches the cute robot voice off or on |

The right-click menu has a **Voice** submenu with the same options. More voices can be
added in Windows under Settings > Time & language > Speech.

### AI brain

His built-in commands answer instantly and work offline. Anything they don't cover goes to
an AI model. So does anything starting with "ask", e.g. "ask what
the tallest mountain is".

Chit-chat goes to the AI too, so you get a real answer instead of a canned
line: jokes and facts ("tell me something deep"), "how are you", how you're feeling,
pep talks, roasts, and compliments or insults (which still move his mood). If the AI
can't be reached, he answers with his own line instead. Quick reactions like "thanks",
"lol" and "ok", and all the real commands (reminders, timers, maths...), stay built in.

**Which brain:** right-click him and choose **AI brain…**.

- **Bofrot's free brain** (the default): nothing to set up. Requests go through Bofrot's own
  small server (`server/` in this repo), which passes them to Groq (or Gemini as a backup) and
  stores nothing you say. Each install sends a random ID so the server can count a daily
  allowance; when it's used up he says so and it resets the next day.
- **My own key**, for developers: pick Groq or Google Gemini, click **Get a free key...**, paste
  it and click **Save**. He checks it before saving it, and then talks to that provider
  directly with no shared limit. With a Gemini key, speech still goes through the free brain
  (Gemini doesn't do speech-to-text in the same way).

- He replies as himself, in 1 to 3 short sentences. The AI also picks his mood and his moves
  for each reply, so his face and body match what he says.
- While he waits for the AI he shows thinking dots on his visor.
- He remembers the last few exchanges (commands included), so follow-up questions make
  sense. After 30 minutes of quiet he starts fresh. The conversation isn't saved to disk;
  only facts he decides to remember about you are (see below).
- Groq retires models often, so he asks Groq which models your key can use and picks the
  best one (currently `openai/gpt-oss-120b`).
- **Offline, no key, a rejected key, too many requests, or the free allowance used up:** he says so in his own words and
  keeps working with his built-in commands.

**A mini Jarvis:** with a key you don't have to know his commands. Say what you want in your
own words and he works out which of his commands to run, runs up to three at a time, reads
the results and carries on from there: "I keep forgetting to eat, sort that out in half an
hour", "put some music on and open my downloads", "what's on my plate today?". He only
deletes, clears or cancels things (or closes himself) if your own words ask for it.

**Who he is:** his personality isn't a preset.

- Tell him how to be, in any words: "be a dramatic little butler from now on". Or type it in
  **Settings > AI brain**. "Be yourself" undoes it.
- Underneath, every Bofrot starts with his own mix of mischief, energy, curiosity, warmth,
  cheek and courage. How you treat him nudges it: compliments make him warmer, insults make
  him cheekier, throwing him around makes him braver.
- He remembers lasting things you tell him (up to 60) and brings them up when they fit.
  "What do you know about me?" shows the list; "forget that..." or "forget everything about
  me" removes things. He won't store passwords or card numbers.

**A mind of his own** (switch it off in **Settings > AI brain**):

- He writes new versions of his own built-in lines in the background, so he stops repeating
  himself and sounds like whoever you've asked him to be. Times, names and numbers are still
  filled in on your PC.
- Every so often something occurs to him and he says it, or just goes and does something.
- This uses at most 60 small requests a day, and none while you're away.

**What goes to the AI provider:** what you say to him, his personality, what he remembers
about you, and the results of commands he runs for you (so your task list, if you ask about
it). His own thoughts also include the time, his mood and how many tasks you have open. What
kind of app you're in is only included if you tick that box; window titles never are.

**Your key** is encrypted with Windows' data protection (DPAPI) before it goes in
`settings.json`, so it only decrypts under your Windows account on this PC. It is never
hard-coded, printed or logged, and it's only sent to the provider. Remove it from the same
window.

### Getting things done

| Try | He... |
|---|---|
| `what's 45 * 12`, `15% of 200`, `square root of 81`, `2^10`, `50 + 10%` | works it out (a safe parser, never `eval`) |
| `remind me in 20 minutes to drink water` | sets a reminder |
| `remind me to call my mum at 5pm`, `remind me tomorrow at 9am about the meeting` | times and dates work before or after the task |
| `show reminders`, `cancel reminder 2`, `cancel all reminders` | lists or cancels them |
| `note: buy charger`, `take a note ...`, `show notes`, `delete note 1` | keeps notes |
| `add task finish report`, `add milk to my list`, `show tasks` | keeps a to-do list and holds it up on a card |
| `done 2`, `done finish report`, `remove task 1`, `clear done` | ticks things off (he celebrates) |
| `countdown to my exam on Jan 20`, `my birthday is on 20 March` | saves a countdown |
| `how many days until my exam`, `how long until christmas`, `show countdowns`, `delete countdown exam` | counts down (Christmas, New Year, Valentine's and Halloween are built in) |
| `search cute robots`, `google X`, `look up X`, `youtube lofi`, `play X on youtube` | searches in your browser |
| `open vs code`, `open chrome`, `open word`, ... | opens an installed app (found from your Start menu) |
| `play some music`, `pause the music`, `next song`, `previous song` | controls whatever's playing (Spotify, a browser, any app in Windows' media controls) |
| `what's this song?` | tells you the title and artist |
| `track gym`, `track reading`, `new habit: prayer` | starts tracking a habit |
| `I went to the gym`, `I read today`, `gym done`, `I didn't do reading` | ticks (or unticks) today, with streaks |
| `show my habits`, `stop tracking gym` | the last 7 days as stars; stops tracking one. In the evening he reminds you about habits you've been keeping up |
| `focus score`, `how did I do this week?` | your focus week: time, sessions, days, best day, the change from the week before and a score out of 100 (cheered in chill mode, roasted in sass mode). Also on Mondays if you use focus sessions |
| `brief me`, `what's on today?` | today's reminders, tasks, countdowns coming up, the weather (also said after good morning; toggle in Settings) |
| `open downloads / documents / desktop / pictures / recycle bin` | opens the folder |
| `open my essay` | opens a folder, document or shortcut that's on your desktop (never a bare program or script) |
| `close chrome`, `close this window`, `minimise word`, `switch to spotify` | handles your windows (an app with unsaved work still asks you) |
| `minimise everything`, `bring my windows back` | clears the screen and puts it back |
| `turn it up`, `volume 40`, `mute the pc`, `brightness 60` | sound and screen |
| `take a screenshot`, `lock my pc` | saves it in Pictures > Screenshots, or locks the screen |
| `make a folder called Exam notes`, `set a timer for 10 minutes` | does just that |
| `open calculator / notepad / task manager / settings / terminal` | opens the Windows tool |
| `open youtube / github / gmail / maps / spotify / ...`, `open example.com` | opens the site |

**When a reminder goes off** he gets bigger, dings (the Windows notification sound),
bounces, and his bubble stays up until you click it (or talk to him). Reminders that came
due while he was closed pop up when he starts again.

### Focus (Pomodoro)

| Try | He... |
|---|---|
| `start pomodoro`, `let's focus` | starts 25 minutes of focus |
| `start a 50 minute pomodoro`, `focus for 15 minutes` | uses your length instead |
| `pause`, `resume` (or click the timer) | pauses and resumes |
| `how long left`, `when is my break` | tells you the time left |
| `skip break`, `stop pomodoro` | skips the break or stops the timer |
| `how many pomodoros today` | counts today's sessions and your all-time total |

25 minutes of focus, then a 5-minute break; after 4 sessions, a 15-minute long break, and
then the timer stops. A small timer with a progress ring floats under his feet, or beside
him when he stands on the taskbar. During focus he sits quietly. If you poke him he answers
but stays seated, and nudges wait for the break. When a session ends he dings and
celebrates, with a cheer in chill mode or a roast in sass mode, and he calls you back when
the break is over. A running timer survives a restart.

**Focus guard** (v2): drift off to YouTube, Instagram, Reddit, a game and so on during a focus
session, and after about 10 seconds he shakes his head and nags, a bit harder each time, then
welcomes you back. He never closes or blocks anything. Say `allow youtube during focus` or
`whatsapp is distracting` to change what counts, and `focus guard off` to stop it. It uses the same
window name and title as window awareness, so it only works while that's on.

### Highlighted text

Highlight text in any app, then tell him (or right-click him > **Highlighted text**):

| Try | He... |
|---|---|
| `read this` | reads it out loud; say `stop` or click his bubble to stop him |
| `translate this to French`, `translate good morning to Spanish` | translates it (`always translate to French` sets the default) |
| `summarise this` | gives you the short version |
| `explain this`, `explain this error` | puts it in plain words |
| `save this`, `show my clips` | keeps it in `Saved clips.txt` |

With nothing highlighted, he uses what you last copied. He copies with Ctrl+Insert and then puts
your clipboard back. Translating, summarising and explaining need an AI key and send that text to
your AI provider. Common Python errors are explained without one.

Two helpers watch what you copy, so both are **off until you switch them on** (**Settings >
Helpers**, or say so):

- **Clipboard helper** (`clipboard helper on`): copy a long text and he holds out buttons to
  summarise, translate, read or save it.
- **Code buddy** (`code buddy on`): copy a Python error and he offers to explain it.

Nothing is sent to the AI until you click. Passwords and keys he recognises are left alone, and your
Windows user name is taken out of file paths in errors before they're sent.

### Nudges

Every hour he reminds you to drink water, and every hour (half an hour later) to stretch.

| Try | He... |
|---|---|
| `water every 45 minutes`, `remind me to stretch every 2 hours` | changes the interval (5 minutes to 10 hours) |
| `water off`, `turn off stretch reminders`, `stretch reminders on` | turns one kind off or on |
| `stop nudging me`, `nudges on` | turns them all off or on |
| `show nudges` | shows the current intervals |

Nudges wait while you're away from the PC (no mouse or keyboard for 5 minutes), while he's
talking, and during focus sessions. The intervals are saved in `settings.json`.

**Commit your work** (v2): if you've been changing files in a git repo in the last half hour
but haven't committed for 2 hours, he nudges you. He finds repos in the usual places (Desktop,
Documents, `source\repos`, `projects`...) and only reads them (`git status` and `git log`,
every 10 minutes, in the background). Toggle "Git nag" in Settings.

**Meeting mode** (v2): when another app is using your microphone for a while (Zoom, Teams,
Meet in a browser, Discord...) he puts a finger to his lips ("shh...") and goes quiet until
the call ends: nothing out loud, no nudges (they wait), no wandering, no chaos, and "hey
Bofrot" is ignored. Typed questions still get a (silent) answer. Afterwards he asks how it
went. He reads which apps are using the mic the same way Windows' privacy settings do; his
own listening doesn't count. Toggle "Meeting mode" in Settings.

Lists like tasks, notes, reminders and countdowns appear on a small card beside him. It
hides itself after a few seconds; click it to close it sooner.

You can start with his name too: "hey Bofrot, what time is it?"

### Your PC's health

Ask **"how's my PC?"** (or "system stats", "check my laptop") and he reads out the CPU,
memory and battery, and shows them as three tiny bars on his visor: **C**PU, **R**AM and
**B**attery. Green is fine, orange is getting busy and red is worrying. You can also ask
about one thing: "battery", "how much battery do I have", "CPU usage", "how much memory".

He keeps an eye on things by himself too:
- **Battery under 20% and not charging:** he looks tired (droopy eyes, a sweat drop), dings
  and asks you to plug in. He stays tired until you do.
- **Under 10%:** dramatic panic. Wide eyes, "!!", wobbling and frantic hops, and a louder
  warning.
- **Plugged back in:** he thanks you and perks up.
- **CPU above 85% for a minute:** he fans himself and sweats until it calms down. He
  mentions it at most once every 30 minutes, and not during a focus session.

The readings come straight from Windows with no extra packages, once every 5 seconds.

### Moods and his own little life

Bofrot has a mood, from grumpy to over the moon. It goes up when you pat him (a click),
chat, compliment him, tick off tasks and finish Pomodoros. It goes down when you insult
him, poke him over and over, fling him around, or ignore him for a long time while you're
at the PC. Time away from the PC doesn't count as ignoring him. Left alone, his mood
drifts back to content. It's saved between runs.

His mood changes:
- **His resting face:** a little smile when he's great, droopy eyes when he's low, a frown
  when he's grumpy.
- **How bouncy he is:** hops and squishes get bigger when he's happy and smaller when he's
  grumpy.
- **His random lines:** every 20 to 40 minutes while you're at the PC he says something to
  match his mood.
- **His idle antics:** a happy Bofrot fidgets more and picks the fun ones.

**He makes it up:** most of what he does isn't a finished animation. He strings together
small moves (lean, crouch, glance, spin, sneak, double take...) with his own timing, size
and order, to suit his temperament and mood, so he practically never does the same thing
twice. Most walks are improvised too: he changes his mind, dashes, hops, walks backwards. He
moves while he talks, and sometimes answers a click with a gesture instead of words.

**Little pranks:** now and then he sneaks up on your mouse pointer (he freezes when you move
it), knocks on the inside of the screen, fakes a nap, has a staring contest with you, or "steals"
something off your desktop and runs off with it on his head (click him to catch him).

**Your desktop icons:** he knows where your icons and folders are.

- **Stealing:** he takes an icon for real: it's gone from its place while he carries it on his
  head, then he puts it down somewhere new and brings it back a few minutes later. Say "steal
  something", or name one: "steal my Essay folder". Only the icon's position changes, never the
  file. It needs "Auto arrange icons" switched off (right-click the desktop > View).
- **Hiding:** in hide and seek he hides behind a real icon or folder, peeking over the top
  ("hide behind my folders").
- **Useful too:** "where's the essay folder?", "move the Chrome icon to the top right", "put my
  icons back".
- He only changes where an icon sits, like dragging it with the mouse. Files and folders are
  never opened, renamed, moved or deleted. If he's closed halfway through, he puts things back
  when he quits or next starts. Icon names stay on your PC.
- Windows has to let icons move: right-click the desktop > **View** and untick **Auto arrange
  icons**. With it on he only pretends. You can also switch moving off in **Settings > General**.

The pranks have their own switch there too. Chaos mode is the louder version.

**Set pieces:** the rest of the time, when nothing else is going on, he does one of:
looking around, stretching, waving, juggling sparks, sneezing, chasing a fly, or tapping
his visor until it reboots.

**Sleep:** after 10 minutes with no mouse or keyboard, he lies down and snoozes (Zzz) at a
low frame rate. He wakes up startled when you come back, or when you click him. A reminder,
the wake word or the chat box wakes him quietly. He stays awake during a focus session.

**Sulking:** ignore him for about 45 minutes while you're using the PC (less if he's
already low) and he sits down with his back half-turned under a little storm cloud. Click
him, chat to him or drag him and he forgives you.

**Pokes:** a few clicks are pats. Lots of clicks in a row make him annoyed, then angry.

**Dizzy:** drag him around fast and he's dizzy (spiral eyes, circling stars) for a moment
after you drop him.

**Hover:** leave the mouse over him for a second and he waves.

### Walking and playing

Every so often he gets up and plays along the floor (the bottom of the screen, above the
taskbar, or wherever you've put him). The happier he is, the more often and the more
playful:

- **Stroll** somewhere, then turn back to face you.
- **Explore** the edge of the screen: he walks over, peeks around, and comes back.
- **Hop** along in a few bounces.
- **Trip** over nothing, see stars for a second, shake it off and carry on.
- **Say hi:** walks over to under your mouse pointer and waves.
- **Zoomies** (very happy only): runs to one side and back, then celebrates.
- **Moonwalk:** glides backwards, looking very pleased with himself.

He stops the moment he's needed: a click, a drag, talking or typing to him, a reminder,
or a focus session. He never walks while you're focusing or while he's
asleep or sulking.

| Try | He... |
|---|---|
| `go for a walk`, `play around`, `zoomies` | goes off to play right now |
| `stay`, `stay put`, `stop walking` | stays where he is (turns walking off) |
| `you can walk around again` | turns walking back on |

Or untick **Settings > General > Walking**.

### Time of day

- **Morning:** the first time you're at the PC each morning (5 am to noon) he says good
  morning and has a big stretch.
- **Lunch:** between 12:30 and 2:30 pm he reminds you to go and eat.
- **Late:** after 11 pm he suggests wrapping up; from 1 am he tells you the time and to go
  to sleep (at most every 45 minutes, three times a night).

Each one happens once (and survives a restart), only while you're at the PC, never during
a focus session. Switch it off in **Settings > General > Time of day**.

### Unplugged mode

Pull the charger out and he jumps and yells "Power's out!", then saves power while you're
on battery: fewer frames per second, no wandering off on walks, and fewer idle antics.
Plug it back in and he's relieved and back to normal. Switch it off in **Settings >
General > Unplugged**. (The low and critical battery warnings work as before.)

### Chaos mode

Off by default. Switch it on in **Settings > General > Chaos** or say "chaos mode on",
and every few minutes he does something silly:

- **Dances** to music only he can hear.
- **Falls asleep mid-sentence**, then wakes up confused.
- Pops up a **fake "Bofrot.exe has stopped working" box**... then "Just kidding!" (It's his
  own little window; it closes by itself and doesn't touch anything else.)
- **Sneezes** and shakes it off.
- **Hide and seek:** he shrinks, hides somewhere on the screen, and you click him to find
  him. He gives up and comes back after a while.

You can ask for some of it any time, even with chaos mode off: "dance", "let's play hide
and seek", "surprise me".

### Feed him a bofrot

He gets hungry over time (peckish after about 3 hours, hungry after about 6, even while
he's closed). Right-click him and choose **Feed him a bofrot**: a little golden bofrot
appears by your pointer. Drag it onto him and he munches it (crumbs and all), or drop it
anywhere and it falls to the floor and he walks over to eat it. Or just say "here's a
bofrot" and it drops into his hands.

When he's peckish he drops hints; when he's hungry he asks for food and his mood slowly
sours until you feed him. "Are you hungry?" tells you his hunger, and so does the menu
item. Switch it off in **Settings > General > Hunger**.

### Personality

- **Dreams:** while he sleeps, a thought cloud floats up beside him showing what he's dreaming
  about (a giant bofrot, stars, music, counting sheep...). Ask "what were you dreaming about?"
- **Birthday:** tell him "my birthday is 3 March" (or "it's my birthday!"). On the day, the
  first time you're at the PC, he throws a party: confetti raining down the whole screen,
  balloons floating up and a "Happy birthday!" banner (you can click straight through it).
  "When's my birthday?" gives the countdown.
- **Throw him:** drag him and let go while you're still moving, and he flies: gravity, bouncing
  off the sides and top of the screen and along the floor, tilting with his speed. Throw him
  hard and he lands dizzy (and grumbles). Grab him mid-air to catch him.
- **Getting older:** he counts the days since his first day with you ("how old are you?").
  1 week, 30 days, 100 days, a year and so on each get a little party. After 30 days he's a
  veteran and picks up old-timer habits: a creaky back stretch (*crack!*), a proper salute and
  stories from the old days.
- **Weather mood:** tell him "my city is ..." and he feels the weather with you: sweating when
  it's 30°C or more, shivering with snowflakes and frosty breath at 12°C or less. He says so
  when it turns hot or cold, and "what's the weather?" gets the current reading. Uses
  Open-Meteo (free, no key): nothing is sent until you set a city, then only its rounded
  coordinates, every 30 minutes. Toggle in Settings.
- **Mini games** (right-click → Play a game, or just ask):
  - *Rock, paper, scissors* ("let's play rock paper scissors"): pick a hand, he hops
    "rock... paper... scissors!" and shows his in a bubble. He keeps score, and if you keep
    throwing the same thing he notices.
  - *Catch Bofrot* ("let's play catch"): after a 3-2-1 he darts around the screen for 20
    seconds; click him as many times as you can. He gets quicker with every catch. Beat your
    best for a confetti party.
  - *Typing race* ("typing race"): type the sentence before he does. He hammers away on a
    little keyboard at his own speed, which adapts: win and he's faster next time, lose and he
    eases off. Your best words per minute is kept. Pasting doesn't count.
- **His friend Pip:** every few hours a teal Bofrot called Pip walks in from the edge of the
  screen, they have a little chat (with their own speech bubbles), wave goodbye and Pip walks
  off. "Call your friend" invites Pip over now. Click Pip to say hi. Toggle in Settings.
- **Dancing to music:** when music has been playing for a few seconds he grooves along now
  and then (head-bobbing, swaying or hopping, with notes floating up). Not during calls or
  focus sessions. He only checks *whether* something is playing; the song's name is read only
  when you ask. Toggle in Settings.

### Living on your desktop

- **Sticky notes:** come back after 20 minutes or more away (idle, locked or asleep) and
  he's left you a sticky note ("You left me for 3 hours. I missed you!"). Click it to peel
  it off. Switch off in **Settings > General > Notes**.
- **Recycle Bin:** empty it and he waves your files goodbye.
- **Desktop cleaner:** when your desktop has 12+ loose files (checked at most once a week), or
  when you say "tidy my desktop" or pick **Tidy my desktop…** from his menu, he shows a plan:
  which files would go into which folder (Images, Documents, PDFs, ...). **Nothing moves until
  you click Tidy up**, and only the folders you leave ticked. Shortcuts and folders stay put,
  nothing is ever deleted, and "undo tidy" puts everything back. Switch the offers off in
  **Settings > General > Desktop**.
- **Peekaboo:** every so often he hides behind the left or right edge of the window you're
  using and peeks out a few times. Click him while he's peeking to catch him. Say "peekaboo"
  to start it, or switch it off in **Settings > General > Peekaboo**.
- **Climbing:** now and then he walks to the edge of the screen and climbs it, arms reaching up
  hand over hand. Sometimes he clings partway and slides back down; sometimes he goes all the
  way up, hangs from the top by one arm, shuffles along and drops back to the floor. Say
  "climb the wall" or "hang from the top", or switch it off in **Settings > General > Climbing**.
- **Grabbing your pointer** (a chaos mode event, so off unless chaos mode is on): when your
  pointer is near him and you're not moving it, he grabs it, pulls it over, wiggles it about,
  flings it and laughs. Move the mouse and he lets go at once. Say "grab my cursor" to ask.

### Reacting to your PC

He notices what your PC is doing:

- **Waking from sleep:** open the lid and he does a big good-morning stretch.
- **Big downloads:** while a big download runs (he spots the browser's half-finished file in your Downloads folder, by name and size only) he carries a little box, and tells you when it's done.
- **Wi-Fi drops:** his antenna droops and he looks around for a signal, then cheers when it's back.
- **Low disk space:** when your system drive is nearly full he puffs up, stuffed, and tells you how much is left (at most every few hours).
- **USB drive in:** "Ooh, what's this?" and the drive's name.
- **Very loud volume:** if the volume is turned way up while something loud plays, he squeezes his eyes shut and flinches.
- **Charger plugged in:** a sigh of relief while a battery fills up on his visor.

Switch these off in **Settings > General > My PC**.

### Streaks and levels

Finishing a focus session earns 10 XP and ticking off a task earns 5. Do at least one a
day to keep a streak going: each day of the streak adds a bonus. XP levels him up (Rookie,
Helper, Sidekick, Focus Buddy... all the way to Bofrot Supreme), and every level unlocks a
new trick, with a confetti party when it happens. Say "do a trick" to see one, or "what's
my level?" (or right-click > **Level and streak**) for your level, XP, streak and tricks.
Switch it off in **Settings > General > Streaks**.

### Nightly diary

Through the day he keeps a little tally: which programs you switch to (names only, never
window titles), how long you spend coding or on YouTube, focus sessions, finished tasks,
pats, snacks, falls off windows. Each evening (from 9pm) he writes a short, funny entry
about it ("Chrome got visited 47 times. It must be a good one.") and holds it up for you.
If your PC was off, he writes it the next time he starts.

Say "read your diary" or right-click > **Read his diary** to see the latest entry. Every
entry is also saved, readable, in `%APPDATA%\Bofrot\Bofrot diary.txt`. Nothing leaves
your PC. Switch it off in **Settings > General > Diary**.

### Perching on windows

Every few minutes, if there's room, he jumps up onto the title bar of the window you're
using and sits there for a minute or two, then hops back down. Move the window, minimise
it or close it while he's up there and he falls off, lands dizzy and tells you off. He
won't perch on a maximised window (there's no room above it).

Say "sit on my window" or "get down" to send him up or bring him down, or switch it off
in **Settings > General > Perching**.

### Window awareness

He notices which app you're in and, once you've stayed there a few seconds, reacts:
coding (VS Code, PyCharm, GitHub...), the terminal, YouTube and other videos, PDFs, music
(he dances), Word, Excel, PowerPoint, chat apps and games. Each kind gets a reaction at
most every 25 minutes, and he never interrupts a focus session.

While a game or a fullscreen video fills the screen, he steps aside (hides) and comes back
when it's over. A maximised window doesn't count.

He only reads the program name and title of the window in front, and that never leaves
your PC. (If you tick the box in **Settings > AI brain**, the kind of app, like "writing
code", goes along with his own thoughts. Never the title.) Switch either part off in **Settings > General >
Apps**.

### Personality modes

- **Chill:** calm, warm and encouraging.
- **Sass:** cheeky and sarcastic, with playful roasts. He goes easy on you when you're
  actually down.

Switch from the tray, the right-click menu, or by typing it; he announces the switch in his
new voice. Every reply has a chill and a sass version, and he avoids repeating the same
line twice in a row.

## Performance

The animation loop adapts its frame rate so Bofrot costs almost nothing when idle:

| State | When | Frame rate |
|---|---|---|
| active | hopping, being dragged, wobbling | 60 fps |
| light | eyes, blinks, talking, effects (Zzz runs at 15 fps) | 15-30 fps |
| calm | only breathing | ~10 fps |
| asleep | sleeping (any of the above, capped) | 10 fps |

In light and calm states the body is one of 32 breathing poses per expression, each
rendered once and reused from a cache; only the face and effects are drawn live. Measured on a 12-core machine at
150% display scaling: about 0.4% total CPU when idle, under 1% with effects running.
Asleep: about 0.3% total CPU. His mood, antics and sleep checks run on a 2-second timer.
Nothing animates while he is hidden.

## Artwork

Bofrot's sprites in `assets/sprites/` are cut automatically from the sheets in
`assets/references/`. The app only reads the sprites. To re-cut them after changing a
reference sheet (needs numpy, only for this tool):

```powershell
pip install numpy
python tools\build_sprites.py
```

The tool removes the background and stray marks, measures the visor and eyes, and splits
the neutral pose into body, head (eyes painted out) and antenna layers.

**Animated clips** live in `assets/anim/`. They were made with AI image-to-video from the
neutral pose on a plain white background. To add or redo one:

```powershell
python tools\clip_to_frames.py clip.mp4 assets\anim\<name>   # needs ffmpeg
python tools\build_anim.py                                     # measures frames, paints out idle eyes
```

Add the clip to `CLIPS` in `build_anim.py` first (speed, loop, trim). The idle clip is
"faceless" (his code-drawn eyes go on top); other clips keep their own faces and play once.

## Where data lives

Settings, memory and everything he keeps for you are JSON files in `%APPDATA%\Bofrot\`:
`settings.json`, `memory.json`, `reminders.json`, `notes.json`, `todos.json`,
`countdowns.json`, `pomodoro.json`. Text you save is in `Saved clips.txt`. Each JSON file is written atomically, so a crash can't leave half a file.

## Tests

```powershell
python -m unittest discover tests
```

## Project layout

```
main.py            entry point (single-instance lock, Qt app)
app.py             wires window, tray, menu and settings together
character/         sprites (artwork + measurements), rig (pose values), renderer,
                   animator (frame loop), tween (timelines), physics (springs),
                   faces (eyes + mouths), expressions, effects, palette, antics (idle
                   moves), life (mood, sleep, sulking, dizzy, hover), walker (walking and play)
ui/                pet window, speech bubble, list card, timer badge, chat box, hotkeys,
                   tray, menu, settings window, AI key dialog
brain/             commands (text -> reply), productivity, focus, stats and voice commands, lines,
                   AI brain (ai, ai_worker) and key encryption (secrets)
features/          calculator, time/date parser, saved lists (reminders, notes, to-dos,
                   countdowns), Pomodoro timer, nudges, mood, system stats, idle
                   detection, sounds, start with Windows
data/              JSON storage, settings, memory
tests/             unit tests (commands, calculator, time parser, productivity, focus, voice, AI, mood,
                   stats, startup)
voice/             text to speech (tts), cute robot filter (robot), Whisper hearing
                   (whisper), the wake word (wake), Windows speech recognition (listener), and the glue
                   (controller: push-to-talk, wake word, voice commands)
assets/wake/       the wake word model (Apache 2.0, see its README.txt)
assets/references/ character reference sheets
assets/sprites/    Bofrot cut out of the sheets (generated)
assets/anim/       AI-animated clips as transparent frames, plus anim.json (generated)
tools/             build_sprites.py, clip_to_frames.py, build_anim.py,
                   anim_preview.py (plays the clips in a test window)
```

## Build the downloads

GitHub builds and tests the Windows installer and both Mac apps on every push
(`.github/workflows/build.yml`). To release: change `version.py`, then push a tag such as `v1.0.0`.
That makes a draft release with the three downloads, ready to check and publish.

To build the app yourself: `pip install pyinstaller`, then `pyinstaller packaging/bofrot.spec`.

## Contributing

Issues and pull requests are welcome. Please run the tests before sending a change:
`python -m unittest discover tests`. Keep his lines in plain English, with a chill and a
sass version of each.

## Credits

- Character art: the reference sheets in `assets/references/` were made with AI image
  generation (Google Gemini) and cut into sprites by `tools/build_sprites.py`.
- Animation: the idle and wave clips were made with AI image-to-video (MiniMax Hailuo via
  Higgsfield) from the neutral pose, then turned into frames by the tools above.
- AI chat uses the provider you choose (Groq by default) with your own key. Speech uses
  the voices and speech recognition built into Windows.

## Licence

MIT. See [LICENSE](LICENSE).
