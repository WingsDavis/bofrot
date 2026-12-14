# Bofrot

A small robot that lives on your Windows desktop: animated, chatty, and helpful.
Named after the Ghanaian snack.

**Status:** stage 1 of 14. Bofrot is drawn in code (neutral pose), sits on top of your
windows in a transparent frameless window, can be dragged around, remembers where you
left him, and has a tray icon and right-click menu.

## Requirements

- Windows 10 or 11
- Python 3.11 or newer
- About 1 GB of free disk space for the dependencies (PySide6 alone is ~600 MB)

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

- **Drag** Bofrot with the left mouse button. He remembers where you dropped him.
- **Right-click** him for the menu: hide, chill/sass mode, accessories (stage 12),
  settings (stage 12), quit.
- **Tray icon:** left-click shows or hides him; right-click opens the same menu.
- Only one Bofrot runs at a time.

## Where data lives

Settings, notes, to-dos and memory are JSON files in `%APPDATA%\Bofrot\`.

## Project layout

```
main.py            entry point (single-instance lock, Qt app)
app.py             wires window, tray, menu and settings together
character/         palette, shape helpers, rig (pose values), renderer
ui/                pet window, tray icon, shared menu
data/              JSON storage and settings
brain/ voice/ features/   filled in by later stages
assets/references/ character reference sheets
```

## Build the .exe

Coming in stage 14 (PyInstaller).
