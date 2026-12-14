# CrashReport

**Incident report videos for [Low Fuel Motorsport](https://lowfuelmotorsport.com) (LFM) in Assetto Corsa, made for you after the race.**

You race as usual. Afterwards you open CrashReport from your desktop and press one button. For every car-to-car incident of yours, it plays the replay and records a video in the format LFM's stewards ask for: standings, your car, the other car, cockpit views, inputs and names visible. Then it walks you through uploading the video and filing the report. You decide what to report and why; CrashReport never decides fault and never submits anything.

> **Early version, use at your own risk.** CrashReport has been built and tested by one driver on one PC. Please read [Before you use it](#before-you-use-it) and tell us how it goes in an [issue](../../issues/new/choose).

## How it works

**1. Race on LFM** with the CrashReport app on in Assetto Corsa. It quietly logs the race (who touched whom, and when). Nothing to do in game.

**2. Open CrashReport and press "Make report videos".** It lists your races with the time left to report. One click records every incident of every race that still needs videos. OBS and Assetto Corsa start, record and close by themselves; leave the PC alone for a few minutes.

![Recording: progress, time left, hands-off warning](docs/images/recording.png)

**3. Follow the card for each video.** Upload it (YouTube opens with the file ready to drag in and the title copied), open your races on LFM, and copy each field into LFM's report form: lap, the driver to report, the video link and a factual message draft. Come back from YouTube with the video's link copied and CrashReport fills it in for you. Turn on "I submitted this report on LFM" when you are done; the bar at the top of each card shows how far you are.

![A video card: upload, the LFM form fields with copy buttons, the Filed switch](docs/images/report-card.png)

Each video shows the incident with the race standings first, then from every involved car (chase and cockpit views) and from above, with the HUD apps LFM requires on screen:

![A frame from a report video (other drivers' names blurred here)](docs/images/video-frame.jpg)

*Screenshots use made-up drivers; names in the video frame are blurred for this page.*

## What you need

- Windows 10 or 11 (the window uses Microsoft Edge WebView2, which comes with Windows)
- Assetto Corsa (Steam) with [Custom Shaders Patch](https://acstuff.club/patch/) (tested with CSP 0.2.11), most easily installed with [Content Manager](https://assettocorsa.club/content-manager.html)
- Replay autosave on: Content Manager > Settings > Assetto Corsa > Miscellaneous (set the replay size to the maximum)
- [OBS Studio](https://obsproject.com) 28 or newer (tested with 33). CrashReport sets it up and starts it itself.
- [Python 3.11 or newer](https://www.python.org/downloads/) from python.org, with "Add python.exe to PATH" ticked
- A YouTube account for uploading (unlisted videos), or LFM's own video upload if your account has it

Known limits: tracks without a layout are not supported yet, and only races (not qualifying) are handled.

## Install

1. Download this repository (green **Code** button > **Download ZIP**, then unzip, or `git clone`) to a folder on a local drive, for example `C:\CrashReport`.
2. Open PowerShell in that folder and run once:
   ```
   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
   ```
   This installs the one Python package the window needs ([pywebview](https://github.com/r0x0r/pywebview), BSD license), creates `app\CrashReport\settings.ini`, links the app into Assetto Corsa (`apps\lua\CrashReport`) and puts a **CrashReport** icon on your desktop.
3. Double-click the desktop icon. The first time, a short setup checks your PC (Assetto Corsa, Custom Shaders Patch, the app, replay autosave, OBS), fixes what it can with one click, and asks whether you have LFM+.

   ![Setup: what your PC needs, with buttons to fix it](docs/images/setup.png)
4. Race on LFM. Then open CrashReport again.

To update: download again (or `git pull`) into the same folder, and run `tools\setup.ps1` again if the window asks for pywebview.

## Before you use it

- **Use at your own risk.** CrashReport is provided as is, without warranty of any kind (see the [MIT license](LICENSE)). It is an independent hobby project, not made by or affiliated with Low Fuel Motorsport, Kunos Simulazioni, Custom Shaders Patch or OBS.
- **The report is yours.** Always watch each video yourself and make sure it meets [LFM's reporting guideline for Assetto Corsa](https://drive.google.com/file/d/18DJYjeTdA-m0nyrs-yTVDbp9QD4xNTue/view) before you submit a report. LFM's rules and form can change; the tool can be out of date. It does not judge incidents, pick the driver to report, or fill in turn, category or reason.
- **What it changes on your PC while recording.** To play the replay with the right view it starts Assetto Corsa offline (replay only, never online) and temporarily changes AC's video, gameplay and app layout settings (window size, names over cars, the report app desktop). It keeps a `*.crashreport-backup` copy next to each file while it records and puts your settings back afterwards. In OBS it switches to its own "CrashReport" profile and scene collection and switches back to yours afterwards. If OBS's websocket server is off, it turns it on with a password before starting OBS. If a recording is interrupted (power cut, crash), a `*.crashreport-backup` file left in `Documents\Assetto Corsa\cfg` holds your settings: copy it over the file with the same name.
- **Don't use the PC while it records.** It drives the replay camera and records the AC window.
- **Your data stays on your PC.** Race logs and videos are saved on your PC (by default in `Documents\CrashReport`). They contain other drivers' names; nothing is uploaded unless you upload a video yourself. The in-game app only reads the race (no inputs, no game memory access). The only network connection CrashReport makes is to OBS on your own PC (localhost).

## Feedback welcome

This is early, and the best way to make it better is to hear how it works for you. **Please [open an issue](../../issues/new/choose)** for anything: a bug, a confusing step, a video LFM rejected, a missing feature, or just "it worked on my setup". Useful to include:

- what you did and what happened (a screenshot helps),
- your Windows, CSP, OBS and Python versions,
- for a failed recording: the newest file in `Documents\CrashReport\director\` (it lists what the tool did).

Please don't post other drivers' names, race logs or your OBS password in public issues.

## For developers

The project is MIT licensed and was built with Claude Code; `CLAUDE.md` holds its working rules.

| Path | What |
| --- | --- |
| `app/CrashReport/` | The CSP Lua app: race logger (in race) and replay director (when the tool plays a replay) |
| `tools/report_app.pyw`, `tools/ui/` | The desktop tool: a page (HTML, CSS, JS) in a pywebview window, no web server. Its calls go to `tools/app_api.py`; logic in `tools/races.py`, `tools/obs_control.py` and `tools/checks.py`. `--demo` shows made-up races |
| `tools/ac_offline.ps1` | Starts AC offline on a replay with the report view, restores the settings afterwards |
| `tools/find_incidents.py`, `tools/make_package.py`, `tools/validate_package.py` | Find incidents in a race log, name and check the videos |
| `docs/SPEC.md`, `docs/LFM_RULES.md`, `docs/LFM_REPORT_FORM.md` | What it does and the LFM rules it follows |
| `docs/DECISIONS.md`, `docs/ASSUMPTIONS.md`, `docs/SPIKES.md` | Why it works this way, what is verified |
| `docs/MANUAL_TESTS.md`, `docs/HANDOFF.md` | In-game checks, current state |
| `tests/` | `python -m unittest discover -s tests` |

## License

MIT. See [LICENSE](LICENSE).
