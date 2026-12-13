# Spec

## Goal
After an AC1 race on LFM, build up to N incident report packages (N = 2 free, 3 LFM+) with no manual work beyond optionally changing which incidents are reported: one video per incident plus report text, written to a user-chosen folder.

## Scope
**v1:** contact logging and ranking; replay capture via OBS; report text and folder output; automatic top-N preselection that the user can change before capture (D13).
**Not in v1:** blue-flag mode, YouTube/Streamable upload, chat reports, fault decisions, Assetto Corsa EVO (LFM turns regular reporting off there).

## Milestones (YAGNI: no GUI, no extras until the core logic works)
| Milestone | Deliverable | Needs AC? |
| --- | --- | --- |
| M0 Recorder | Minimal in-game logger: writes a raw event log for a whole race, aligned to replay time. No UI beyond one status line. | Yes (maintainer records real LFM races) |
| M1 Analysis | Offline: read recorded logs, detect and rank contacts, write a ranked candidate list with the top N preselected. Pure logic with tests on real recordings. | No |
| M2 Director + recorder | Replay playback through the required perspectives while OBS records (spikes S1, S3). | Yes |
| M3 Package | One upload-ready video per incident, named for the upload; report data for the validator; run the validator (D23). | No |
| M4 Desktop tool | One window from a desktop icon: starts OBS, makes the videos of every race that needs them, helps upload to YouTube and fill in LFM's form, step by step per video (D26 to D29). | No (desktop) |

Replay files from real races are for M2 (and spike S4). Replays are not assumed to hold collision or damage data (Virtual Steward's author says AC replays store no collision information; damage is unconfirmed), so M0 must log what M1 needs on its own. Spike S7 checks what a replay does contain.

### M0 recorder log
JSON Lines, one file per session, written to a configured folder, flushed regularly so a crash loses little. Line types, each with `type`, `session_time_s` and `replay_time_s` (the position in the replay being recorded; how to read it is unverified):
- `session`: header with track, session type, start time (ISO), car list with driver names and indexes, which car is the player.
- `sample`: all cars, about 5 to 10 times a second: position (world and spline), speed, damage values if readable, lap, race position. This is the safety net: contacts, including ones between two other cars, can be reconstructed offline even if the collision callback misses them.
- `contact`: from the collision callback, whatever it passes. Online it never names the other car and misses remote car-to-car contacts (spike S2), so M1 finds contacts from `sample` lines (damage jump plus a car within a few metres) and uses `contact` lines only as a hint.
- `event`: flags, pit entry/exit, session end.
Log raw values. Do not score or filter in the app; that happens in M1. Format: `schemas/race-log.schema.json`. Check a log with `python3 tools/log_summary.py <log.jsonl>`.

## Architecture
One CSP Lua app, installed like any AC app. Content Manager is not required at runtime. A helper process is added only if spike S3 or S5 shows Lua cannot reach OBS or write files.

Modules (in `app/CrashReport/`):

| Module | Job |
| --- | --- |
| preflight | Check LFM-required HUD apps are enabled, names over cars is on, replay autosave and size limit are adequate, OBS is reachable. Refuse to record if any fail. |
| logger (M0) | During the race, write the raw log described above. The schemas in `schemas/` are a starting point and may change in M0. |
| ranker (M1) | Offline first: score contacts and keep the top N. Moves into the app only if it must run in-game. |
| director | In replay mode, seek to each contact and switch cars and cameras in the required order. |
| recorder | Start, stop and name OBS recordings. |
| report | Name each video and write its report data (`tools/make_package.py`, offline for now). |
| config | Read `settings.ini`. |

## Flow
1. Before the race: preflight, warn on failure.
2. Race: logger runs. It never sends input.
3. After the race: load the autosaved replay, rank contacts, preselect the top N.
3a. The user unselects incidents they caused and selects others instead, up to N, by editing the candidates file M1 writes (A11; enough for testing, may change for end users). With no change, the preselection stands.
4. Per incident: start OBS, run the capture timeline, stop OBS, write the package.
5. Done: show the output folder path in the app window.

## Capture timeline (one incident, x1 speed, total under 180 s)
Every view plays the same window: lead-in before the contact to a tail after it. The report app layout (Realtime standings, HUD, Pedals) and names over cars are on throughout (R5 to R7), so there is no separate TAB view.
1. For each involved car, reporter first, then every car the reporter touched (from `tools/find_incidents.py`): far chase camera (Chase Camera 2), then cockpit with the steering wheel visible and not locked.
2. Free camera from straight above the reporter's car (R11, optional but always included).
Third-party incident (R10): the same, with both directly involved drivers plus the user.

## Ranking (placeholder weights, tune later)
Score = damage taken + speed difference at contact + positions lost in the next 20 s. Ties go to the earlier contact. Contacts within 3 s of each other count as one incident.

## Output
```
<output_dir>/<YYYY-MM-DD>_<track>_<session>/
  <server> - <#N reporter> vs <#N first car hit> - Lap <n>.mp4     e.g. 346028-1 - #7 A B vs #11 C D - Lap 1.mp4
<output_dir>/director/reports/<same name>.json                    report data, for the validator only
```
Only the videos go where the user looks; the name is ready to be the upload's title (maintainer, 2026-12-13). `<server>` is the last part of the LFM server name (`346028|1` becomes `346028-1`; A21). The report data follows `schemas/report.schema.json` (views with times, involved drivers, deadline, a factual message draft). `make_package.py` prints lap, session time, everyone involved and the report deadline for each video. No report.md: the maintainer does not need it (D23).

## Config keys (`settings.ini`)
`output_dir` (empty: Documents\CrashReport; logs go to `<output_dir>\logs`), `sample_hz` (M0, default 5), `max_reports` (2 or 3), `lfm_plus` (bool), `lead_in_s`, `tail_s`, `include_free_cam`, `obs_host`, `obs_port`, `obs_password`.

## Failure behaviour
- Preflight fails: show what is missing, do not record.
- Output would exceed 180 s: shorten lead-in/tail, then drop the optional free cam, then fail the incident with a clear message.
- OBS unreachable: keep the contact log and report text, mark the video as missing.
