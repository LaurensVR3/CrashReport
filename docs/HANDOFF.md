# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: not yet. `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | Z: mapped, `C:\Development\CrashReport` exists. App symlink: not yet. Claude Code/git: unknown |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs in `C:\Development\CrashReport\logs`, replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-11)
- Milestone M0 (recorder) is written, not yet run with the app loaded. Spikes S2 and S5 are blocked on the app symlink.
- Claude Code can now run AC offline on the dev PC (D15, `tools/ac_offline.ps1`). Tried without the app: practice and a race with 5 AI start, the drive click starts the race, screenshots work, AC closes and race.ini is restored.
- The dev PC has no app symlink yet. Creating it needs an admin Command Prompt (Claude Code is not admin).

## Next
1. Maintainer: create the app symlink on the dev PC (`docs/DEV_SANDBOX.md` step 8, admin Command Prompt). Keep the screen unlocked during Claude Code's AC runs.
2. Claude Code: run MT0 offline itself with `tools/ac_offline.ps1`, then `tools/log_summary.py` on the new logs; record S5 (and A12 to A14) with the `spike-report` skill; fix what broke.
3. Claude Code: AI race run for the offline part of MT2 (contacts between AI cars). Maintainer: the LFM race part of MT2. Then record S2.
4. Then stop and report on M0 as `docs/CLAUDE_CODE_PROMPT.md` asks. M1 waits for the maintainer's go.
