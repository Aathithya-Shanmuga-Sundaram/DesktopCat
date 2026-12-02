<div align="center">

# 🐾 DesktopCat

**Your desktop was too quiet. Now it has a kitten.**

A tiny pixel kitten that lives on top of your Windows desktop. She naps on your taskbar, perches on your windows, and chases your mouse like it owes her money.

![Platform](https://img.shields.io/badge/platform-Windows-0078D6?style=flat-square)
![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square)
![Built with](https://img.shields.io/badge/built%20with-PySide6-41CD52?style=flat-square)
![Mood](https://img.shields.io/badge/mood-mischievous-ff69b4?style=flat-square)

<!-- Add a GIF here: ![DesktopCat demo](docs/demo.gif) -->

</div>

---

## 🐱 Meet her

She isn't a wallpaper or a looping animation. She has moods, a daily routine, and opinions about your cursor.

Left alone, she wanders, sits, looks around, grooms, yawns, stretches, and eventually curls up for a nap. Move your mouse and she wakes up, stares, and decides whether you're worth chasing.

> Inspired by a certain swashbuckling cat in boots. Hat optional, attitude included.

---

## ⚡ Quick start

**Option A: run from source**

1. Install [Python 3.9+](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Clone or download this repo.
3. Double-click **`run_cat.bat`**. The first run installs PySide6, then she appears.

**Option B: make a standalone app**

1. Double-click **`build_exe.bat`**.
2. Grab **`dist\DesktopCat.exe`**. No Python needed to run it, so share it with friends.

---

## 🎭 What she gets up to

| Behaviour | Details |
|---|---|
| **Everyday life** | Walks, runs, sits, looks around, grooms, plays, yawns, stretches |
| **Acrobatics** | Jumps with real arcs and naps on the taskbar |
| **Cursor obsession** | Runs to your pointer, leaps at it, hops onto window edges to reach it |
| **Screen hopper** | Walks to a monitor's edge and leaps onto the next screen |
| **Window perching** | Sits on top of your open windows, and falls if you move or close them |
| **Out of your way** | Click-through everywhere except her own pixels, no window frame, no taskbar button |

---

## 🖱️ How to talk to a cat

| You do this | She does this |
|---|---|
| **Click** | Happy hop, meow, or playtime (wakes her if she's asleep) |
| **Double-click** | Gets petted, and hearts appear |
| **Click 5 times fast** | Gets annoyed and runs away. You were warned |
| **Drag** | Picks her up. Let go to fling her |
| **Right-click** (or tray icon) | Opens the menu |
| **Left-click tray icon** | Hide or show her |

---

## 🎛️ The menu

Right-click her (or the tray icon) to find:

- **Play / Chase cursor / Nap / Other screen / Look**: direct commands
- **Always chase my cursor**: continuous mode. She naps if the mouse sits still for a while
- **Look**: switch between the *tricorn kitten* and the *feather-hat kitten*
- **Size**: from Tiny to Huge
- **Perch on open windows**
- **Hide during fullscreen apps**: she steps aside for games and videos
- **Start with Windows**
- **Quit**: the sad option

---

## 🗂️ Under the hood

```
DesktopCat/
├── cat.py            # the entire app
├── skins/            # frames cut from the two sprite sheets
│   └── manifest.json # describes each skin
├── run_cat.bat       # install deps and launch
└── build_exe.bat     # package into dist\DesktopCat.exe
```

- **Settings:** `%APPDATA%\DesktopCat\settings.json`
- **Crash log:** `%APPDATA%\DesktopCat\error.log`

---

## 🛠️ Troubleshooting

<details>
<summary><b>The batch file closes instantly</b></summary>

Python probably isn't on your PATH. Reinstall Python and tick **Add python.exe to PATH**, then try again.
</details>

<details>
<summary><b>I can't see her</b></summary>

Check whether she's hidden: left-click the tray icon. If **Hide during fullscreen apps** is on, she'll reappear once the fullscreen app closes.
</details>

<details>
<summary><b>She crashed</b></summary>

Open `%APPDATA%\DesktopCat\error.log` and include it if you file an issue.
</details>

<details>
<summary><b>I want to reset everything</b></summary>

Quit her, delete `%APPDATA%\DesktopCat\settings.json`, and launch again.
</details>

---

## 🤝 Contributing

New skins, behaviours, and bug fixes are welcome. Open an issue first for bigger ideas. To add a skin, drop frames in `skins/` and describe them in `manifest.json`.

<div align="center">

*Made with too much coffee and not enough fish.* 🐟

</div>
