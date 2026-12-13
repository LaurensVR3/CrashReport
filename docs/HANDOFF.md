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
- Flow for a race, all on the rig:
  1. `python tools/find_incidents.py <race log> -o <incidents.json>`
  2. `powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 -Replay <race .acreplay> -Incidents <incidents.json> -AcDir D:\SteamLibrary\steamapps\common\assettocorsa -Track vhe_interlagos -Layout acf_gp_lfm -Seconds 600 -ShotEvery 30` (about 100 s per incident; do not use the PC meanwhile)
  3. `python tools/make_package.py <incidents.json> C:\Development\CrashReport\director\<newest>.jsonl`
  T1 crash: log `20261212-173151_vhe_interlagos_s1.jsonl`, replay `Documents\Assetto Corsa\replay\temp\AC_121226-175516_R_ks_mazda_mx5_cup_vhe_interlagos_acf_gp_lfm.acreplay`.

## Next
1. Maintainer: MT4 passed (video and audio good, 2026-12-13); the video is with fellow stewards for feedback. Still open: file it (MT5: lap number A19, server number A21).
   Wait for the stewards' feedback before changing the video.
2. Claude Code (proposed to the maintainer, not yet approved): one command after a race, `tools\\make_videos.ps1`: newest log, matching replay (first saved after the log's start), incidents, recording, named videos; A19 lap numbering once the maintainer confirms; larger name tags if wanted (`ui.onDriverNameTag`, verify); turn numbers (A2) later.
