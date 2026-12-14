# Dev sandbox setup

State when this was written: Assetto Corsa is installed on the dev PC but has never been run. Content Manager (CM), Custom Shaders Patch (CSP) and the LFM companion app are not installed. Do these once, in order.

1. Run Assetto Corsa once from Steam so it creates its folders and settings, then quit.
2. Install Content Manager. Keep `Content Manager.exe` outside the AC folder.
3. In CM, install Custom Shaders Patch (Settings > Custom Shaders Patch). CSP is required for Lua apps.
4. In CM: Settings > Assetto Corsa > Miscellaneous: turn on replay autosave, set replay size to the maximum (about 2000 MB) and keep several races.
5. In CM: Settings > Assetto Corsa > System: tick "Allow free camera" (needed for the optional F7 view).
6. Install the HUD apps LFM asks for: Traces (pedal inputs) and SubStanding Extended (Realtime app). Enable them in AC's UI modules.
7. Install OBS Studio (28 or newer). In OBS: Tools > WebSocket Server Settings: enable it, note the port (4455 by default) and set a password.
8. Make the app visible to AC, on every PC that runs AC (dev PC and sim rig). AC loads the app straight from the share through a directory symlink, so there is nothing to copy. In a Command Prompt run as administrator (symlinks need admin rights unless Developer Mode is on):
   `mklink /D "C:\Program Files (x86)\Steam\steamapps\common\assettocorsa\apps\lua\CrashReport" "\\Synology\home\Laurens\Development\CrashReport\app\CrashReport"`
   Adjust the first path if AC is installed elsewhere on that PC. The target is the UNC path, not `Z:`, because mapped drive letters belong to one user session. This needs local-to-remote symlink evaluation, which is on by default (`fsutil behavior query SymlinkEvaluation`; it was on for the dev PC). A junction does not work: junctions cannot point to a network share. Whether CSP follows the symlink is checked by MT0. Whether CSP reloads a Lua app when its files change is unverified.
9. Copy the CSP Lua API definitions from `assettocorsa/extension/internal/lua-sdk` into `docs/ref/lua-sdk/` (git-ignored). Claude Code must read these before using any API call.
10. Race logs are written to local disk on the PC that runs AC: `settings.ini` (shared through the symlink) leaves `output_dir` empty, as users have it, so logs land in `Documents\CrashReport\logs` on that PC (until 2026-12-14: `C:\Development\CrashReport`). They are written locally, not to the share, so a slow network cannot stall the game mid-race. After racing on the sim rig, copy the logs (and later the replays) to `Z:\CrashReport-recordings\`, outside the repo, so Claude Code on the dev PC can read them. Recordings contain other drivers' names and are never committed.

## Check list
- [x] AC has run once
- [x] CM installed, CSP installed (CSP 0.2.11 build 3465)
- [ ] Replay autosave on, size set
- [ ] Traces and SubStanding Extended enabled
- [ ] OBS WebSocket enabled
- [x] App symlinked into `apps/lua` on the dev PC
- [ ] App symlinked into `apps/lua` on the sim rig
- [x] Lua definitions copied to `docs/ref/lua-sdk/`
