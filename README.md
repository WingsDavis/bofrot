# Bofrot

A small robot that lives on your Windows desktop: animated, chatty, and helpful.

**Status:** stage 5 of 14. Bofrot is built from the reference artwork, cut out into a
puppet: his body, head and antenna are separate layers, and his eyes and mouth are drawn
in code on the visor. He sits on top of your windows in a transparent frameless window and
is alive: he breathes, blinks, follows your cursor with his eyes, squashes and stretches,
tilts his head, and his antenna wobbles with spring physics.
He has 17 expressions. Nine are poses straight from the sticker sheet (waving, excited,
smug, sitting, sleeping, angry, surprised, confused, celebrating); the rest use the puppet
with code-drawn faces. Effects: Zzz, stars, "!", "?", hearts, anger mark, steam, sound
waves, dizzy stars, sweat.
You can drag him around, he remembers where you left him, and he has a tray icon and
right-click menu. You can chat with him: he answers in a comic speech bubble, typing it
out while he talks.

## Requirements

- Windows 10 or 11
- Python 3.11 or newer
- About 400 MB of free disk space for the dependencies (PySide6-Essentials)

## Setup

```powershell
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
- **Right-click** him for the menu: hide, hop, chill/sass mode, accessories (stage 12),
  settings (stage 12), quit.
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
| `help` | lists what he can do |
| `bye` | waves goodbye and quits |

You can start with his name too: "hey Bofrot, what time is it?"

### Personality modes

- **Chill:** calm, warm and encouraging.
- **Sass:** cheeky and sarcastic, with playful roasts. He goes easy on you when you're
  actually down.

Switch from the tray, the right-click menu, or by typing it; he announces the switch in his
new voice. Every reply has a chill and a sass version, and he avoids repeating the same
line twice in a row. (Sunglasses in sass mode arrive with the accessories in stage 12.)

## Performance

The animation loop adapts its frame rate so Bofrot costs almost nothing when idle:

| State | When | Frame rate |
|---|---|---|
| active | hopping, being dragged, wobbling | 60 fps |
| light | eyes, blinks, talking, effects (Zzz runs at 15 fps) | 15-30 fps |
| calm | only breathing | ~10 fps |

In light and calm states the body is one of 32 breathing poses per expression, each
rendered once and reused from a cache; only the face and effects are drawn live. Measured on a 12-core machine at
150% display scaling: about 0.4% total CPU when idle, under 1% with effects running.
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

## Where data lives

Settings, notes, to-dos and memory are JSON files in `%APPDATA%\Bofrot\`
(`settings.json`, `memory.json`, ...).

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
                   faces (eyes + mouths), expressions, effects, palette
ui/                pet window, speech bubble, chat box, global hotkeys, tray icon, menu
brain/             commands (text -> reply) and lines (chill + sass variants)
data/              JSON storage, settings, memory
tests/             unit tests (command handler)
voice/ features/   filled in by later stages
assets/references/ character reference sheets
assets/sprites/    Bofrot cut out of the sheets (generated)
tools/             build_sprites.py (re-cuts the sprites)
```

## Build the .exe

Coming in stage 14 (PyInstaller).
