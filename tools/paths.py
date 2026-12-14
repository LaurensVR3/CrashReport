"""Where CrashReport's files are, run from the repo (developers, tools/setup.ps1) or as CrashReport.exe (D32).

In the exe (PyInstaller onefile) the bundled files are unpacked to sys._MEIPASS at each start: the page,
icons, ac_offline.ps1, the in-game app and the third-party licenses. The in-game app reads settings.ini from
its own folder (CrashReport.lua: ac.dirname()), so the exe uses <AC>\\apps\\lua\\CrashReport\\settings.ini; from
the repo that is app\\CrashReport\\settings.ini, the same file through the developer's link.
"""
import os
import stat
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
BUNDLE = Path(getattr(sys, "_MEIPASS", TOOLS))

UI = BUNDLE / "ui"
ICON_ICO = BUNDLE / "crashreport.ico"
ICON_PNG = BUNDLE / "crashreport.png"
AC_OFFLINE = BUNDLE / "ac_offline.ps1"
APP_SRC = BUNDLE / "app" / "CrashReport" if FROZEN else REPO / "app" / "CrashReport"
LICENSES = BUNDLE / "THIRD_PARTY_LICENSES.txt" if FROZEN else REPO / "THIRD_PARTY_LICENSES.txt"

LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
INSTALL_DIR = LOCAL / "Programs" / "CrashReport"  # per user, no admin rights needed


def is_link(path: Path) -> bool:
    """A symlink or junction itself (Windows reparse point); not a plain folder inside a linked or 8.3-named path.
    Python 3.11 has no Path.is_junction."""
    try:
        return bool(os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False


def app_dir(ac_dir: Path) -> Path:
    """The in-game app's folder in AC."""
    return ac_dir / "apps" / "lua" / "CrashReport"


def settings_file(find_ac_dir) -> Path:
    """settings.ini as the in-game app reads it. find_ac_dir is races.find_ac_dir (passed in: races imports
    this module)."""
    if not FROZEN:
        return APP_SRC / "settings.ini"
    ac = find_ac_dir()
    return app_dir(ac) / "settings.ini" if ac else LOCAL / "CrashReport" / "settings.ini"
