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
- M0 recorder works online. Logs of four LFM sessions (Interlagos, 2026-12-12, 24 and 18 cars) plus one practice, and the four Dec 12 replays, are in `Z:\CrashReport-recordings\lfm-2026-12\`. No logs exist for the LFM races of Dec 10 and Dec 11 19:32/19:55 (replays only).
- Spike S2 recorded as FAIL for the callback online: `ac.onCarCollision` never names the other car online, misses remote car-to-car contacts and calls the player's car-to-car hits "track". Remote damage and positions are synced, so contacts are found from samples (damage jump plus a car within a few metres). SPEC and A6 updated. M0 is done.
- The player's one logged car-to-car incident, race 17:31, lap 1, 163.9 to 167.5 s (#11, then #4 and #13), is the turn-1 crash the maintainer remembers: the first ground-truth incident for M1 tests. They are not sure about other incidents.
- Offline AI log for tests: `Z:\CrashReport-recordings\offline-ai\` (Pau, 11 AI).

## Next
- Spikes S1 and S3 PASSED on the rig (2026-12-13). The app opens the replay, shows each involved car (chase, then cockpit, car by car; reporter first), then a top-down view over the reporter, and OBS records it: `C:\Development\CrashReport\videos\2026-12-13 17-51-29.mp4` (1920x1080 60 fps, 90.9 s, T1 crash, cars 0, 10, 4, 12). The maintainer confirmed the wheel is visible and liked the top view.
- OBS (D19, A18): runs in its own CrashReport profile and scene collection. Two earlier runs changed the maintainer's own OBS profile and scene positions; repaired and checked (see S3). Ask the maintainer to confirm their OBS looks right.
1. Maintainer: watch the video (MT4); say if name tags or apps should be bigger.
2. Claude Code next: the director takes frame and cars from `tools/find_incidents.py` output (one video per incident) instead of `[DIRECTOR]`; then the package (M3: report.md/json per incident, validator); larger name tags if wanted (`ui.onDriverNameTag` tweaks).
- Replay command: `powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 -Replay "$env:USERPROFILE\Documents\Assetto Corsa\replay\temp\AC_121226-175516_R_ks_mazda_mx5_cup_vhe_interlagos_acf_gp_lfm.acreplay" -AcDir D:\SteamLibrary\steamapps\common\assettocorsa -Track vhe_interlagos -Layout acf_gp_lfm -Seconds 100 -ShotEvery 3`
