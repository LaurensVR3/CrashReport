# CrashReport: instructions for Claude Code

## Start and end of every session
Work moves between two PCs (dev PC and sim rig) that share this repo on Z:. Claude Code memory is per PC, so `docs/HANDOFF.md` is the shared state: read it first, and before you stop, update its **Now** and **Next** sections (and **Machines** if a PC's setup changed). Commit it with the rest of the work.

## What this is
An Assetto Corsa 1 app (Custom Shaders Patch, Lua) that builds LFM incident report packages automatically after a race. Read `docs/SPEC.md` first, then `docs/LFM_RULES.md`.

## Hard rules
- Never submit the LFM report form. Never decide fault; report text stays factual.
- The in-game logger is read-only: no inputs, no game memory access. The only network use allowed is obs-websocket on localhost (S3), and the desktop tool's update check and download from GitHub (D40, `tools/update.py`; maintainer 2026-12-15).
- The project is MIT. Before adding any dependency, check its license and record it in `docs/DEPENDENCIES.md`. Do not copy or link GPL code. Do not copy code from LFM Auto Report or Virtual Steward (licenses unknown); use them only as behavioural reference.
- Never invent CSP Lua API calls. Check every call against `docs/ref/lua-sdk/` (the definitions shipped with CSP). Anything unverified gets a `TODO(verify)` comment.
- You may run Assetto Corsa only offline, on the PC you run on, and only through `tools/ac_offline.ps1` (D15). Never join a server or start AC another way: the race.ini CM leaves behind can point at an LFM server. Claim only what the run's evidence shows (screenshots, CSP log, race logs). For online races, driving, and anything the maintainer must judge, give a check from `docs/MANUAL_TESTS.md` and wait for the pasted result. Screenshots and the drive click need the screen unlocked; if a shot shows the lock screen, say so.

## YAGNI
Build the smallest thing that works. No installer, no settings screen, no automatic upload, no blue-flag mode, no abstractions for later. Configuration is `settings.ini`; the in-game status is one `ui.text` line. Exception asked by the maintainer (2026-12-13, D26 to D28; new look 2026-12-14, D31): one desktop window (`tools/report_app.pyw`, a page in `tools/ui` shown by pywebview) that makes the videos and helps the user upload them by hand to YouTube and fill in LFM's form, plus its first-run setup wizard (checks with one-click fixes, LFM or LFM+) and a Settings window (D35: Setup and Data tabs, keep times for logs and videos); and for users one `CrashReport.exe` (D32) that installs itself and the in-game app, with an uninstall that removes everything it made (D36). Since 2026-12-15 the desktop window's focus is the best UI/UX, not the smallest PoC (maintainer). The page never talks to the network and no web server runs. Add something only when a milestone in `docs/SPEC.md` needs it.

## Workflow
1. Plan mode first.
2. Milestone M0 is the recorder (see `docs/SPEC.md`): a minimal in-game logger that writes raw race data to disk. Build it first and stop. The maintainer will record real races and put the logs and replays in a dev sandbox.
3. Later milestones work offline on those recordings. Do the spikes in `docs/SPIKES.md` as each milestone needs them; record each result in the spike's Result block.
4. Build per `docs/SPEC.md`, in small commits.
4. Record unresolved questions and assumptions in `docs/ASSUMPTIONS.md` instead of asking, unless you are blocked.
5. Use the `license-check` and `spike-report` skills in `.claude/skills/`.

## Layout
- `app/CrashReport/`: the CSP Lua app (manifest.ini, CrashReport.lua, settings.example.ini)
- `docs/`: spec, rules, spikes, decisions, tests
- `schemas/`: JSON schemas for the M0 race log, the contact log and the report
- `tools/validate_package.py`: checks an incident video and its report data against the LFM rules (dev tool)
- `tools/log_summary.py`: summarises an M0 race log (dev tool)
- `tests/`: fixtures and tests for the validator and any pure Lua logic

## Commands
- Validate an incident: `python3 tools/validate_package.py <report.json> [--blue-flag]` (report data in `<output_dir>\director\reports\`)
- Run tests: `python3 -m unittest discover -s tests`
- Summarise a race log: `python3 tools/log_summary.py <log.jsonl>`
- Find the player's incidents in a race log: `python3 tools/find_incidents.py <log.jsonl> [-o incidents.json]`
- Build report packages after a director run: `python3 tools/make_package.py <incidents.json> <director.jsonl> [--lfm-plus]`
- The maintainer's tool: the desktop icon (`powershell -ExecutionPolicy Bypass -File tools\setup.ps1` installs pywebview, creates the icon, links the app into AC and creates settings.ini), or `pythonw tools\report_app.pyw`. `--demo` shows made-up races (screenshots, no AC or OBS touched). The page is `tools/ui/` (index.html, app.css, app.js); its calls go to `tools/app_api.py`; the logic is in `tools/races.py`, `tools/obs_control.py`, `tools/checks.py` (setup wizard) and `tools/cleanup.py` (keep times, uninstall's data removal).
- README screenshots: `python tools/readme_shots.py [name ...]` (demo data, writes `docs/images/*.png`; screen unlocked). The Overtake page's text is `docs/overtake-post.bbcode`.
- Build CrashReport.exe (D32): `python tools/collect_licenses.py` then `pyinstaller crashreport.spec` (needs `pip install "pyinstaller==6.19.*"`); file locations for repo and exe are in `tools/paths.py`, self-install in `tools/install.py`. A release: set the version in `tools/version.py` and `app/CrashReport/manifest.ini`, then push tag `vX.Y.Z`; `.github/workflows/release.yml` builds and publishes it (ask the maintainer before pushing a tag).
- Run AC offline and collect evidence: `powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 -Session race -Ai 5 -Seconds 150 -DriveAt 50` (output in `Documents\CrashReport\runs\<timestamp>`)
- AC on the dev PC and the sim rig loads `app/CrashReport` straight from the share through a symlink (`docs/DEV_SANDBOX.md` step 8): no copying after changes. Race logs from the rig arrive in `Z:\CrashReport-recordings\`.

## Definition of done for a feature
- Matches the relevant `LFM_RULES.md` ids and a validator check exists for it.
- Has a manual test in `docs/MANUAL_TESTS.md` if it touches the game.
- Dependencies recorded; decisions recorded in `docs/DECISIONS.md`.
