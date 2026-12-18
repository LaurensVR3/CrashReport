# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | AC on `D:\SteamLibrary`, CSP 0.2.11. Z: mapped. App symlink: done (2026-12-13). Over Remote Desktop AC renders at 3840x2160. Claude Code + git work (`safe.directory` set 2026-12-13). Replay autosave on (`replay\temp`, 10 per type). Hostname Laurens1700. Builds CrashReport.exe: PyInstaller 6.19 and pywebview in Python 3.13 (2026-12-14) |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs and videos in `Documents\CrashReport` (as for users; settings.ini leaves `output_dir` empty since 2026-12-14), replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-18, sim rig)
- M0 done. Logs of the 2026-12-12 LFM sessions and their replays are in `Z:\CrashReport-recordings\lfm-2026-12\` (never commit them: real driver names). Online, contacts come from samples (S2).
- S1 and S3 PASSED: in replay mode the app plays each incident (every involved car chase then cockpit, reporter first, then top-down over the reporter) at x1 with the report layout, and OBS records each one in its own profile/collection (D18 to D20, A18). Videos have AC's sound, HUD top centre (D22); OBS saves one screenshot per view in `<output_dir>\director\shots\`.
- Desktop tool (M4, D26 to D36): a page in `tools/ui` shown by pywebview (D31), first-run wizard, `CrashReport.exe` that installs itself (D32), cards with Upload / Report / Filed or not reported (D33). Focus since 2026-12-15: best UI/UX, not minimal PoC (maintainer).
- Released in **v0.0.3** (2026-12-15, maintainer tested it on their PC): **Settings window** (D35) with Setup and Data tabs: space used, data folder (a new one starts fresh), keep times (videos 2 weeks, logs 1 week by default; `[DATA]` in settings.ini; `tools/cleanup.py` prunes when the window opens, never within the 72 h report window), "delete video when done" (Recycle Bin). `ac_offline.ps1` now deletes its replay copy in `Documents\Assetto Corsa\replay` after each run (they were never deleted, up to 2 GB each). **Uninstall** (D36) removes everything CrashReport made, restores OBS's websocket config, asks about logs/videos. Unit tests pass.
- Top view (issue #2): the camera follows the replay frame AC draws (A27) and the app draws the names itself (D34); measured on recorded frames: cars and names within 2 to 4 px.
- Released **v0.0.3** 2026-12-15: https://github.com/LaurensVR3/CrashReport/releases/tag/v0.0.3. README links the exe at the top (`releases/latest/download/CrashReport.exe`); screenshots in `docs/images` come from `python tools/readme_shots.py` (`--demo`, light, 2x). Also posted on Overtake (https://www.overtake.gg/downloads/crashreport-automated-ac-video-report-creation-for-lfm-stewarding.89824/); its BBCode is `docs/overtake-post.bbcode`, images load from the repo's `main`. Published on GitHub (D30); push with `git push` (gh is logged in on the rig as LaurensVR3). Work on `main`. Backups of the pre-publication history: `C:\Development\CrashReport\crashreport-before-*.bundle` on the rig.
- Output folder: both PCs use `Documents\CrashReport`, like users (shared settings.ini, `output_dir` empty). settings.ini is shared over Z:, so changing the data folder in Settings on one PC changes it for both.
- Dev PC replay.ini has `MAX_SIZE_MB=26` (the wizard flags it); the rig's value is unknown (A22).

- 2026-12-15 on the rig: `app/CrashReport/` (CrashReport.lua, manifest.ini, settings.example.ini) and settings.ini were found reverted to the Dec 11 version (commit 66a8220, no director) around 09:26, when MyHud was installed; cause unknown (asked the maintainer). Restored from git; settings.ini got `[DATA]` and `[DIRECTOR] desktop = 3` back. Its `output_dir` is `C:\Development\CrashReport` (today's Bikernieki races are there), not empty as before.
- D37: replay matching fixed for restarted races; the director stops at once if OBS is already recording or streaming.
- D39: Settings > Setup > Restore my Assetto Corsa settings (and an offer at start when a run left things changed).
- D40: in-tool update check from GitHub (built, unit tested, real GitHub answer read; the download and self-replace are untested until a v0.0.4 exists). CSP taskbar hidden during runs (D38).
- D41 built: CrashReport always records with its own OBS (junctions to the user's install, `%LOCALAPPDATA%\CrashReport\obs`, websocket 4460+); the user's OBS is never touched. Verified end to end on the rig, and MT13 passed (maintainer recorded in their own OBS meanwhile: "Seems fine").
- Maintainer asked to slow down: test before more features.
- First user feedback (Discord, 2026-12-15): thought CrashReport must run during the race. Docs now say it needn't: README step 1, Install step 5 and a new "Common questions" section; the Overtake text (`docs/overtake-post.bbcode`, also its outdated OBS/network spoiler, now D40/D41); the setup wizard and the empty race list say the window can be closed. In the exe since v0.0.5.
- D38: replay runs switch off every Python app and load Lua apps only from `apps\lua-crashreport-run` (a junction to CrashReport), so MyHud and other overlays are gone from videos; files restored after. Verified on the rig by an offline run (CSP log, AC log); MT11 for the videos themselves.
- 2026-12-18, maintainer feedback after more races. Built, not yet in an exe (v0.0.5 has none of it):
  - D42: the "portable OBS with a message to stop streaming" was CrashReport's own OBS, left recording after the maintainer closed AC mid-run (2026-12-17 20:31); the next race then failed with "OBS is already recording", and closing OBS showed OBS's "still currently active" question. Now one own OBS per race, and `ConfirmOnExit=false` in its config (tested: closes in 0.3 s while recording). The user's stream was never the problem.
  - D42: the race list shows `<track> - <LFM race id>` (no split).
  - D43: per race "Record this race", incidents left out before recording (Own fault / Racing incident), "Record again" per video card (the race-level one is gone). Checked with `--demo` screenshots and unit tests only; no real AC run yet.
  - VirusTotal on v0.0.5: 1 engine, Tamiza `ML:Win64/Generic.T5` (a machine-learning generic verdict, typical for PyInstaller one-file exes). Options given to the maintainer: false-positive report to the vendor, bootloader built from source in the release workflow, code signing (e.g. SignPath for OSS). Nothing changed yet.

## Next
0. Maintainer: test the 2026-12-18 batch from the repo (`pythonw tools\report_app.pyw`): MT14 (close AC halfway while streaming) and MT15 (per race, leave out, record one again). Paste back. Then decide: release v0.0.6 (tag push needs their OK) and what to do about the VirusTotal hit.
1. v0.0.5 released 2026-12-15. Maintainer: try the in-tool update from 0.0.4 to 0.0.5 (first real test of D40's download and self-replace); MT12 (restore after a stopped run) when convenient.
2. Maintainer: MT10 (Settings and keeping data) on the rig with real races, and MT9 steps 4 and 5 (the uninstall; A28 on the rig's OBS) if not covered by the v0.0.3 test. Paste back the results.
3. Maintainer, from before: MT7 steps 3a and 3b (now with a card's Record again); then close issues #1 and #2. MT8 when convenient.
4. Open from before: stewards' feedback on the T1 video; Windows Firewall's "OBS Browser Page" prompt is the maintainer's to answer.
5. Maintainer: paste the updated `docs/overtake-post.bbcode` into the Overtake page.
6. Claude Code: verify A22 (replay size AC/CM accept) with the rig's replay.ini; A31 (incident numbers stay stable).
