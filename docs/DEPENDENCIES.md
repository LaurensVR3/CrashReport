# Dependencies

Check the license before adding anything. This project is MIT: no GPL code copied or linked.

| Name | Used for | License | Status |
| --- | --- | --- | --- |
| Custom Shaders Patch Lua SDK (`ac-custom-shaders-patch/acc-lua-sdk`) | App API and definitions | MIT | Verified on the repo page |
| OBS Studio + obs-websocket v5 (built in since OBS 28) | Recording | GPL-2.0 (OBS and obs-websocket) | Separate program the user installs, driven over a localhost WebSocket by our own client (`app/CrashReport/obs.lua`, written from the documented protocol, no OBS code). Not bundled or linked, so no GPL conflict |
| LFM-required HUD apps (Traces, SubStanding Extended) | Pedal HUD, Realtime app | n/a | User installs them; not bundled |
| ffprobe / ffmpeg | Validator, only for non-MP4 videos (dev tool) | Depends on the build | External binary, never linked; MP4 length is read from the header in Python |
| Python 3 (python.org installer) | Desktop tool (`tools/report_app.pyw`), validator, tests | PSF | Developers install it. CrashReport.exe bundles the Python runtime (D32); its license is in THIRD_PARTY_LICENSES.txt. The tool no longer uses tkinter (D31) |
| pywebview 6.x (`r0x0r/pywebview`) | The desktop tool's window (D31): shows `tools/ui` in a native window, JS-to-Python bridge | BSD-3-Clause | pip package installed by `tools/setup.ps1` (`pywebview>=6,<7`); bundled in CrashReport.exe (D32), license in THIRD_PARTY_LICENSES.txt. Verified 2026-12-14 in the installed 6.1 metadata and LICENSE (Copyright Roman Sirokov) |
| pythonnet 3.x, clr_loader | pywebview's Windows backend (WinForms + WebView2 through .NET) | MIT | Installed by pip with pywebview; bundled in CrashReport.exe. Verified 2026-12-14 in the installed 3.0.5 / 0.2.10 metadata |
| cffi, pycparser | Needed by clr_loader | MIT; BSD-3-Clause | Installed by pip; bundled in CrashReport.exe. Verified 2026-12-14 in the installed 2.0.0 / 3.0 metadata and LICENSE files |
| proxy_tools, bottle, typing_extensions | Needed by pywebview. bottle is pywebview's optional local HTTP server, which CrashReport does not start (the page is passed as a string, `http_server` stays off) | MIT; MIT; PSF-2.0 | Installed by pip; bundled in CrashReport.exe. Verified 2026-12-14 in the installed 0.1.0 / 0.13.4 / 4.15.0 metadata |
| PyInstaller 6.19 (+ pyinstaller-hooks-contrib) | Builds CrashReport.exe (D32); its bootloader is inside the exe | GPL-2.0-or-later with the PyInstaller bootloader exception (hooks-contrib 2026.4: GPL-2.0 / Apache-2.0) | Build tool only, run by the release workflow. The exception allows distributing the bootloader with programs under any license; none of its code is copied into the repo. Verified 2026-12-14 in the installed 6.19 COPYING.txt; notice included in THIRD_PARTY_LICENSES.txt |
| Microsoft Edge WebView2 Runtime | Renders the window | Microsoft software license (part of Windows 10/11) | Part of Windows; not bundled or redistributed |
| Bahnschrift, Segoe UI Variable | The window's fonts | Microsoft fonts shipped with Windows | Used by name from the system; not bundled |

## Not used
| Name | Why |
| --- | --- |
| obsws-python (GPL-3.0) | GPL; would conflict if code were linked into a helper |
| obs-websocket-py (MIT) | Only if a Python helper is ever needed |

## Reference only (license unknown; do not copy code)
- LFM Auto Report (overtake.gg, s_elkind)
- Virtual Steward (Stripe76)
- Content Manager / AcTools (MS-PL per repo page): check before reusing anything
