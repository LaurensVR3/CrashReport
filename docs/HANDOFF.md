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

## Next
1. Maintainer: replace the app copy on the rig with the symlink (`docs/DEV_SANDBOX.md` step 8), so code changes reach the rig. Note incidents (session, lap, rough time, who) in future races: each one is a test case.
2. M1 (analysis) waits for the maintainer's go. Detector from samples: damage jump on two cars in the same sample within a few metres. Test inputs: the two Dec 12 race logs (66 and 68 damage jumps) and the Pau log.
3. Spike S4 before M2: whether the race replay's frames start at 0 while the race log continues from qualifying (A12).
