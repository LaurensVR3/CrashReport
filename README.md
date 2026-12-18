# CrashReport

**Incident report videos for [Low Fuel Motorsport](https://lowfuelmotorsport.com) (LFM) in Assetto Corsa, made for you after the race.**

### ⬇️ [Download CrashReport.exe](../../releases/latest/download/CrashReport.exe)

One file for Windows 10 and 11, latest version ([all releases](../../releases)). Double-click it and it installs itself: see [Install](#install).

You race as usual, without CrashReport open. Afterwards you open CrashReport from your desktop and press one button. For every car-to-car incident of yours, it plays the replay and records a video in the format LFM's stewards ask for: standings, your car, the other car, cockpit views, inputs and names visible. Then it walks you through uploading the video and filing the report. You decide what to report and why; CrashReport never decides fault and never submits anything.

> **Early version, use at your own risk.** CrashReport has been built and tested by one driver on one PC. Please read [Before you use it](#before-you-use-it) and tell us how it goes in an [issue](../../issues/new/choose).

## How it works

**1. Race on LFM** as usual. The CrashReport window doesn't need to be open: when you installed CrashReport, it put a small app into Assetto Corsa that starts with AC by itself and quietly logs each race (who touched whom, and when). Nothing to turn on, nothing to do in game.

**2. Open CrashReport and press "Make report videos".** It lists your races with the time left to report. One click records every incident of every race that still needs videos, or open a race to record just that one. An incident you won't report (your own fault, a racing incident) can be left out before recording, and any video can be recorded again on its own. OBS and Assetto Corsa start, record and close by themselves; leave the PC alone for a few minutes.

![Recording: progress, time left, hands-off warning](docs/images/recording.png)

**3. Follow the card for each video.** Upload it (YouTube opens with the file ready to drag in and the title copied), open your races on LFM, and copy each field into LFM's report form: lap, the driver to report, the video link and a factual message draft. Come back from YouTube with the video's link copied and CrashReport fills it in for you. Turn on "I submitted this report on LFM" when you are done; the bar at the top of each card shows how far you are. Not reporting one, because it was your own fault or just a racing incident? Say so on its card and CrashReport stops asking about it.

![A video card: upload, the LFM form fields with copy buttons, the Filed switch](docs/images/report-card.png)

Each video shows the incident with the race standings on screen, from every involved car (chase and cockpit views) and then from above with every driver's name over their car, with the HUD apps LFM requires:

![A frame from a report video (other drivers' names blurred here)](docs/images/video-frame.jpg)

*Screenshots use made-up drivers; names in the video frame are blurred for this page.*

## What you need

- Windows 10 or 11 (the window uses Microsoft Edge WebView2, which comes with Windows)
- Assetto Corsa (Steam) with [Custom Shaders Patch](https://acstuff.club/patch/) (tested with CSP 0.2.11), most easily installed with [Content Manager](https://assettocorsa.club/content-manager.html)
- Replay autosave on: Content Manager > Settings > Assetto Corsa > Miscellaneous (set the replay size to the maximum)
- [OBS Studio](https://obsproject.com) 28 or newer (tested with 33). CrashReport sets it up and starts it itself.
- A YouTube account for uploading (unlisted videos), or LFM's own video upload if your account has it

Known limits: tracks without a layout are not supported yet, and only races (not qualifying) are handled.

## Install

1. **[Download CrashReport.exe](../../releases/latest/download/CrashReport.exe)** (from the [latest release](../../releases/latest)).
2. Double-click it. Windows may say **"Windows protected your PC"**, because the file is not code-signed (yet): click **More info**, then **Run anyway**.
3. That's it: CrashReport installs itself (no admin needed), puts the in-game app into Assetto Corsa and a **CrashReport** icon on your desktop and in the Start menu. The downloaded file can go.
4. The first time, a short setup checks your PC (Assetto Corsa, Custom Shaders Patch, the app, replay autosave, OBS), fixes what it can with one click, and asks whether you have LFM+.

   ![Setup: what your PC needs, with buttons to fix it](docs/images/setup.png)
5. Close CrashReport and race on LFM. After the race, open CrashReport from the desktop icon.

To update, download the new `CrashReport.exe` and double-click it; your settings stay. To remove it: Settings > Data > Uninstall in CrashReport, or Windows Settings > Apps > Installed apps > CrashReport > Uninstall. It removes everything CrashReport made (also its OBS profile, and it puts OBS's websocket settings back) and asks whether your race logs and videos should go too.

## Common questions

**Does CrashReport have to run while I race?** No. Close it. During the race only the in-game app works, and Assetto Corsa loads it by itself. You open CrashReport after the race, when you want videos. Nothing of CrashReport runs in the background or starts with Windows.

**Do I have to turn the in-game app on?** No, it loads with Assetto Corsa and logs without its window being open. The setup checks that it is installed. (It has a small window in CSP's app bar showing what it logged; you don't need it.)

**What do I have to do, then?** Install once. After a race with an incident: open CrashReport, press Make report videos, wait a few minutes, and follow the cards to upload and report. A race without incidents needs nothing at all.

**Why does Windows warn about the exe?** It isn't code-signed (that costs money for a hobby project). The source is all on this page, and each `CrashReport.exe` is built by GitHub from that source ([the build](.github/workflows/release.yml)), not on someone's PC.

## Settings

**Settings** (top right) has two tabs. **Setup** runs the same PC checks as the first-run setup, any time, and holds your LFM account (LFM or LFM+). **Data** shows how much space CrashReport uses and where, how long it keeps videos and race logs (never deleted while you can still report the race), can send a video to the Recycle Bin once its report is done, and has the uninstall.

| Setup | Data |
| --- | --- |
| ![Settings, Setup tab: the PC checks with a Fix it button, and the LFM account](docs/images/settings-setup.png) | ![Settings, Data tab: keep times for videos and race logs, delete a video once its report is done, uninstall](docs/images/settings-data.png) |

## Before you use it

- **Use at your own risk.** CrashReport is provided as is, without warranty of any kind (see the [MIT license](LICENSE)). It is an independent hobby project, not made by or affiliated with Low Fuel Motorsport, Kunos Simulazioni, Custom Shaders Patch or OBS.
- **The report is yours.** Always watch each video yourself and make sure it meets [LFM's reporting guideline for Assetto Corsa](https://drive.google.com/file/d/18DJYjeTdA-m0nyrs-yTVDbp9QD4xNTue/view) before you submit a report. LFM's rules and form can change; the tool can be out of date. It does not judge incidents, pick the driver to report, or fill in turn, category or reason.
- **What it changes on your PC while recording.** To play the replay with the right view it starts Assetto Corsa offline (replay only, never online) and temporarily changes AC's video, gameplay and app layout settings (window size, names over cars, the report app desktop). It keeps a `*.crashreport-backup` copy next to each file while it records and puts your settings back afterwards. It records with its own OBS, started from your OBS install (a second OBS in the tray, with its settings in `%LOCALAPPDATA%\CrashReport\obs`) and closed afterwards: your OBS, its profiles, scenes and settings are never changed, and you can keep streaming or recording while CrashReport works. If a recording is interrupted (power cut, crash), a `*.crashreport-backup` file left in `Documents\Assetto Corsa\cfg` holds your settings: copy it over the file with the same name.
- **Don't use the PC while it records.** It drives the replay camera and records the AC window.
- **Your data stays on your PC.** Race logs and videos are saved on your PC (by default in `Documents\CrashReport`; change it in Settings > Data). CrashReport keeps videos 2 weeks and race logs 1 week, then deletes them to save space, never while you can still report the race; change that in Settings > Data. They contain other drivers' names; nothing is uploaded unless you upload a video yourself. The in-game app only reads the race (no inputs, no game memory access). CrashReport connects to its own OBS on your PC (localhost), and once a day asks GitHub whether a newer version is out (it sends nothing about you; switch it off in Settings > Setup). Updating downloads the new CrashReport.exe from GitHub.

## Feedback welcome

This is early, and the best way to make it better is to hear how it works for you. **Please [open an issue](../../issues/new/choose)** for anything: a bug, a confusing step, a video LFM rejected, a missing feature, or just "it worked on my setup". Useful to include:

- what you did and what happened (a screenshot helps),
- your Windows, CSP, OBS and CrashReport versions (the version is at the bottom left of Settings),
- for a failed recording: the newest file in `Documents\CrashReport\director\` (it lists what the tool did).

Please don't post other drivers' names, race logs or your OBS password in public issues.

## For developers

The project is MIT licensed and was built with Claude Code; `CLAUDE.md` holds its working rules.

To run from source instead of the exe: install [Python 3.11 or newer](https://www.python.org/downloads/) (tick "Add python.exe to PATH"), clone this repository to a local drive, and run once `powershell -ExecutionPolicy Bypass -File tools\setup.ps1`. It installs [pywebview](https://github.com/r0x0r/pywebview), creates `app\CrashReport\settings.ini`, links the app folder into Assetto Corsa (so changes need no copying) and makes the desktop icon. To build the exe: `pip install "pyinstaller==6.19.*" "pywebview==6.1"`, `python tools/collect_licenses.py`, `pyinstaller crashreport.spec`. A tag `vX.Y.Z` builds and publishes a release.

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
