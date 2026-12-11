# Manual tests

Claude Code cannot run AC. When a task needs one of these, ask the maintainer to run it and paste back the listed evidence.

## MT1: Preflight
1. Disable the pedal HUD app, start a session, open CrashReport.
2. Expect: preflight lists the missing app and refuses to record.
3. Enable it, turn off Names over cars, repeat. Expect: that is listed.
**Paste back:** screenshot of the preflight result.

## MT0: Recorder writes a log (spike S5)
1. Copy the app into AC (Z: is a network share, so no link; repeat after every change):
   `robocopy Z:\CrashReport\app\CrashReport "C:\Program Files (x86)\Steam\steamapps\common\assettocorsa\apps\lua\CrashReport" /E`
   The copy includes `settings.ini`, which sets `output_dir`. On the dev PC logs go to `C:\Development\CrashReport\logs`. Without `settings.ini` they go to `Documents\CrashReport\logs`.
2. In CM, start an offline Practice session, any car and track. Do not open the CrashReport window. Drive about one minute, then quit to CM.
3. Start a second offline Practice session. Open the CrashReport window (app bar on the right side of the screen). Note the status line. Drive about one minute, then quit.
4. Look in `<output_dir>\logs` (dev PC: `C:\Development\CrashReport\logs`). There should be two `.jsonl` files. If they are in `Documents\CrashReport\logs` instead, `settings.ini` was not read: say so.
5. Run `python tools/log_summary.py <file>` on each.
**Paste back:** the folder listing with file sizes, the status line text from step 3 (or a screenshot), and both summaries. If there is no file, paste the status line and `Documents\Assetto Corsa\logs\custom_shaders_patch.log` lines that mention CrashReport.

## MT2: Contact logging (spike S2)
1. Offline Race with at least 3 AI cars. During the race cause, and note the lap and rough time of: one car-to-car contact, one wall contact, one light tap. Finish or quit.
2. Run `python tools/log_summary.py <file>` on the newest log.
3. Then one real LFM race (or practice) with other drivers. Note any contacts you have or see, with lap and rough time.
4. Run the summary on that log too.
**Paste back:** both summaries and your list of contacts. Do the logged contacts match what you saw? Are other drivers' contacts in the online log (`remote True`)?

## MT3: Replay control (spike S1)
1. Load a saved replay with at least two cars.
2. Trigger the director for one contact.
**Paste back:** screen recording or screenshots of each view in order: standings, chase A, chase B, cockpit A, cockpit B.

## MT4: Recording (spike S3)
1. Start OBS with obs-websocket enabled. Run one incident capture.
**Paste back:** the video file, and whether the pedal HUD, Realtime app and driver names are visible throughout.

## MT5: Package
1. Run one full post-race run on a real LFM replay.
2. Run `python3 tools/validate_package.py <package_dir>`.
**Paste back:** validator output and the folder listing.

## MT6: Rules acceptance
Compare the first real package against LFM's example report video. List any rule from `docs/LFM_RULES.md` that is not met.
