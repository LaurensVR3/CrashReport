# LFM rules as a checklist

Source: LFM AC Reporting Guideline, `docs/ref/lfm/AC_Reporting-Guideline_English.pdf` (git-ignored; checked against this list 2026-12-13), plus the LFM FAQ for the report window. The LFM Code of Conduct is next to it (`CoC_Seasons_English.pdf`). The guideline can change; re-check before a release. The guideline says nothing about resolution or aspect ratio: the 16:9 1080p output is our choice for legibility (R6).

Each rule has an id. The validator and manual tests refer to these ids.

| Id | Rule | Where enforced |
| --- | --- | --- |
| R1 | Max 2 reports per race; 3 with LFM+ (stated by the maintainer, not in the PDF). Endurance exception exists; its limit is unknown. | config `max_reports`, ranker |
| R2 | One incident per report; one video and one link per report. | package layout, validator |
| R3 | Video is created specifically for the report and hosted on a trustworthy platform (YouTube/Streamable). Raw replay files are not accepted. The form also offers a direct upload for Patreon members (max 3 minutes). | README note; upload is manual in v1 |
| R4 | Visibility unlisted if possible; watchable without login; not monetised; no live-stream VOD or clips; stays online 14+ days after processing. | manual checklist for the user |
| R5 | Driver standings overview visible, or shown briefly at the start (TAB). | director, validator (perspective list) |
| R6 | Pedal-input HUD visible all the time, fully visible and legible. A HUD is required (Basic or a custom HUD). Speedometer optional. | preflight |
| R7 | Realtime app (or SubStanding Extended) visible with the selected car highlighted; Names over cars on (Ctrl+L). | preflight |
| R8 | Show the incident from both drivers with the far chase camera (F1, Chase Camera 2). | director, validator |
| R9 | Also show both drivers from the cockpit, steering wheel visible and NOT locked. | director, validator |
| R10 | Third-party incident: both directly affected drivers plus your own perspective. | director |
| R11 | Optional: free camera from above (F7; needs CM Settings > Assetto Corsa > System > Allow free camera). | config `include_free_cam` |
| R12 | If intent or steering inputs matter, cockpit view with wheel is required. If missing in controversial cases, the stewards decide for the defendant. | R9 covers it |
| R13 | Total length 3 minutes max. | validator |
| R14 | Replay speed x1. May be raised for long situations such as blue flags. | recorder |
| R15 | Blue-flag reports: show the whole current lap; may exceed 3 minutes. | out of v1 |
| R16 | Comment: brief, objective, from the reporter's point of view. | report module |
| R17 | Report window: 48 h after session start (72 h LFM+), after a short cooldown. | report.json deadline |
| R18 | Chat reports: images on a reputable host, links comma-separated; no videos of scrolling text. | out of scope |
