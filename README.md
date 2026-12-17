# VALORANT Agent Ready

**Never miss your main.** A lightweight Windows assistant that reminds you of your favorite agent the moment VALORANT's agent select opens. It only informs: you always pick and lock your agent yourself.

**[Download](../../releases/latest)**

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/github/downloads/goldenarabesque/valorant-agent-ready/total?style=flat-square&label=downloads&labelColor=0f1923&color=ff4655" alt="Total downloads"></a>
  <a href="../../releases/latest"><img src="https://img.shields.io/github/v/release/goldenarabesque/valorant-agent-ready?style=flat-square&label=release&labelColor=0f1923&color=ff4655" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-ff4655?style=flat-square&labelColor=0f1923" alt="Windows 10 and 11">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/goldenarabesque/valorant-agent-ready?style=flat-square&labelColor=0f1923&color=ff4655" alt="MIT License"></a>
</p>

<p align="center">
  <img src="docs/screenshot-main.png" alt="VALORANT Agent Ready: agent grid, favorite agent card and detection status showing Agent select detected" width="640">
</p>

<p align="center">
  <img src="docs/alert-card.png" alt="The alert card shown in a corner of the screen when agent select opens" width="420">
</p>

> The interface is in French for now. Screenshots show the built-in initials icons; official agent portraits are downloaded on first launch.

## Features

- **Knows when agent select opens**: it reads the VALORANT window locally and looks for on-screen text such as *MATCH FOUND* and *LOCK IN* at their usual positions. A screen is confirmed only after two matching analyses in a row.
- **Never cries wolf**: when the clues are weak, the status reads *Agent select not confirmed* and no alert is sent.
- **Alerts your way**: a Windows notification, a small card in the corner of your choice, and an optional chime. The card never takes focus and lets clicks pass through, so it can't get in the way of the game.
- **Status at a glance**: *Waiting* → *Match found* → *Agent select detected*.
- **Agent portraits**: downloaded on first launch and refreshed at most once a week, so new agents show up on their own. This can be turned off.
- **Stays out of the way**: low CPU priority, sleeps during the match, lives next to the clock, and starts minimized if you want.
- **Optional calibration**: teach it your agent select screen in one click. It stores a 256-bit fingerprint of the screen layout, never an image.
- **Live diagnostics**: see the scores and the text it reads, or test it on one of your own screenshots.

## Fair play

VALORANT Agent Ready is a notification tool, nothing more:

- it never reads or writes game memory, never injects code, and never talks to Vanguard or the Riot Client's local API;
- it never sends clicks or key presses, never accepts a match and never locks an agent;
- it finds the VALORANT window by its title with standard Windows APIs, and copies the pixels on screen the way any screenshot tool does.

## Privacy

