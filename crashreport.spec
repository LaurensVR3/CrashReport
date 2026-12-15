# PyInstaller build of CrashReport.exe (D32): one file, no console, everything inside.
#   python tools/collect_licenses.py
#   pyinstaller crashreport.spec          -> dist\CrashReport.exe
# Bundled files keep the layout tools/paths.py expects under sys._MEIPASS. Never bundle settings.ini.
from pathlib import Path

ROOT = Path(SPECPATH)
TOOLS, APP = ROOT / "tools", ROOT / "app" / "CrashReport"

datas = [(str(TOOLS / "ui" / name), "ui") for name in ("index.html", "app.css", "app.js")]
datas += [(str(TOOLS / name), ".") for name in ("crashreport.ico", "crashreport.png", "ac_offline.ps1")]
datas += [(str(APP / name), "app/CrashReport") for name in ("manifest.ini", "settings.example.ini")]
datas += [(str(p), "app/CrashReport") for p in sorted(APP.glob("*.lua"))]
datas += [(str(ROOT / "THIRD_PARTY_LICENSES.txt"), ".")]

a = Analysis(
    [str(TOOLS / "report_app.pyw")],
    pathex=[str(TOOLS)],
    datas=datas,
    hiddenimports=["app_api", "checks", "cleanup", "install", "races", "obs_control", "make_package", "find_incidents",
                   "validate_package", "version", "paths", "demo"],
    excludes=["tkinter", "_tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="CrashReport",
    icon=str(TOOLS / "crashreport.ico"),
    console=False,
    upx=False,
)
