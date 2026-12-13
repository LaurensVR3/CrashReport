# Manual tests

Claude Code can run AC offline itself with `tools/ac_offline.ps1` (D15): offline parts of a test (MT0, the AI part of MT2) it runs and checks on its own. Anything online, anything that needs someone driving, and anything that needs judging by eye stays with the maintainer: ask them to run it and paste back the listed evidence.

## MT1: Preflight
1. Disable the pedal HUD app, start a session, open CrashReport.
2. Expect: preflight lists the missing app and refuses to record.
3. Enable it, turn off Names over cars, repeat. Expect: that is listed.
**Paste back:** screenshot of the preflight result.

## MT0: Recorder writes a log (spike S5)
1. Make sure the app symlink exists on the PC you drive on (`docs/DEV_SANDBOX.md` step 8).
2. In CM, start an offline Practice session, any car and track. Do not open the CrashReport window. Drive about one minute, then quit to CM.
3. Start a second offline Practice session. Open the CrashReport window (app bar on the right side of the screen). Note the status line. Drive about one minute, then quit.
4. Look in `C:\Development\CrashReport\logs` on that PC. There should be two `.jsonl` files. If they are in `Documents\CrashReport\logs` instead, `settings.ini` was not read: say so. On the sim rig, copy them to `Z:\CrashReport-recordings\`.
5. Run `python tools/log_summary.py <file>` on each (or tell Claude Code where they are on Z:).
**Paste back:** the folder listing with file sizes, the status line text from step 3 (or a screenshot), and both summaries. If there is no file, paste the status line and `Documents\Assetto Corsa\logs\custom_shaders_patch.log` lines that mention CrashReport.

## MT2: Contact logging (spike S2)
1. Offline Race with at least 3 AI cars. During the race cause, and note the lap and rough time of: one car-to-car contact, one wall contact, one light tap. Finish or quit.
2. Run `python tools/log_summary.py <file>` on the newest log.
3. Then one real LFM race (or practice) with other drivers. Note any contacts you have or see, with lap and rough time.
4. Run the summary on that log too.
**Paste back:** both summaries and your list of contacts. Do the logged contacts match what you saw? Are other drivers' contacts in the online log (`remote True`)?

## MT3: Replay control (spike S1)
Claude Code runs this itself with `tools/ac_offline.ps1 -Replay` (spike S1 passed). What stays manual is judging by eye:
1. Run the replay command from `docs/HANDOFF.md` (with `-Incidents`) and do not use the PC while it runs (AC must stay in front).
2. Watch the four views.
**Paste back:** yes/no for each: steering wheel visible and not locked in both cockpit views; names over cars visible; pedals, HUD and standings app visible and legible.

## MT4: Recording (spike S3)
Claude Code runs the capture itself (`[OBS] record = true`, replay command in `docs/HANDOFF.md`); the video lands in `C:\Development\CrashReport\videos\`.
1. Watch the newest video.
**Paste back:** yes/no: sound plays and sounds right (the replay is stepped per frame), pedal HUD, HUD, Realtime app (selected car highlighted; A20) and driver names visible and legible throughout; wheel visible and not locked in every cockpit view; anything that looks wrong. Also: is your own OBS setup (scenes, canvas) as you left it?
**Result (2026-12-13, maintainer, T1 crash video):** pass: "the video is good", audio good. Shared with fellow stewards for feedback.

## MT5: Package
Claude Code builds it (`tools/make_package.py`, see `docs/HANDOFF.md`); the first one is the T1 crash video in `C:\Development\CrashReport\2026-12-12_vhe_interlagos_race\` on the sim rig.
1. File the report (or open the form) for that race with the video and the lines `make_package.py` printed.
**Paste back:** is the file name right as an upload title (server number as LFM shows it?), is the lap number the one LFM's form expects (A19), and do the names match the opponent dropdown exactly.

**Result (2026-12-13): PASS.** The maintainer filed the T1 report with the desktop tool: lap 1 correct, server 346028-1 correct, driver names match LFM's dropdown.

## MT7: Desktop tool
After one or more LFM races on the rig: double-click the CrashReport icon on the desktop (OBS may be open or closed).
1. Press "Make report videos" and leave the PC alone until it says done.
2. On a video card, follow steps 1 to 3: upload with "Upload to YouTube" (or LFM's own upload), paste the link, fill LFM's form with the Copy buttons, tick "Filed on LFM".
3. Close and reopen the tool: the link and the tick are still there.
**Paste back:** what was unclear or slow, anything you had to type or look up that the tool could have given you, whether lap (A19) and server (A21) matched LFM, and whether the names match LFM's dropdown.

## MT6: Rules acceptance
Compare the first real package against LFM's example report video. List any rule from `docs/LFM_RULES.md` that is not met.