- Screen captures are analyzed **in memory on your PC** and discarded right away. Nothing is saved, uploaded or shared.
- Nothing is captured while detection is off, while VALORANT is closed or minimized, or (by default) while it isn't the foreground window.
- A **network guard** blocks every connection the app could make. The one exception is the agent portrait download from `valorant-api.com`, which sends nothing about you and can be turned off in *Outils avancés*.
- Riot IDs, passwords and account data are never read or stored.
- Everything the app keeps lives in `%APPDATA%\VALORANT Agent Ready\`: your settings, optional calibration fingerprints, the agent portraits and the generated chime.

## Download and install

From the **[latest release](../../releases/latest)**:

- **`VALORANT-Agent-Ready-Setup.exe`** (recommended): installs for your Windows account, no admin rights needed, with a Start menu shortcut and a clean uninstall from *Settings > Apps*.
- **`VALORANT-Agent-Ready-Portable.zip`**: the same app without installing. Unzip the folder and run `VALORANT Agent Ready.exe`, keeping the `_internal` folder next to it.

The executable isn't code-signed yet, so Windows SmartScreen may say *Windows protected your PC*. Click **More info**, then **Run anyway**.

### Verify your download

Every file is built by GitHub Actions from the tagged source (`.github/workflows/release.yml`):

- compare its SHA-256 with `SHA256SUMS.txt` (`Get-FileHash .\VALORANT-Agent-Ready-Setup.exe` in PowerShell);
- or check the build attestation: `gh attestation verify VALORANT-Agent-Ready-Setup.exe --repo goldenarabesque/valorant-agent-ready`.

### Recommended VALORANT setting

*Settings > Video > General > Display Mode*: **Windowed Fullscreen**. In exclusive fullscreen, Windows may return a black capture; the app tells you if that happens.

## How detection works

1. About once a second (twice a second right after *Match found*), the app captures the VALORANT window area, scales it down to 960 px wide and keeps it in memory only.
2. A local OCR engine (RapidOCR on ONNX Runtime, models bundled) reads the text and its position. Each keyword has to appear in the right part of the screen, in English or in the client's language (French, Spanish, German, Turkish, Italian, Polish, Portuguese). The keyword list can be edited.
3. Several readable agent names count as a weak clue. A calibration fingerprint, if you saved one, is compared as well.
4. The clues add up to a score between 0 and 1. Agent select is confirmed at 0.75 or more on two analyses in a row; between 0.40 and 0.75 the status is *not confirmed* and nothing is sent. There is one alert per agent select, at least 90 seconds apart.

## Known limitations

- Detection rules are based on the known layout of the game screens and were validated on synthetic test screens. Translated button labels are best guesses: if detection hesitates, check the diagnostics and add the word you see, or use calibration.
- The game has to be visible on screen. Nothing is analyzed while VALORANT is minimized or behind another window, so there is no alert while you are alt-tabbed.
- Windows *Focus assist* / *Do not disturb* may hide notifications while you play; the card and the chime still work.
- Expect about 1 to 2 seconds between the screen appearing and the alert, because of the double confirmation.
- OCR takes about 100 to 400 ms per analysis on 2 CPU cores, at low priority, and pauses during the match.
- This is a third-party tool. It doesn't interact with the game, but Riot's stance on third-party tools can change, and using it is your responsibility.

## Build from source

Requires Python 3.11 to 3.13 (3.12 recommended).

```bat
installer.bat          :: creates .venv and installs the dependencies
lancer.bat             :: runs the app
construire_exe.bat     :: builds dist\VALORANT Agent Ready\ with PyInstaller
```

Tests:

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m tests.bout_en_bout
```

`pytest` runs 24 tests: OCR on positive, negative and ambiguous synthetic screens, fingerprints, the state machine, settings, the network guard and the portrait download (against a local fake server). `tests.bout_en_bout` shows a sequence of test screens full screen for about 20 seconds and checks real capture, the *Match found* → *Agent select detected* sequence, the single alert and that no file is written.

## Releasing

Draft a new release on GitHub with a tag such as `v1.3.0` and publish it. `release.yml` runs the tests, builds the installer and the portable zip, and attaches them to the release with `SHA256SUMS.txt` and a build attestation. Every push to `main` runs the same build in `ci.yml` and keeps the files for 7 days under *Actions*, so you can test before releasing.

## Project layout

```
agent_ready/
  app.py            startup, single instance, network guard, low priority
  capture.py        finds the VALORANT window (by title) and captures it locally
  ocr.py            local text recognition (RapidOCR / ONNX)
  empreintes.py     calibration fingerprints (256 bits)
  detecteur.py      scores, keyword rules, state machine
  service.py        detection thread
  config.py         JSON settings
  agents.py         configurable agent list
  portraits.py      agent portrait download (the only network access)
  son.py            locally generated chime
  donnees/          agents.json, mots_cles.json
  ui/               "Protocole" interface: window, alert card, dialogs, icons, theme
tests/              unit tests and end-to-end test
installeur/         Inno Setup installer script
.github/workflows/  CI and release builds
```

## License

The code is released under the MIT License (see `LICENSE`).

VALORANT Agent Ready isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, VALORANT and all associated properties are trademarks or registered trademarks of Riot Games, Inc. No Riot Games assets are included in this repository or in the release files.
