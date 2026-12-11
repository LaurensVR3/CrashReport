# CrashReport

An Assetto Corsa 1 app (Custom Shaders Patch, Lua) that turns a finished Low Fuel Motorsport (LFM) race into ready-to-file incident report packages, automatically.

**Status: pre-alpha.** Milestone M0 (a recorder that writes a raw race log) is written and waiting for its first in-game test.

## What it will do

1. During the race it logs every contact (read-only, no inputs, no memory access).
2. After the race it ranks the contacts and keeps the worst N (2 for free LFM users, 3 for LFM+; configurable).
3. For each one it plays the replay from the required perspectives while OBS records one video.
4. It writes `report.md` and `report.json` next to the video in a folder you choose.

It never submits the LFM form and never decides fault. Uploading the video is a manual step in v1.

## Install (placeholder)

Copy `app/CrashReport` into `assettocorsa/apps/lua/` or install it through Content Manager. Content Manager is a convenient installer; it is not required at runtime. Custom Shaders Patch is required.

## Docs

| File | Purpose |
| --- | --- |
| `CLAUDE.md` | Instructions for Claude Code |
| `docs/SPEC.md` | What to build |
| `docs/LFM_RULES.md` | LFM rules as a checklist with ids |
| `docs/LFM_REPORT_FORM.md` | Fields of the LFM report form |
| `docs/SPIKES.md` | Feasibility spikes to run first |
| `docs/DECISIONS.md` | Decisions made so far |
| `docs/ASSUMPTIONS.md` | Open questions and assumptions |
| `docs/DEPENDENCIES.md` | Dependencies and licenses |
| `docs/MANUAL_TESTS.md` | In-game checks a human runs |
| `docs/CLAUDE_CODE_PROMPT.md` | Paste-ready starting prompt |
| `docs/HANDOFF.md` | Current state and next steps, shared between PCs |
| `docs/DEV_SANDBOX.md` | One-time dev PC setup (AC, CM, CSP, OBS, apps) |
| `docs/ref/` | Reference material to drop in (see its README) |

## License

MIT. See `LICENSE`.
