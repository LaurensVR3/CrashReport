# LFM report form

Captured from the maintainer's own view of the form on lowfuelmotorsport.com (modal "Report Incident", header shows a numeric id and the race name, here an Interlagos race). The form can change; re-check before a release. CrashReport never submits it. It prepares everything so each field can be copied in.

Where: reports are filed from https://lowfuelmotorsport.com/myaccount/myraces (the maintainer, 2026-12-13). The desktop tool's "Open My Races" button opens it.

Guideline (AC): https://drive.google.com/file/d/18DJYjeTdA-m0nyrs-yTVDbp9QD4xNTue/view (the maintainer, 2026-12-13). Above the video cards the tool reminds the user to watch every video and check it against this guideline before submitting, with a button that opens it.

The header shows the reports left for the race, for example "Reports left: 3 (0 / 3 used)". That is the per-account allowance and confirms the cap is configurable.

| Field | Required | Type | CrashReport source |
| --- | --- | --- | --- |
| Lap | Yes | Integer, minimum 0 | `incident.lap` |
| Turn | Yes | Integer, minimum 0 | `incident.turn`. A number, not a corner name. The mapping from track position to LFM's turn number is an open question (A2) |
| Report Opponent | No (not starred) | Dropdown of the race's drivers | `incident.drivers` entry with role `reported`; name must match the dropdown exactly |
| Reporting Category | Not starred | Dropdown, see list below | `incident.category`; the tool only suggests (see below) |
| Reporting Reason | Not starred | Dropdown of sub-reasons, disabled until a category is chosen | Sub-reasons per category not captured yet (A9) |
| Video | See below | Upload or link | `incident.mp4` in the package |
| Message | Yes | Free text, placeholder "Describe what happened..." | `comment_draft` |
| Confirmation checkbox | Yes | Checkbox: "I have read the reporting guideline and my reporting video meets the requirements" | Manual; the user ticks it after the validator passes |

## Reporting categories (as listed by the maintainer)
1. Causing a collision
2. Causing a collision in Lap 1
3. Others
4. Ignoring Flags
5. Intentional causing a collision
6. Defending
7. Chat
8. Unsafe Rejoin

Each category has its own sub-reasons in the Reporting Reason dropdown. Not captured yet.

Category suggestion in v1: lap 1 gives "Causing a collision in Lap 1", any other lap gives "Causing a collision". The tool never suggests "Intentional causing a collision" and never fills a reason; the user chooses those. Everything else (flags, defending, chat, unsafe rejoin) is out of v1.

## Video options
- **Upload Report Video:** direct upload to LFM storage. The form says Patreon members only, max 3 minutes. Accepts video and image files.
- **Enter Video Link:** a link to the hosted video (YouTube/Streamable and so on, per the guideline).

## What this means for the tool
- `report.md` should list the fields in the form's order so each one can be copied across.
- Lap and Turn must both be integers. If the turn cannot be determined, the report says so and the user fills it in.
- The reported driver's name must match LFM's dropdown. Use the name as it appears in the race, not a shortened one.
