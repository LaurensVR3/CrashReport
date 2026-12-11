# Spikes

Order follows the milestones in `docs/SPEC.md`: S2 and S5 feed M0 (recorder), S7 and S4 feed M1, S1 and S3 feed M2. Run only the spikes the current milestone needs. Each ends with a filled Result block (use the `spike-report` skill). Stop after S1 to S5 and report which passed before building the rest. Never claim in-game behaviour works without the maintainer's pasted evidence.

## S1: Replay control from Lua
**Question:** Can the app, in replay mode, jump to time T, select a car, and switch to far chase (F1) and cockpit, with no manual input?
**How:** Read the CSP Lua definitions in `docs/ref/lua-sdk/`. Look at how LFM Auto Report behaves (reference only; do not copy code).
**Pass:** One scripted run shows both cars from both views.
**Fallback:** Emulated hotkeys from a helper process.
**Result:** _not run_

## S2: Contact logging
**Question:** Is `ac.onCarCollision` real (third-party summary only), and what does it pass: other car, speed, position?
**Pass:** A logged contact in a test race matches one the maintainer saw.
**Fallback:** Damage changes, or proximity plus a speed drop.
**Result:** BLOCKED (2026-12-11)
- What I tried: the M0 recorder (`app/CrashReport/CrashReport.lua`) registers `ac.onCarCollision(-1, ...)` and writes a `contact` line with the car's raw collision state. All-car samples (5/s) are the fallback data.
- Evidence: none from the game yet. Waiting for the maintainer to run `docs/MANUAL_TESTS.md` MT2 and paste back both `tools/log_summary.py` outputs plus the list of contacts they saw.
- API calls used: `ac.onCarCollision`, `ac.getCar(i).collidedWith`, `.collisionDepth`, `.collisionPosition`, `.damage`, `.isRemote` (all verified: found in docs/ref/lua-sdk, CSP 0.2.11). Unverified behaviour: whether it fires for remote cars online, and how `collidedWith` maps to a car index.
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: nothing yet; A6 stays "found in SDK, not tested".

## S3: Recording control
**Question:** Can Lua start, stop and name an OBS recording (obs-websocket v5, localhost)? Does the output path need setting per incident?
**Pass:** The recording file shows the pedal HUD, Realtime app and names over cars.
**Fallback:** A tiny helper process that talks to OBS.
**Result:** _not run_

## S4: Replay availability
**Question:** Does an autosaved online replay cover the full race and include the other cars, at the configured quality and size limit?
**Pass:** A full-race replay loads and shows other drivers.
**Result:** _not run_

## S5: File access from Lua
**Question:** Can the app create folders, write `report.md`/`report.json`, read `settings.ini`, and run in replay mode after the race?
**Pass:** A test package folder appears in the configured output directory.
**Result:** BLOCKED (2026-12-11)
- What I tried: the M0 recorder reads `settings.ini` from its own folder, creates `<output_dir>\logs` and writes a `.jsonl` file per session. This covers folder creation, file writing and reading settings; running in replay mode after the race is left for M2.
- Evidence: none from the game yet. Waiting for the maintainer to run `docs/MANUAL_TESTS.md` MT0 and paste back the folder listing, the status line and both summaries.
- API calls used: `ac.dirname`, `io.fileExists`, `ac.INIConfig.load` and `:get`, `ac.getFolder(ac.FolderID.Documents)`, `io.createDir` (verified: found in docs/ref/lua-sdk); `io.open` with `file:write/flush/close` and `os.date` (unverified: standard Lua, not in the SDK definitions; CSP's own CspDebug app calls `io.open` for reading).
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: nothing yet; A13 and A14 stay open until MT0.

## S7: What does a replay file contain?
**Question:** Does an AC replay file hold anything about damage or collisions, or only car positions and inputs? Can positions in a replay alone be used to detect contacts offline?
**How:** Inspect a real LFM replay next to the M0 log from the same race.
**Pass:** A clear yes/no for damage, collisions, and whether position data is good enough to reconstruct contacts.
**Result:** _not run_

## S6: Is it allowed?
**Question:** Does LFM allow a read-only Lua app on its servers? (Ask LFM. Also ask the LFM Auto Report author about sharing code.)
**Result:** _not asked_
