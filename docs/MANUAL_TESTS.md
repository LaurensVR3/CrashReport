# Manual tests

Claude Code cannot run AC. When a task needs one of these, ask the maintainer to run it and paste back the listed evidence.

## MT1: Preflight
1. Disable the pedal HUD app, start a session, open CrashReport.
2. Expect: preflight lists the missing app and refuses to record.
3. Enable it, turn off Names over cars, repeat. Expect: that is listed.
**Paste back:** screenshot of the preflight result.

## MT2: Contact logging (spike S2)
1. Offline session with AI cars. Cause three contacts: car-to-car, wall, and a light tap.
2. Open the contact log file.
**Paste back:** the log file and which contacts you saw. Do they match?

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
