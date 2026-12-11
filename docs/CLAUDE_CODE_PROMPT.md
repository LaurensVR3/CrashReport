# Claude Code starting prompt

Paste this into Claude Code, in plan mode, at the repo root.

```text
You are working on CrashReport, an Assetto Corsa 1 app (Custom Shaders Patch, Lua) that builds Low Fuel Motorsport (LFM) incident report packages automatically after a race. Read CLAUDE.md, then docs/SPEC.md, docs/LFM_RULES.md, docs/SPIKES.md, docs/DECISIONS.md and docs/ASSUMPTIONS.md before doing anything.

Keep it YAGNI: no GUI, installer, upload or abstractions for later. Your first job is milestone M0 in docs/SPEC.md: a minimal in-game recorder that writes a raw race log (session header, samples of all cars, contact callbacks, events) aligned to replay time. Run only the spikes M0 needs (S2 and S5). Do not start M1 to M3.

Rules:
- Check docs/ref/ for the CSP Lua API definitions before using any API call. If docs/ref/lua-sdk/ is empty, stop and tell me what to drop in. Never invent API calls; mark anything unverified with TODO(verify).
- You cannot run Assetto Corsa. For each spike that needs the game, write the smallest test code you can, then give me the exact steps from docs/MANUAL_TESTS.md and wait for my pasted result.
- Reuse first: check the license of anything before adding it and record it in docs/DEPENDENCIES.md. The project is MIT. No GPL code. Do not copy code from LFM Auto Report or Virtual Steward.
- Record each spike's outcome in its Result block in docs/SPIKES.md. Record new assumptions in docs/ASSUMPTIONS.md instead of asking me, unless you are blocked.
- When M0 is done (or blocked), stop and give me: how to install and run the recorder, what it logs, which spikes passed or failed, and what I should record (which races, how many) so M1 can be built offline.
- Do not build M1 to M3 until I say so.
```
