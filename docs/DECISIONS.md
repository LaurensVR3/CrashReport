# Decisions

| Id | Decision | Date | Why |
| --- | --- | --- | --- |
| D1 | The tool is a CSP Lua app that runs inside AC. | 2026-12-11 | Maintainer wants it installable like any mod; Lua has the most capable API. |
| D2 | Content Manager is an installer only; not required at runtime. | 2026-12-11 | No documented CM plugin API found; CM is C# and would need an upstream change. |
| D3 | License: MIT. | 2026-12-11 | Compatible with the MIT CSP Lua SDK; lets others adopt it. |
| D4 | v1 scope: contact logging and ranking, replay capture via OBS, report text and folder output. | 2026-12-11 | Smallest useful loop. |
| D5 | Contact selection is fully automatic (top N). Amended by D13: the automatic top N is the default, not the final choice. | 2026-12-11 | Goal is no manual work. |
| D6 | Max reports is a setting: 2 free, 3 LFM+. | 2026-12-11 | LFM+ limit stated by the maintainer; the PDF only says 2. |
| D7 | Project name: CrashReport. | 2026-12-11 | Maintainer's choice. |
| D8 | A helper process is added only if spikes S1, S3 or S5 force it. | 2026-12-11 | Keep it a single install. |
| D10 | YAGNI: no GUI, installer, upload or extras until the core logic works. Config is `settings.ini`. | 2026-12-11 | Keep it small; GUI costs a lot and proves nothing. |
| D11 | Recorder first (M0). Record real races, then develop contact detection and ranking offline in a dev sandbox. | 2026-12-11 | Replays are not assumed to hold collision or damage data; real recordings make the rest testable without the game. |
| D12 | The recorder logs raw samples of all cars, not only contact callbacks. | 2026-12-11 | The callback may only cover the player's car, and third-party incidents (R10) need all cars. |
| D13 | The user can select and unselect detected incidents before packages are built. The tool keeps a ranked candidate list longer than N and preselects the top N. How the user chooses is decided once M1 output exists (A11). | 2026-12-11 | The user may have caused a contact. The tool never decides fault, and the user cannot report themselves, so only the user can drop those. |
| D14 | M0 log: one `.jsonl` per session in `<output_dir>\logs`, default under Documents (outside the repo). Sample lines hold one compact array per connected car, field order given once in the session line. Lines are buffered and flushed every 2 s. Nothing is logged while a replay is playing. | 2026-12-11 | Logs hold other drivers' names and must not land in the repo; compact rows keep an hour with 30 cars around 60 MB; a crash loses at most 2 s. |
| D15 | Claude Code may run AC itself, offline only, on the PC it runs on, through `tools/ac_offline.ps1`. The script writes its own race.ini (`[REMOTE] ACTIVE=0`, checked before launch), starts acs.exe like CM's AppIdStarter, takes screenshots, can click the pit menu's drive icon, closes AC and restores race.ini. Claude Code never joins a server. Online races, driving (causing contacts on purpose) and judging the video stay manual tests. | 2026-12-11 | Maintainer wants Claude Code to check functionality itself. Tried on the dev PC: offline practice and a race with 5 AI started, screenshots worked in fullscreen, AC closed cleanly. |
| D16 | `tools/ac_offline.ps1 -Replay` opens a saved replay the same way (race.ini `[REPLAY] ACTIVE=1`, `[REMOTE] ACTIVE=0`), copying the file into the replay folder if needed. A replay is offline, so D15 covers it. | 2026-12-13 | Spike S1 needs the app to drive a real LFM replay; the launch path stays one checked script. |
| D17 | Incidents for reporting are the player's own car-to-car contacts, found from samples by `tools/find_incidents.py` (player damage jump with another car within 4 m, hits within 3 s merged). No ranking of the whole field. Replaces the M1 ranking for now. | 2026-12-13 | Maintainer wants videos of their own crashes, nothing more. The callback cannot name the other car online (S2). On the week's logs it finds exactly the T1 crash the maintainer confirmed. |
| D9 | Output stops at a folder; upload and form submission stay manual in v1. | 2026-12-11 | LFM wants user-owned hosting; avoids credentials. |
