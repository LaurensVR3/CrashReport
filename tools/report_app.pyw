"""CrashReport desktop tool (D26, new window D31): one window to make LFM report videos and file them.

Started from the desktop icon (tools/setup.ps1). The window is a page (tools/ui) shown by pywebview in the
Edge WebView2 that ships with Windows; everything it does goes through tools/app_api.py. The page is passed
as one HTML string, so no web server runs and nothing is loaded from the network.

    pythonw tools\\report_app.pyw            the tool
    pythonw tools\\report_app.pyw --demo     made-up races and drivers (screenshots, trying the window)
"""
import base64
import ctypes
import subprocess
import sys
import traceback
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
PYWEBVIEW = "pywebview>=6,<7"


def message(text: str, ask: bool = False) -> bool:
    """A plain Windows message box (the window itself may be what failed)."""
    flags = 0x34 if ask else 0x10  # MB_YESNO | MB_ICONWARNING, or MB_ICONERROR
    return ctypes.windll.user32.MessageBoxW(None, text, "CrashReport", flags) == 6  # IDYES


def need_webview():
    """pywebview missing (an update without running setup again): offer to install it, then start again."""
    if not message("CrashReport's window needs one Python package, pywebview, which isn't installed yet.\n\n"
                   "Install it now? (python -m pip install --user pywebview)", ask=True):
        sys.exit(1)
    python = Path(sys.executable).with_name("python.exe")
    done = subprocess.run([str(python), "-m", "pip", "install", "--user", "--disable-pip-version-check", PYWEBVIEW],
                          capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode != 0:
        message("Installing pywebview failed:\n\n" + (done.stderr or done.stdout)[-1500:])
        sys.exit(1)
    subprocess.Popen([sys.executable, *sys.argv])
    sys.exit(0)


def page() -> str:
    ui = TOOLS / "ui"
    icon = "data:image/png;base64," + base64.b64encode((TOOLS / "crashreport.png").read_bytes()).decode("ascii")
    html = (ui / "index.html").read_text(encoding="utf-8")
    # Plain replace, not format(): the CSS and JS are full of braces.
    return (html.replace("/*APP_CSS*/", (ui / "app.css").read_text(encoding="utf-8"))
                .replace("/*APP_JS*/", (ui / "app.js").read_text(encoding="utf-8").replace("</script", "<\\/script"))
                .replace("{{ICON}}", icon))


def dark_mode() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def hwnd_of(window) -> int:
    """The native window handle (pywebview's WinForms form), not a search by title: an Explorer folder
    named CrashReport has the same title."""
    return int(window.native.Handle.ToInt64())


def decorate(window, dark: bool):
    """Our icon instead of python.exe's (pywebview on Windows takes the executable's), and the dark title
    bar when the page is dark (Windows 10 2004+)."""
    try:
        hwnd = hwnd_of(window)
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        for which, size in ((0, 16), (1, 32)):  # WM_SETICON ICON_SMALL, ICON_BIG
            icon = user32.LoadImageW(None, str(TOOLS / "crashreport.ico"), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if icon:
                user32.SendMessageW(hwnd, 0x80, which, icon)
        if dark:
            on = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20, ctypes.byref(on), ctypes.sizeof(on))
    except Exception:  # cosmetic only
        traceback.print_exc()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on scaled screens
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CrashReport")  # own taskbar icon
    except (AttributeError, OSError):
        pass
    try:
        import webview
    except ImportError:
        need_webview()
    import app_api

    if "--demo" in sys.argv:
        import demo
        api = demo.DemoApi()
    else:
        api = app_api.Api()
    dark = dark_mode()
    user32 = ctypes.windll.user32
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    scale = ctypes.windll.user32.GetDpiForSystem() / 96 if hasattr(user32, "GetDpiForSystem") else 1
    width, height = min(int(w / scale) - 60, 1320), min(int(h / scale) - 80, 940)
    window = webview.create_window("CrashReport", html=page(), js_api=api, width=width, height=height,
                                   min_size=(960, 640), background_color="#15171c" if dark else "#eef0f3")
    api._window = window

    def closing():
        if api.busy():
            window.evaluate_js("ui.closeBlocked()")
            return False  # pywebview: False cancels the close
        return True
    window.events.closing += closing
    window.events.shown += lambda: decorate(window, dark)
    webview.start()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        message(traceback.format_exc()[-1800:])
        raise
