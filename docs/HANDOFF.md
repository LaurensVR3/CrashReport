# Handoff

The repo lives on the share (Z:), so every PC sees the same files. Claude Code's own memory does not: it is stored per PC. This file carries the working state between the dev PC and the sim rig.

Claude Code reads this first in every session and rewrites **Now** and **Next** before it stops. Keep it short: what is true now, not a history (git log has that).

## Machines
| PC | Role | Set up |
| --- | --- | --- |
| Dev PC | Coding, Claude Code, offline tests | AC + CM + CSP 0.2.11. Git trusts the share (`safe.directory`). App symlink: done (2026-12-11). `tools/ac_offline.ps1` works here (16:9 screen) |
| Sim rig | Driving, real LFM races | AC on `D:\SteamLibrary`, CSP 0.2.11. Z: mapped. App symlink: done (2026-12-13). Over Remote Desktop AC renders at 3840x2160. Claude Code + git work (`safe.directory` set 2026-12-13). Replay autosave on (`replay\temp`, 10 per type). Hostname Laurens1700. Builds CrashReport.exe: PyInstaller 6.19 and pywebview in Python 3.13 (2026-12-14) |

Shared by both: the repo on Z:, `app/CrashReport/settings.ini` (git-ignored, read through the symlink).
Local to each PC: AC install, race logs and videos in `Documents\CrashReport` (as for users; settings.ini leaves `output_dir` empty since 2026-12-14), replays, Claude Code memory.
Recordings meant for Claude Code go to `Z:\CrashReport-recordings\` (outside the repo).

First time on a PC: `docs/DEV_SANDBOX.md` (step 8 for the app symlink). To use git there, the share must be trusted once:
`git config --global --add safe.directory '%(prefix)///Synology/home/Laurens/Development/CrashReport'`

## Now (2026-12-14, sim rig)
- M0 done. Logs of the 2026-12-12 LFM sessions and their replays are in `Z:\CrashReport-recordings\lfm-2026-12\` (never commit them: real driver names). Online, contacts come from samples (S2).
- S1 and S3 PASSED: in replay mode the app plays each incident (every involved car chase then cockpit, reporter first, then top-down over the reporter) at x1 with the report layout, and OBS records each one in its own profile/collection (D18 to D20, A18). Videos have AC's sound, HUD top centre (D22); OBS saves one screenshot per view in `<output_dir>\director\shots\`.
- Desktop tool (M4, D26 to D33): the window is a page in `tools/ui` shown by pywebview (D31), with a first-run setup wizard; users get one `CrashReport.exe` that installs itself and the in-game app (D32). Each video card: 1 Upload, 2 Report on LFM (copy buttons), 3 Filed, or "It was my fault" / "Racing incident" (D33).
- Top view (issue #2): the camera follows the replay frame AC draws, not the late one it reports (A27), and the app draws the names there itself (D34). Measured on recorded frames: cars and names within 2 to 4 px.
- Released **v0.0.2** 2026-12-14 (merged `gui-redesign` into `main`; tag built by `.github/workflows/release.yml`): https://github.com/LaurensVR3/CrashReport/releases/tag/v0.0.2. README screenshots re-rendered from `--demo` data (made-up drivers; the card's picture is the blurred Interlagos frame).
- Published on GitHub (D30): https://github.com/LaurensVR3/CrashReport. Backups of the pre-publication history: `C:\Development\CrashReport\crashreport-before-*.bundle` on the sim rig. Push with `git push` (gh is logged in on the rig as LaurensVR3). Work on `main` now.
- Output folder: since 2026-12-14 both PCs use `Documents\CrashReport`, like users (shared settings.ini, `output_dir` empty). The rig's data moved there from `C:\Development\CrashReport` (paths inside the report data rewritten); only the git history backups (`crashreport-before-*.bundle`) stay in `C:\Development\CrashReport`. The dev PC's old folder may have been deleted by the maintainer; nothing needed from it.
- Dev PC replay.ini has `MAX_SIZE_MB=26` (the wizard flags it); the rig's value is unknown (A22).

## Next
1. Maintainer: install v0.0.2 from the release (or `dist\CrashReport.exe`), "Record again" on the Zolder race and check MT7 steps 3a and 3b; then close issues #1 and #2.
2. Maintainer: MT9 (exe install, update, uninstall), MT8 (setup wizard) and the rest of MT7 when convenient. Paste back the results.
3. Open from before: stewards' feedback on the T1 video; Windows Firewall's "OBS Browser Page" prompt is the maintainer's to answer.
4. Claude Code: new issues; verify A22 (replay size AC/CM accept) with the rig's replay.ini.
