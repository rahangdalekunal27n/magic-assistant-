# Magic Assistant

A Windows desktop AI assistant. Say **"start the magic"** and a 3D particle
animation wakes up, controlled by your hand through the webcam. Then speak or
type commands like "open YouTube" or "open calculator". Gemini handles anything
the built-in rules don't.

## Setup (Windows)

1. Install [Python](https://www.python.org/downloads/) (tick **Add python.exe to PATH**) and Google Chrome or Microsoft Edge.
2. Get a free key at <https://aistudio.google.com/apikey>.
3. Run `start.bat` once. It creates `config.json`; close the app, open `config.json`, paste your key, save.
4. Run `make-desktop-shortcut.bat` to add a Desktop icon.

`config.json` is git-ignored, so your key is never uploaded.

## Use

- Open **Magic Assistant**. It starts as a black fullscreen window.
- Say "start the magic". Then speak any command, or type in the box.
- Say "stop the magic" to return to black. Close with Alt+F4.
- Press any key on the black screen to reveal the text box.

| Gesture | Effect |
|---|---|
| Open hand | burst |
| Fist | sphere |
| Point | trail |
| Index + pinky | glowing rain |

## Settings (`config.json`)

- `model`: Gemini model name (change it if one is retired)
- `camera`: part of your webcam's name, to avoid phone cameras
- `language`: speech language, default `en-IN`

## Safety

The assistant only opens apps from the `APPS` list in `server.py`, plus web
links and searches. It never runs arbitrary commands. The helper listens on
`127.0.0.1` only.

## How it works

`server.py` (Python standard library only) serves the page, calls Gemini and
launches allowed apps. `web/index.html` uses three.js for the particles,
MediaPipe for hand tracking and the browser's speech recognition for voice.
Hand tracking libraries load from jsDelivr and Google's CDN, so internet is required.
