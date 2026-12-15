"""README screenshots (dev tool): opens the --demo window (made-up drivers), light theme at 2x, runs each job's
JavaScript and saves the window's client area as docs/images/<name>.png (PrintWindow, so other windows on top
don't matter; the screen must be unlocked). The height is capped by the screen (2480x1421 on the dev PC).

    python tools/readme_shots.py            all README shots
    python tools/readme_shots.py setup      only the named ones
"""
import ctypes
import ctypes.wintypes as wt
import importlib.util
import sys
import threading
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
OUT = TOOLS.parent / "docs" / "images"
sys.path.insert(0, str(TOOLS))

# name, JavaScript, seconds to wait. In this order: "recording" starts the demo recording, so it goes last.
JOBS = [
    ("report-card", "S.selected = S.state.races[1].id; renderRaces(); renderRace();", 3),
    ("setup", "openSetup(1)", 3),
    ("settings-setup", "openSettings('setup')", 3),
    ("settings-data", "openSettings('data'); setTimeout(() => document.querySelector('.settings-body').scrollTop = 99999, 1000)", 3),
    ("recording", "closeAll(); makeVideos()", 6),
]

spec = importlib.util.spec_from_file_location("report_app", TOOLS / "report_app.pyw")
report_app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report_app)
ctypes.windll.shcore.SetProcessDpiAwareness(2)
import webview  # noqa: E402
import demo  # noqa: E402

api = demo.DemoApi()
light = report_app.page().replace("prefers-color-scheme: dark", "prefers-color-scheme: no-dark")
window = webview.create_window("CrashReport", html=light, js_api=api, width=1240, height=820, background_color="#eef0f3")
api._window = window

import clr  # noqa: E402  (pythonnet, comes with pywebview)
clr.AddReference("System.Drawing")
from System import Action  # noqa: E402
from System.Drawing import Bitmap, Graphics, Size  # noqa: E402
from System.Drawing.Imaging import ImageFormat  # noqa: E402


def grab(path: Path):
    hwnd = report_app.hwnd_of(window)
    r = wt.RECT()
    ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(r))
    bmp = Bitmap(r.right, r.bottom)
    g = Graphics.FromImage(bmp)
    hdc = g.GetHdc()
    ctypes.windll.user32.PrintWindow(ctypes.c_void_p(hwnd), ctypes.c_void_p(hdc.ToInt64()), 3)  # client, full content
    g.ReleaseHdc(hdc)
    g.Dispose()
    bmp.Save(str(path), ImageFormat.Png)
    print(path, r.right, r.bottom, flush=True)


def run():
    time.sleep(3)
    form = window.native

    def double():
        form.ClientSize = Size(2480, 1640)
        form.browser.webview.ZoomFactor = 2.0
    form.Invoke(Action(double))
    time.sleep(2)
    wanted = set(sys.argv[1:])
    for name, js, wait in JOBS:
        if wanted and name not in wanted:
            continue
        window.evaluate_js(js)
        time.sleep(wait)
        window.evaluate_js("document.activeElement && document.activeElement.blur()")  # no focus ring
        time.sleep(0.5)
        grab(OUT / f"{name}.png")
    window.destroy()


window.events.shown += lambda: threading.Thread(target=run, daemon=True).start()
webview.start(private_mode=True)
