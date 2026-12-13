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
- End of the day, one step (D24, D25): double-click `CrashReport videos.cmd` (repo root) with OBS open. For every race not processed yet and still inside LFM's report window it finds the autosaved race replay and the incidents, records them (one AC launch per race) and leaves `<server> - #N A vs #N B - Lap n.mp4` per incident in `C:\Development\CrashReport\<date>_<track>_race\`, printing lap, everyone involved and the deadline; then marks the race (`director\<log>.processed`). Tested on the rig 2026-12-13 on both Dec 12 races (13:31 no incidents, 17:31 recorded in 112 s; a second run found nothing left); OBS and AC configs unchanged. `-Log <file>` redoes one race.
- Pieces (for debugging): `tools/find_incidents.py`, `tools/ac_offline.ps1 -Replay -Incidents -AppOutput`, `tools/make_package.py`.

## Next
1. Maintainer: MT4 passed (video and audio good, 2026-12-13); the video is with fellow stewards for feedback. Still open: file it (MT5: lap number A19, server number A21).
   Wait for the stewards' feedback before changing the video.
2. Claude Code: wait for the stewards' feedback on the T1 video; then MT5b after the next real race (first run of the one step on fresh data). Larger name tags only if asked.
