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
| A6 | `ac.onCarCollision(carIndex, callback)` exists | Found in SDK (CSP 0.2.11), not tested in game | `ac_apps/lib.lua`: callback gets only `carIndex`; fires once when a collision starts; `-1` means all cars; "works in replays as well". Details come from `ac.getCar(i).collidedWith` ("0 for track, non-zero for cars", exact mapping unclear), `collisionDepth`, `collisionPosition`. Whether it fires for remote cars online is unknown (a related resume condition says it does not). Spike S2 |
| A12 | During a live race, `ac.getSim().replayFrames * replayFrameMs` gives the current position in the replay being recorded | Unverified | Fields exist in the SDK; whether they count up live is unknown. M0 logs both raw values plus session time so alignment can be fixed offline |
| A13 | A Lua app in `apps/lua` has I/O access (can create folders and append to files outside its own folder) | Unverified | SDK marks `io.createDir`/`io.save` "not available to scripts without I/O access" without saying which scripts have it. Standard `io.open` is not in the SDK definitions. Spike S5 |
| A14 | The recorder must load with AC, not when its window is opened | Found in SDK | CSP's own manifests document `LAZY = NONE` (load with AC) vs `PARTIAL` (load on first window open). The placeholder manifest uses `PARTIAL`, which would miss races |
| A7 | obs-websocket v5 (OBS 28+) is reachable from Lua | Unverified | Spike S3 |
| A8 | Autosaved replay covers the full race with all cars | Unverified | Spike S4 |
