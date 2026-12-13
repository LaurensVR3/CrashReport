# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | AC on `D:\SteamLibrary`, CSP 0.2.11. Z: mapped. App: a plain copy in `apps\lua\CrashReport` (2026-12-11, same `CrashReport.lua` as the repo on 2026-12-13), not the symlink yet. Claude Code + git work (`safe.directory` set 2026-12-13). Replay autosave on (`replay\temp`, 10 per type) |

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

## Next (plan: spike S1 on the 17:31 T1 crash, then a player-crash finder; approved 2026-12-13)
1. Maintainer: replace the app copy on the rig with the symlink (disable mod "(Lua app) CrashReport" in CM, then as admin `mklink /D "D:\SteamLibrary\steamapps\common\assettocorsa\apps\lua\CrashReport" "\\Synology\home\Laurens\Development\CrashReport\app\CrashReport"`).
2. Built, not yet run: `app/CrashReport/director.lua` (replay mode, settings.ini `[DIRECTOR] frame/car_a/car_b`) and `tools/ac_offline.ps1 -Replay`. Run: set `[DIRECTOR] frame = 10917`, `car_a = 0`, `car_b = 10` in settings.ini (frame is a guess: race replay starting at 0, log frames continuing from qualifying), then `ac_offline.ps1 -Replay "$env:USERPROFILE\Documents\Assetto Corsa\replay\temp\AC_121226-175516_R_ks_mazda_mx5_cup_vhe_interlagos_acf_gp_lfm.acreplay" -AcDir D:\SteamLibrary\steamapps\common\assettocorsa -Track vhe_interlagos -Layout acf_gp_lfm -Seconds 150 -ShotEvery 3`. Maintainer is on RDP: try once; if AC fails or shows the wrong screen, run it at the rig. Check the shots and `C:\Development\CrashReport\director\*.jsonl`.
3. Then: record S1 (and S4 frame offset) with spike-report, D16 in DECISIONS, assumptions, MT3; then `tools/find_incidents.py` + test (plan step 6).
4. App layout for reports: use `ac.accessAppWindow` in replay mode instead of swapping ini files; the director log lists the window names.
