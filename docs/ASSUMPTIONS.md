# Assumptions and open questions

| Id | Question or assumption | Status | Notes |
| --- | --- | --- | --- |
| A1 | Does LFM allow a read-only Lua app on its servers? | Open | See spike S6 |
| A2 | Turn is a required integer on the LFM form (corner names are not accepted). Where do LFM's turn numbers per track come from, and does the tool need a per-track table? | Partly answered | Form seen in `docs/LFM_REPORT_FORM.md`; numbering source unknown. Report says "unknown, fill in" until decided |
| A3 | How to rank contacts: damage, speed difference, positions lost? | Assumed | Placeholder weights in `docs/SPEC.md`; tune with real races |
| A4 | Endurance races: what is the report limit? | Open | Separate config key until known |
| A5 | LFM+ limit is 3 reports per race | Confirmed | The form header shows the allowance, e.g. "Reports left: 3 (0 / 3 used)"; the PDF only says 2 |
| A9 | What are the sub-reasons under each Reporting Category? | Partly answered | Eight categories are known (`docs/LFM_REPORT_FORM.md`); sub-reasons are not, so `reason` stays empty in v1 |
| A10 | Who is the reported driver? The tool cannot know who caused a contact. | Open | v1 default: the other car in the contact is the opponent. Ranking favours contacts where the user took damage or lost positions (a proxy for being the victim). The user unselects incidents they caused before capture (D13) |
| A11 | How does the user select and unselect incidents (D13)? | Partly answered | For development and testing: M1 writes a candidates file and the user edits it (maintainer, 2026-12-11). Whether end users get something else is open. Original note: decide after M1. The choice should come before capture, because each video takes up to 3 min of replay playback. Simplest options: edit a candidates file written by M1, or a checkbox list in the app window. M0 needs nothing for this |
| A6 | `ac.onCarCollision(carIndex, callback)` exists | Verified offline for AI cars (2026-12-11 and 2026-12-13, 7 car pairs and 51 track contacts); online not tested | `ac_apps/lib.lua`: callback gets only `carIndex`; fires once when a collision starts (seen: two cars locked together for 14 s gave one callback); `-1` means all cars; "works in replays as well". Details come from `ac.getCar(i).collidedWith` (0 for track, otherwise the other car's index + 1: verified on 7 pairs offline), `collisionDepth`, `collisionPosition`. `damage` read in the callback often lags the hit by a frame or more. Whether it fires for remote cars online is unknown (a related resume condition says it does not). Spike S2 |
| A12 | During a live race, `ac.getSim().replayFrames * replayFrameMs` gives the current position in the replay being recorded | Verified (offline, 2026-12-11) | 5-AI race: replay frame went from 16 to 5792 and replay time spanned 173.3 s, the same as sim time. Online not checked yet. M0 logs both raw values plus session time so alignment can be fixed offline |
| A13 | A Lua app in `apps/lua` has I/O access (can create folders and append to files outside its own folder) | Verified (2026-12-11) | The app created `C:\Development\CrashReport\logs` and `Documents\CrashReport\logs` and appended to `.jsonl` files with `io.open`. Spike S5 |
| A14 | The recorder must load with AC, not when its window is opened | Verified (2026-12-11) | The manifest uses `LAZY = NONE`. Logs were written in runs where the window was never opened |
| A7 | obs-websocket v5 (OBS 28+) is reachable from Lua | Unverified | Spike S3 |
| A8 | Autosaved replay covers the full race with all cars | Unverified | Spike S4 |
