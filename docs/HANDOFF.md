# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | AC on `D:\SteamLibrary`, CSP 0.2.11. Z: mapped. App symlink: done (2026-12-13). Over Remote Desktop AC renders at 3840x2160. Claude Code + git work (`safe.directory` set 2026-12-13). Replay autosave on (`replay\temp`, 10 per type) |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs in `C:\Development\CrashReport\logs`, replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-13, sim rig)
- M0 done. Logs of the 2026-12-12 LFM sessions and their replays are in `Z:\CrashReport-recordings\lfm-2026-12\` (never commit them: real driver names). Online, contacts come from samples (S2).
- S1 and S3 PASSED: in replay mode the app plays each incident (every involved car chase then cockpit, reporter first, then top-down over the reporter) at x1 with the report layout, and OBS records each one in its own profile/collection (D18 to D20). OBS once changed the maintainer's own profile and scene positions; repaired and fixed (A18).
- Videos have AC's sound and the HUD sits top centre (D22); OBS saves one screenshot per view in `C:\Development\CrashReport\director\shots\`. The maintainer accepts the stock Realtime app (A20).
- M3 works end to end on the T1 crash: `C:\Development\CrashReport\2026-12-12_vhe_interlagos_race\346028-1 - #7 ... vs #11 ... - Lap 1.mp4` (1080p60 with sound; only the video, named for upload, D23; report data in `director\reports\`; validator OK). LFM deadline for that race: 2026-12-14 16:31 UTC.
- Desktop tool (M4, D26 to D29): the CrashReport icon on the desktop (icon drawn by `tools/icon.py`) opens one window (`tools/report_app.pyw`). It lists the races (from the race logs, 72 h window because settings.ini has `lfm_plus = true`), makes the videos of every race that needs them with one button (starts OBS in the tray if it is closed and closes it again; uses an open OBS and leaves it open), with progress and time left. Each video card is a checklist in LFM's form order: 1 Upload (YouTube, link field), 2 Report (copy buttons), 3 Done (Filed tick); link and tick are saved in the report data. Logic in `tools/races.py` and `tools/obs_control.py`. Tested on the rig 2026-12-13 by Claude Code, both with OBS closed and open: video made, the user's OBS and AC configs unchanged.
- Pieces (for debugging): `tools/find_incidents.py`, `tools/ac_offline.ps1 -Replay -Incidents -AppOutput`, `tools/make_package.py`.

- Published on GitHub 2026-12-13 (D30): https://github.com/LaurensVR3/CrashReport (public, MIT, issues on, templates for bugs and feedback). History rewritten before the first push: one real driver's name replaced, author email set to the GitHub noreply address (repo-local `git config user.email`, shared by both PCs through Z:). Backups of the old history: `C:\Development\CrashReport\crashreport-before-*.bundle` on the sim rig. Push with `git push` (gh is logged in on the rig as LaurensVR3).

## Next
1. Maintainer filed the T1 report with the desktop tool on 2026-12-13: lap, server and driver names were right (MT5 pass, A19 and A21 verified). Open: stewards' feedback on the video; MT7 feedback on the tool from real use after the next races.
2. Windows Firewall asked to allow "OBS Browser Page" when the tool started OBS (browser sources in the maintainer's own scenes); left for the maintainer to answer.
3. Claude Code: polish from MT7 feedback. Reports are filed from LFM's My Races page (https://lowfuelmotorsport.com/myaccount/myraces); the card's "Open My Races" button opens it.
