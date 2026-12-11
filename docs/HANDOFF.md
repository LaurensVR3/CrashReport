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

## Now (2026-12-11)
- M0 recorder works offline on the dev PC (spike S5 PASS). Claude Code runs AC itself with `tools/ac_offline.ps1` (D15); the app loads through the symlink.
- Fixed: `settings.ini` was ignored (AC INI format kept "output_dir " with the space as key); now parsed with `ac.INIFormat.Extended`. Session line records which settings file was used.
- S2 partly answered: one offline AI contact logged for both cars; `collidedWith` = other car index + 1.

## Next
1. Maintainer: on the sim rig, create the app symlink (`docs/DEV_SANDBOX.md` step 8) and do one LFM race (MT2 steps 3 to 4); copy the log to `Z:\CrashReport-recordings\` and list the contacts you saw.
2. Claude Code: more offline AI races to see wall contacts and more car pairs; then record S2 from the LFM log.
3. Then stop and report on M0 as `docs/CLAUDE_CODE_PROMPT.md` asks. M1 waits for the maintainer's go.
