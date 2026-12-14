# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | AC on `D:\SteamLibrary`, CSP 0.2.11. Z: mapped. App symlink: done (2026-12-13). Over Remote Desktop AC renders at 3840x2160. Claude Code + git work (`safe.directory` set 2026-12-13). Replay autosave on (`replay\temp`, 10 per type). Hostname Laurens1700. Builds CrashReport.exe: PyInstaller 6.19 and pywebview in Python 3.13 (2026-12-14) |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs in `C:\Development\CrashReport\logs`, replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-14, dev PC)
- M0 done. Logs of the 2026-12-12 LFM sessions and their replays are in `Z:\CrashReport-recordings\lfm-2026-12\` (never commit them: real driver names). Online, contacts come from samples (S2).
- S1 and S3 PASSED: in replay mode the app plays each incident (every involved car chase then cockpit, reporter first, then top-down over the reporter) at x1 with the report layout, and OBS records each one in its own profile/collection (D18 to D20). OBS once changed the maintainer's own profile and scene positions; repaired and fixed (A18).
- Videos have AC's sound and the HUD sits top centre (D22); OBS saves one screenshot per view in `C:\Development\CrashReport\director\shots\`. The maintainer accepts the stock Realtime app (A20).
- M3 works end to end on the T1 crash: `C:\Development\CrashReport\2026-12-12_vhe_interlagos_race\346028-1 - #7 ... vs #11 ... - Lap 1.mp4` (1080p60 with sound; only the video, named for upload, D23; report data in `director\reports\`; validator OK). LFM deadline for that race: 2026-12-14 16:31 UTC.
- Desktop tool (M4, D26 to D29): the CrashReport icon on the desktop (icon drawn by `tools/icon.py`) opens one window (`tools/report_app.pyw`). It lists the races (from the race logs, 72 h window because settings.ini has `lfm_plus = true`), makes the videos of every race that needs them with one button (starts OBS in the tray if it is closed and closes it again; uses an open OBS and leaves it open), with progress and time left. Each video card is a checklist in LFM's form order: 1 Upload (YouTube, link field), 2 Report (copy buttons), 3 Done (Filed tick); link and tick are saved in the report data. Logic in `tools/races.py` and `tools/obs_control.py`. Tested on the rig 2026-12-13 by Claude Code, both with OBS closed and open: video made, the user's OBS and AC configs unchanged. (That was the tkinter window, still on `main`; its look is replaced on `gui-redesign`, below.)
- Pieces (for debugging): `tools/find_incidents.py`, `tools/ac_offline.ps1 -Replay -Incidents -AppOutput`, `tools/make_package.py`.

- Published on GitHub 2026-12-13 (D30): https://github.com/LaurensVR3/CrashReport (public, MIT, issues on, templates for bugs and feedback). History rewritten before the first push: one real driver's name replaced, author email set to the GitHub noreply address (repo-local `git config user.email`, shared by both PCs through Z:). Backups of the old history: `C:\Development\CrashReport\crashreport-before-*.bundle` on the sim rig. Push with `git push` (gh is logged in on the rig as LaurensVR3).

- New desktop window (D31), on branch `gui-redesign` (not merged, not pushed; the shared repo on Z: has it checked out, so the rig's desktop icon opens the new window too): a page in `tools/ui` shown by pywebview (WebView2), bridge `tools/app_api.py`, first-run setup wizard `tools/checks.py`. Light/dark follows Windows. No web server (checked: the process holds no TCP connection). `setup.ps1` installs pywebview. Tested on the dev PC: unit tests, every state rendered in Edge with `--demo` data (light, dark, 960x640), the real window opened with `--demo`. Not tested yet: a real recording and filing with the new window (MT7), the wizard's Fix buttons on a real PC (MT8), dark mode in the real window.
- CrashReport.exe (D32), also on `gui-redesign`: `crashreport.spec` builds one 16 MB exe (PyInstaller) that installs itself to `%LOCALAPPDATA%\Programs\CrashReport` with icons and an Installed apps entry, copies the Lua app into AC (a linked app folder, as on both our PCs, is left alone), and uninstalls (`--uninstall`). Tested on the dev PC 2026-12-14: build, `--check-bundle`, `--demo`, a full install from the scratchpad copy (icons, registry entry, window with the real races) and uninstall (everything gone except `Documents\CrashReport`; the dev symlink kept). First release **v0.0.1** published 2026-12-14 from `gui-redesign` (pushed) by `.github/workflows/release.yml`: https://github.com/LaurensVR3/CrashReport/releases/tag/v0.0.1 (13 MB exe + licenses); the README's Download link gets it. `main` is still the old tkinter version.
- 2026-12-14: the maintainer raced with v0.0.1's window ("90% satisfied") and filed GitHub issues #1 and #2. Fixed on `gui-redesign`, not released yet: #1, a card can be marked "It was my fault" or "Racing incident" and then counts as done (D33); #2 (cars doubled in the top view) fixed in `director.lua`: the top camera was one replay frame behind the cars for one update after each frame change (A27, measured; re-recorded offline on this PC, Laurens1700, the one with AC on D:). In the top view the app now draws the names itself (D34): CSP's tags sat on the late position and jumped. Today's Zolder video was made before the fix: "Record again" redoes it.
- Dev PC replay.ini has `MAX_SIZE_MB=26` (the wizard flags it); the rig's value is unknown (A22).

## Next
1. Maintainer: a test build with both fixes is `Z:\CrashReport\dist\CrashReport.exe` (still says 0.0.1; built on the rig 2026-12-14 16:40, `--check-bundle` OK). Run it to update the installed copy, then the full flow. Or watch the fixed top view (`C:\Development\CrashReport\videos\2026-12-14 16-35-26.mp4`, a test recording of the top view only) or press "Record again" on the Zolder race; MT7 steps 3a and 3b. Then close issues #1 and #2.
2. Maintainer on the rig: MT9 (the exe: install, update, uninstall; delete the dev app link first and relink with setup.ps1 after, as MT9 says), MT8 (setup wizard) and the rest of MT7. Paste back the results and screenshots.
3. After that: merge to main, the next release is a tag after v0.0.1, e.g. v0.0.2 with the fixes for #1 and #2 (ask first). To go back to the old window meanwhile: `git checkout main`.
4. Open from before: stewards' feedback on the T1 video; Windows Firewall's "OBS Browser Page" prompt is the maintainer's to answer.
5. Claude Code: polish from MT7/MT8/MT9 feedback and new issues; verify A22 (replay size AC/CM accept) with the rig's replay.ini.
