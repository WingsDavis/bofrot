# Bofrot

A small robot that lives on your Windows desktop: animated, chatty, and helpful.
Named after the Ghanaian snack.

**Status:** stage 3 of 14. Bofrot is drawn in code, sits on top of your windows in a
transparent frameless window, and is alive: he breathes, blinks, follows your cursor
with his eyes, squashes and stretches, and his antenna wobbles with spring physics.
He has 17 expressions with effects (Zzz, stars, "!", "?", hearts, anger mark, steam,
sound waves, dizzy stars, sweat).
You can drag him around, he remembers where you left him, and he has a tray icon and
right-click menu.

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

- **Click** him: he squishes and wobbles.
- **Drag** him with the left mouse button: he leans against the motion with his arms
  up, then thumps down when dropped. He remembers where you dropped him.
- **Right-click** him for the menu: hide, hop, chill/sass mode, accessories (stage 12),
  settings (stage 12), quit.
- **Right-click > Try an expression** previews each expression for a few seconds:
  neutral, happy, excited, smug, chill, talking, listening, sleeping, angry, surprised,
  confused, love, celebrating, dizzy, thinking, sad, tired.
- His **eyes follow your cursor** anywhere on screen. Leave the mouse still for a few
  seconds and he looks back at you.
- **Tray icon:** left-click shows or hides him; right-click opens the same menu.
- Only one Bofrot runs at a time.

## Performance

The animation loop adapts its frame rate so Bofrot costs almost nothing when idle:

| State | When | Frame rate |
|---|---|---|
| active | hopping, being dragged, wobbling | 60 fps |
| light | eyes, blinks, talking, effects (Zzz runs at 15 fps) | 15-30 fps |
| calm | only breathing | ~10 fps |

In light and calm states the body is one of 32 breathing poses per expression, each
rendered once and reused from a cache; only the face and effects are drawn live. Measured on a 12-core machine at
150% display scaling: about 0.2% total CPU when idle, about 1% while hopping non-stop.
Nothing animates while he is hidden.

## Where data lives

Settings, notes, to-dos and memory are JSON files in `%APPDATA%\Bofrot\`.

## Project layout

```
main.py            entry point (single-instance lock, Qt app)
app.py             wires window, tray, menu and settings together
character/         palette, shapes, rig (pose values), renderer,
                   animator (frame loop), tween (timelines), physics (springs),
                   faces (eyes + mouths), expressions, effects
ui/                pet window, tray icon, shared menu
data/              JSON storage and settings
brain/ voice/ features/   filled in by later stages
assets/references/ character reference sheets
```

## Build the .exe

Coming in stage 14 (PyInstaller).
