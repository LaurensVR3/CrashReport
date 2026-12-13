# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | Z: mapped, `C:\Development\CrashReport` exists. App symlink: not yet. Claude Code/git: unknown |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs in `C:\Development\CrashReport\logs`, replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-13)
- M0 recorder works offline on the dev PC (spike S5 PASS). Claude Code runs AC itself with `tools/ac_offline.ps1` (D15); the app loads through the symlink.
- S2 offline part answered (Pau, 11 AI, 2026-12-13): 75 contacts, 24 car-to-car from 6 pairs and 51 with the track. `collidedWith` = other car index + 1 on every pair; callback fires once per contact start; damage in the contact line lags, take it from later samples. Log copied to `Z:\CrashReport-recordings\offline-ai\`. S2 stays BLOCKED until one LFM race (a contact the maintainer saw, remote cars).
- Driving starts only when AC opens in front. Under `claude rc` (VS Code in front) it opened behind and ignored the drive click; from a terminal in front it worked first time. The player car never drives (no inputs), so offline contacts are AI-only.
- Pau (`-Track tmm_pau -Layout ''`, 34 pit boxes, walls close) is the track to use; `-Layout ''` needs `-Command`, see the script header.

## Next
1. Maintainer: on the sim rig, create the app symlink (`docs/DEV_SANDBOX.md` step 8) and do one LFM race (MT2 steps 3 to 4); copy the log to `Z:\CrashReport-recordings\` and list the contacts you had or saw (lap, rough time, who).
2. Claude Code: with that log, record S2 (PASS or not, remote cars yes or no). M0 is then done.
3. M1 (analysis) waits for the maintainer's go. The Pau log is a ready test input for it.
