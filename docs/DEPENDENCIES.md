# Dependencies

Check the license before adding anything. This project is MIT: no GPL code copied or linked.

| Name | Used for | License | Status |
| --- | --- | --- | --- |
| Custom Shaders Patch Lua SDK (`ac-custom-shaders-patch/acc-lua-sdk`) | App API and definitions | MIT | Verified on the repo page |
| OBS Studio + obs-websocket v5 (built in since OBS 28) | Recording | GPL-2.0 (OBS and obs-websocket) | Separate program the user installs, driven over a localhost WebSocket by our own client (`app/CrashReport/obs.lua`, written from the documented protocol, no OBS code). Not bundled or linked, so no GPL conflict |
| LFM-required HUD apps (Traces, SubStanding Extended) | Pedal HUD, Realtime app | n/a | User installs them; not bundled |
| ffprobe / ffmpeg | Validator, only for non-MP4 videos (dev tool) | Depends on the build | External binary, never linked; MP4 length is read from the header in Python |
| Python 3 (with tkinter, part of the python.org installer) | Desktop tool (`tools/report_app.pyw`), validator, tests | PSF (Tcl/Tk: BSD-style) | Installed by the user; nothing bundled |

## Not used
| Name | Why |
| --- | --- |
| obsws-python (GPL-3.0) | GPL; would conflict if code were linked into a helper |
| obs-websocket-py (MIT) | Only if a Python helper is ever needed |

## Reference only (license unknown; do not copy code)
- LFM Auto Report (overtake.gg, s_elkind)
- Virtual Steward (Stripe76)
- Content Manager / AcTools (MS-PL per repo page): check before reusing anything
