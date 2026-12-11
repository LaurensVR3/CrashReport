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
- Evidence: partial, from Claude Code's offline run (2026-12-11, 5 AI, player car standing on the grid). The callback fired for one car-to-car contact at 69.7 s and wrote a line for both cars: car 0 `collided_with` 6 and car 5 `collided_with` 1, depth 0.033. So `collidedWith` is the other car's index + 1 (0 = track), from this one pair. Not yet seen: a wall contact, a contact the maintainer saw happen, remote cars online. Still needed: `docs/MANUAL_TESTS.md` MT2 step 3 to 4 (one LFM race), pasting back the summary and the contacts they saw.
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
**Result:** PASS (2026-12-11), for the M0 recorder. Running in replay mode after the race is not tested yet (M2).
- What I tried: Claude Code ran AC offline on the dev PC with `tools/ac_offline.ps1` (D15), the app loaded through the share symlink: a 5-AI race (180 s) and three short practice runs. The CrashReport window was never opened.
- Evidence: game runs on the dev PC. CSP log: "Lua: <App: CrashReport> loaded and ready to run" via the symlink. Race log `20261211-155921_ks_vallelunga_s0.jsonl` (494 KB): 6 cars, 866 samples at 5.0/s, no gaps, 2 contacts. The first runs wrote to `Documents\CrashReport\logs`: `settings.ini` was found but `output_dir` came back empty, because the Default (AC) INI format keeps the space before `=` in the key. Loading it with `ac.INIFormat.Extended` fixed it: the last practice run wrote `C:\Development\CrashReport\logs\20261211-160632_ks_vallelunga_s0.jsonl`. The session line now records `config.path`, `config.found` and `config.output_dir`.
- API calls used: `ac.dirname`, `io.fileExists`, `ac.INIConfig.load` with `ac.INIFormat.Extended`, `:get`, `ac.getFolder(ac.FolderID.Documents)`, `io.createDir` (verified: found in docs/ref/lua-sdk, and seen working in game); `io.open` with `file:write/flush/close`, `os.date` (not in the SDK definitions, seen working in game).
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: A12, A13 and A14 verified. `settings.ini` must be parsed in the CSP (Extended) format. MT0 on the sim rig is still worth one run there (other PC, same symlink setup).

## S7: What does a replay file contain?
**Question:** Does an AC replay file hold anything about damage or collisions, or only car positions and inputs? Can positions in a replay alone be used to detect contacts offline?
**How:** Inspect a real LFM replay next to the M0 log from the same race.
**Pass:** A clear yes/no for damage, collisions, and whether position data is good enough to reconstruct contacts.
**Result:** _not run_

## S6: Is it allowed?
**Question:** Does LFM allow a read-only Lua app on its servers? (Ask LFM. Also ask the LFM Auto Report author about sharing code.)
**Result:** _not asked_
