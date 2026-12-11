---
name: spike-report
description: Use when finishing or blocking on a CrashReport spike. Records the outcome in docs/SPIKES.md in a fixed format and states what it changes in the spec.
---

# Spike report

Replace the spike's `**Result:**` line in `docs/SPIKES.md` with:

```
**Result:** PASS | FAIL | BLOCKED (date)
- What I tried: ...
- Evidence: file, log or the maintainer's pasted output (say which)
- API calls used, each marked verified (found in docs/ref/lua-sdk) or unverified
- What this changes in docs/SPEC.md or docs/ASSUMPTIONS.md: ...
```

Rules:
- PASS needs evidence from the game. Reading docs alone is not a pass.
- If blocked on the maintainer, say exactly which `docs/MANUAL_TESTS.md` step to run and what to paste back.
- Update `docs/ASSUMPTIONS.md` (status Verified or Wrong) for every assumption the spike touched.
