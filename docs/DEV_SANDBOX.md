# Dev sandbox setup

State when this was written: Assetto Corsa is installed on the dev PC but has never been run. Content Manager (CM), Custom Shaders Patch (CSP) and the LFM companion app are not installed. Do these once, in order.

1. Run Assetto Corsa once from Steam so it creates its folders and settings, then quit.
2. Install Content Manager. Keep `Content Manager.exe` outside the AC folder.
3. In CM, install Custom Shaders Patch (Settings > Custom Shaders Patch). CSP is required for Lua apps.
4. In CM: Settings > Assetto Corsa > Miscellaneous: turn on replay autosave, set replay size to the maximum (about 2000 MB) and keep several races.
5. In CM: Settings > Assetto Corsa > System: tick "Allow free camera" (needed for the optional F7 view).
6. Install the HUD apps LFM asks for: Traces (pedal inputs) and SubStanding Extended (Realtime app). Enable them in AC's UI modules.
7. Install OBS Studio (28 or newer). In OBS: Tools > WebSocket Server Settings: enable it, note the port (4455 by default) and set a password.
8. Make the app visible to AC. The repo is on a network share (Z:), which a directory junction cannot point to, so the app runs from a local copy: `C:\Development\CrashReport` holds the files of `app/CrashReport`, and `assettocorsa\apps\lua\CrashReport` is a junction to it (created 2026-12-11). Claude Code copies `app/CrashReport` there after every change (see `CLAUDE.md`). Whether CSP reloads a Lua app when its files change is unverified.
9. Copy the CSP Lua API definitions from `assettocorsa/extension/internal/lua-sdk` into `docs/ref/lua-sdk/` (git-ignored). Claude Code must read these before using any API call.
10. Put recordings (race logs and replays) in a local folder outside the repo. Race logs go to `Documents\CrashReport\logs` unless `settings.ini` sets `output_dir`. Recordings contain other drivers' names and are never committed.

## Check list
- [x] AC has run once
- [x] CM installed, CSP installed (CSP 0.2.11 build 3465)
- [ ] Replay autosave on, size set
- [ ] Traces and SubStanding Extended enabled
- [ ] OBS WebSocket enabled
- [x] App linked into `apps/lua` (junction to `C:\Development\CrashReport`)
- [x] Lua definitions copied to `docs/ref/lua-sdk/`
