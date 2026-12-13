# Spikes

Order follows the milestones in `docs/SPEC.md`: S2 and S5 feed M0 (recorder), S7 and S4 feed M1, S1 and S3 feed M2. Run only the spikes the current milestone needs. Each ends with a filled Result block (use the `spike-report` skill). Stop after S1 to S5 and report which passed before building the rest. Never claim in-game behaviour works without the maintainer's pasted evidence.

## S1: Replay control from Lua
**Question:** Can the app, in replay mode, jump to time T, select a car, and switch to far chase (F1) and cockpit, with no manual input?
**How:** Read the CSP Lua definitions in `docs/ref/lua-sdk/`. Look at how LFM Auto Report behaves (reference only; do not copy code).
**Pass:** One scripted run shows both cars from both views.
**Fallback:** Emulated hotkeys from a helper process.
**Result:** PASS (2026-12-13)
- What I tried: `app/CrashReport/director.lua`, loaded by `CrashReport.lua` in replay-only mode when settings.ini has `[DIRECTOR] frame >= 0`. It waits 5 s, then plays frames `frame - lead_in` to `frame + tail` four times: chase camera 2 on car A, on car B, cockpit on car A, on car B. It sets the frame every update with `ac.setReplayPosition(start + elapsed / frameMs)` (x1 from real time), focuses with `ac.focusCar`, sets the camera with `ac.setCurrentCamera` / `ac.setCurrentDrivableCamera(Chase2)`, and logs requested vs read-back values. Claude Code opened the real LFM race replay `AC_121226-175516_R_...` (2026-12-12 17:31, 18 cars) with `tools/ac_offline.ps1 -Replay` (D16) on the sim rig, over Remote Desktop (AC at 3840x2160), on the T1 crash the maintainer confirmed (frame 10853, car 0 vs car 10).
- Evidence (Claude Code's runs on the sim rig; screenshots and director logs in `C:\Development\CrashReport\runs\` and `\director\`):
  - Run 20261213_171022: all four steps read back the requested car and camera 0.5 s in (`ok: true`); each step played frames 10453 to 11119 in 10.0 s of real time (x1, 15 ms frames). Screenshots at the crash moment show turn 1 at Interlagos with the pack: chase camera on #7 (87 km/h) and on #11 (102 km/h), then cockpit views. The replay holds 93,562 frames, matching the race log's last frame 93,560.
  - Run 20261213_171919 (with the report view, D18): same result, and AC reported `driverNamesShown` true and `hideSteeringWheel` false, `ac.setCurrentDesktop(1)` returned true (only that desktop's one app visible). Its screenshots show other windows (the maintainer was using the PC), so names and wheel are not yet seen on screen.
  - Run 20261213_173325 (all four involved cars 0, 10, 4, 12; 1920x1080 window; scripted report desktop): 8 of 8 views read back correctly; only Realtime, Essentials and Pedals visible, at the written positions and scales. Screenshots show the window at 1080p, the layout, names over cars above the cars (small), the chase view on #4 with sparks at the contact, and the player's cockpit with what looks like the wheel rim (to be judged in MT3). Other windows partly covered AC in some shots: the window is not kept on top.
  - Run 20261213_173821: added a top-down view (R11, optional) with `ac.grabCamera`: camera above the middle of the involved cars, looking down, reporter's heading up, height from their spread (67 m here). Check `ok: true`, camera mode 6 (free); the screenshot shows the T1 pack from above with name tags. After the last view the director holds the last frame, and the script stops the run when the director logs `done` (107 s instead of the full timeout).
  - The SDK in docs/ref/lua-sdk is newer than the rig's CSP runtime: `sim.currentDesktop` raised "struct state_sim has no member named currentDesktop". Optional fields are now read through pcall.
- API calls used, all found in docs/ref/lua-sdk/ac_apps/lib.lua and seen working in game: `ac.setReplayPosition`, `ac.focusCar`, `ac.setCurrentCamera`, `ac.setCurrentDrivableCamera`, `ac.setCurrentDesktop`, `ac.getAppWindows`, `ac.error`, `ac.grabCamera` (`.transform.position/.look/.up`, `.fov`, `:active()`, `:dispose()`), `sim.replayFrames`, `.replayCurrentFrame`, `.replayFrameMs`, `.isReplayOnlyMode`, `.focusedCar`, `.cameraMode`, `.driveableCameraMode`, `.hideSteeringWheel`, `.driverNamesShown`. In the SDK but missing at runtime: `sim.currentDesktop`.
- Not covered: the TAB standings overlay (no API; R5 is met by a standings app visible all the time), whether the cockpit wheel looks right (MT3, by eye), recording (S3).
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: A15 to A17 added. No helper process needed for replay control (D8). Capture timeline step 1 (TAB) becomes "standings app visible throughout" on the report desktop.

## S2: Contact logging
**Question:** Is `ac.onCarCollision` real (third-party summary only), and what does it pass: other car, speed, position?
**Pass:** A logged contact in a test race matches one the maintainer saw.
**Fallback:** Damage changes, or proximity plus a speed drop.
**Result:** FAIL (2026-12-13) for the callback as the car-to-car source online; fallback (damage jump plus a nearby car, from samples) works and is adopted
- What I tried: the M0 recorder (`app/CrashReport/CrashReport.lua`) registers `ac.onCarCollision(-1, ...)` and writes a `contact` line with the car's raw collision state; all-car samples (5/s) also carry damage, `collided_with` and `collision_depth`. Offline: two AI races run by Claude Code with `tools/ac_offline.ps1` (Vallelunga 5 AI, Pau 11 AI). Online: the maintainer raced LFM on the sim rig with the app loaded (copy in `apps\lua`, same `CrashReport.lua` as the repo); Claude Code analysed the logs on the rig with a throwaway script (damage jumps per car, nearest car at that moment, callbacks within 1.5 s, car pairs closer than 2.5 m).
- Evidence, offline (Claude Code's runs): Pau log `20261213-130012_tmm_pau_s0.jsonl` (copy in `Z:\CrashReport-recordings\offline-ai\`), 75 contact lines, 24 car-to-car from 6 pairs. Offline the callback works: both cars of a pair get a line in the same frame, `collidedWith` = other car's index + 1, 0 = track (7 pairs, no exception); it fires once per contact start; `damage` in the contact line lags the hit, take it from later samples.
- Evidence, online (logs written by the app on the sim rig, copies in `Z:\CrashReport-recordings\lfm-2026-12\`): four LFM sessions at Interlagos on 2026-12-12 (qualifying + race at 13:20/13:31 with 24 cars, at 17:20/17:31 with 18 cars), plus a practice on 2026-12-11 20:01.
  - Not one `contact` line names another car. 24 contact lines in the LFM sessions, all `collided_with` 0 (track); 11 of them from remote cars (`is_remote` true), so the callback does fire for remote cars, but only for some track hits.
  - Car-to-car contacts between remote cars are missed. Race 13:31: 66 damage jumps, e.g. a lap-1 pile-up at 166 to 177 s where cars 7/10, 3/7, 3/6 and 3/15 came within 1.2 to 1.8 m and took damage in the same sample; 0 callbacks for any of them. In sample lines `collided_with` stays -1 for remote cars throughout (159,965 car-samples in that race, none set).
  - The player's own car-to-car hit is logged as a track contact. Race 17:31, lap 1, 163.9 s: car 0 and car 10 1.8 m apart, both damaged in the same sample (car 0 0 to 10.6, car 10 0 to 39.4); the callback fired 5 times for car 0, all with `collided_with` 0. Then at 165.7 s with car 4 (3.2 m) and 167.5 s with car 12 (2.8 m), same pattern. Confirmed by the maintainer (2026-12-13): a turn-1 crash with several cars. The log agrees: start at 150.7 s, braking from 130 km/h at spline 0.059 to 0.065, speed down to 18 km/h by 167.9 s, damage 0 to 97.7.
  - Remote damage and positions are synced: damage of both cars of a pair jumps in the same 0.2 s sample while they are 1.2 to 4 m apart. This is the signal M1 can use.
  - Logs exist only from 2026-12-11 20:01 on: the LFM races of 2026-12-10 and 2026-12-11 (19:32/19:55) have replays but no log.
- API calls used: `ac.onCarCollision`, `ac.getCar(i).collidedWith`, `.collisionDepth`, `.collisionPosition`, `.damage`, `.isRemote` (all verified: found in docs/ref/lua-sdk, CSP 0.2.11, and seen in game). Behaviour online: `collidedWith` never names a remote car, and the callback does not fire for remote car-to-car contacts.
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: A6 updated (online: no car-to-car information). SPEC data section: car-to-car contacts are found from samples (damage jump plus nearest car within a few metres); the callback is only a hint for the player's own hits, and its "track" label cannot be trusted online. Remote damage is synced, which M1 relies on. No change to the M0 log format. The one contact the maintainer saw is found by the sample-based method (damage jump plus nearest car) and mislabelled by the callback. The maintainer is not sure about other incidents that week, so no further matching is possible.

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
