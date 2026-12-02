# Desktop Cat

A tiny kitten that lives on your Windows desktop, built from your two sprite sheets.

## Run it
1. Install Python 3.9+ from python.org (tick **Add python.exe to PATH**).
2. Double-click **run_cat.bat** (first run installs PySide6, then the cat appears).

To get a standalone `.exe` instead, run **build_exe.bat** and use `dist\DesktopCat.exe`.

## What she does
- Walks, runs, sits, looks around, grooms, plays, yawns and stretches.
- Jumps (with real arcs) and **naps on the taskbar**.
- **Chases your cursor**: runs to it, leaps up at it, hops onto window edges to reach it.
- **Multi-monitor**: she walks to the edge of a screen and leaps onto the next one.
- Perches on top of your open windows (and falls when you move/close them).

## Interacting
| Action | Result |
|---|---|
| Click | Happy hop / meow / play (wakes her up if asleep) |
| Double-click | Pets her (hearts) |
| Click 5 times fast | She gets annoyed and runs away |
| Drag | Picks her up; let go to fling her |
| Right-click (or tray icon) | Menu: play, chase cursor, nap, other screen, look, size, options, quit |

She is **click-through everywhere except her own pixels**, has no window frame or taskbar button,
stays on top, and (optionally) hides while a fullscreen app/game is in front.

## Menu options
- **Always chase my cursor** — continuous mode (she naps if the mouse sits still for a while).
- **Look** — tricorn kitten / feather-hat kitten (the two sheets).
- **Size** — Tiny to Huge.
- **Perch on open windows**, **Hide during fullscreen apps**, **Start with Windows**.
- Left-click the tray icon to hide/show her. **Quit** is in the menu.

Settings are saved in `%APPDATA%\DesktopCat\settings.json`; crashes are logged to `error.log` there.

## Files
- `cat.py` — the whole app.  `skins/` — frames cut from your sprite sheets (+ `manifest.json`).
