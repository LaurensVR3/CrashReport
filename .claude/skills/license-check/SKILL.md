---
name: license-check
description: Use before adding any dependency, library, asset or copied snippet to CrashReport. Checks the license is compatible with MIT and records it in docs/DEPENDENCIES.md.
---

# License check

CrashReport is MIT. Before adding anything:

1. Find the license from the project's own repo or package page. If you cannot find one, treat it as "unknown".
2. Compatible: MIT, Apache-2.0, BSD, ISC, MS-PL (file-level terms apply). Not compatible with copying or linking: GPL, AGPL, LGPL (unless used as an external program), and anything unknown or "all rights reserved".
3. Calling a GPL program as a separate process or over a network socket is fine. Copying or linking its code is not.
4. Add a row to `docs/DEPENDENCIES.md`: name, what it is used for, license, and how you verified it (page you read).
5. If the license is unknown or incompatible, do not add it. Say what you found and offer an alternative.
