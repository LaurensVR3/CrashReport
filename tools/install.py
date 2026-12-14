"""CrashReport.exe installs and updates itself (D32). Only used when frozen (paths.FROZEN); the repo keeps
tools/setup.ps1 and the link to app/CrashReport.

- install_self(): a CrashReport.exe run from anywhere but the install folder (a download) copies itself to
  %LOCALAPPDATA%\\Programs\\CrashReport (per user, no admin rights), with desktop and Start menu icons and an
  entry in Windows' Installed apps, then starts the installed copy. Running a newer download updates it.
- install_app(ac_dir): puts the in-game app into <AC>\\apps\\lua\\CrashReport, or updates its files. A user's
  settings.ini is never replaced. A link there (a developer's) is left alone.
- uninstall(): what Installed apps > Uninstall runs. Race logs and videos in Documents\\CrashReport stay.
Nothing here uses the network.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

import paths
import races
from version import VERSION

EXE_NAME = "CrashReport.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CrashReport"
CSIDL_PROGRAMS, CSIDL_DESKTOPDIRECTORY = 0x02, 0x10
NO_WINDOW = subprocess.CREATE_NO_WINDOW


def message(text: str, ask: bool = False) -> bool:
    flags = 0x24 if ask else 0x40  # MB_YESNO | MB_ICONQUESTION, or MB_ICONINFORMATION
    return ctypes.windll.user32.MessageBoxW(None, text, "CrashReport", flags) == 6  # IDYES


def known_folder(csidl: int) -> Path:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
    return Path(buf.value)


def shortcuts() -> list[Path]:
    return [known_folder(CSIDL_DESKTOPDIRECTORY) / "CrashReport.lnk", known_folder(CSIDL_PROGRAMS) / "CrashReport.lnk"]


def make_shortcut(lnk: Path, exe: Path) -> None:
    """A .lnk through Windows' own WScript.Shell (as setup.ps1 does); paths go in through the environment."""
    script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:CR_LNK); $s.TargetPath = $env:CR_EXE; "
              "$s.WorkingDirectory = $env:CR_DIR; $s.IconLocation = $env:CR_EXE + ',0'; "
              "$s.Description = 'CrashReport: LFM incident videos'; $s.Save()")
    env = dict(os.environ, CR_LNK=str(lnk), CR_EXE=str(exe), CR_DIR=str(exe.parent))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], env=env,
                   capture_output=True, creationflags=NO_WINDOW)


def register(exe: Path) -> None:
    """The entry in Settings > Apps > Installed apps, with Uninstall."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in (("DisplayName", "CrashReport"), ("DisplayVersion", VERSION),
                            ("Publisher", "CrashReport (open source)"), ("DisplayIcon", f"{exe},0"),
                            ("InstallLocation", str(exe.parent)), ("UninstallString", f'"{exe}" --uninstall'),
                            ("URLInfoAbout", "https://github.com/LaurensVR3/CrashReport")):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", exe.stat().st_size // 1024)):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def install_self(exe: Path | None = None, target_dir: Path = paths.INSTALL_DIR) -> bool:
    """True when this process should go on and open the window; False when it started the installed copy
    (or could not install) and should exit."""
    exe = (exe or Path(sys.executable)).resolve()
    target = target_dir / EXE_NAME
    if exe == target.resolve():
        return True
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(exe, target)
    except PermissionError:
        message("CrashReport is open. Close its window, then start this download again to update it.")
        return False
    if paths.LICENSES.is_file():
        shutil.copyfile(paths.LICENSES, target_dir / paths.LICENSES.name)
    for lnk in shortcuts():
        make_shortcut(lnk, target)
    register(target)
    subprocess.Popen([str(target)], cwd=str(target_dir))
    return False


def install_app(ac_dir: Path, src: Path = paths.APP_SRC) -> str:
    """Install or update the in-game app. Returns what happened, for the setup wizard."""
    target = paths.app_dir(ac_dir)
    if target.is_symlink() or (target.exists() and target.resolve() != target.absolute()):
        return "linked"  # a developer's link to the repo (tools/setup.ps1): the repo is the app
    if races.running("acs.exe"):
        return "ac running"  # AC has the app loaded; next start
    target.mkdir(parents=True, exist_ok=True)
    changed = 0
    for f in src.iterdir():
        if not f.is_file() or f.name == "settings.ini":
            continue
        dest = target / f.name
        if not dest.is_file() or dest.read_bytes() != f.read_bytes():
            shutil.copyfile(f, dest)
            changed += 1
    settings = target / "settings.ini"
    if not settings.is_file():
        shutil.copyfile(src / "settings.example.ini", settings)
    return "updated" if changed else "up to date"


def uninstall(target_dir: Path = paths.INSTALL_DIR) -> None:
    ac = races.find_ac_dir()
    app = paths.app_dir(ac) if ac else None
    if not message("Remove CrashReport from this PC?\n\nThis removes the program, its icons and the in-game app"
                   + (f" ({app})" if app else "") + ". Your race logs and videos in Documents\\CrashReport stay.",
                   ask=True):
        return
    if races.running("acs.exe"):
        message("Close Assetto Corsa first, then uninstall again.")
        return
    for lnk in shortcuts():
        lnk.unlink(missing_ok=True)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass
    if app and app.is_dir() and not app.is_symlink() and app.resolve() == app.absolute():
        shutil.rmtree(app, ignore_errors=True)
    message("CrashReport is removed.")
    # This exe runs from target_dir, so the folder goes once it has exited: this process and, in a onefile
    # build, the launcher that started it (its parent), which also holds the exe open.
    env = dict(os.environ, CR_DIR=str(target_dir), CR_PIDS=f"{os.getpid()},{os.getppid()}")
    script = ("& { $ids = $env:CR_PIDS -split ',' | ForEach-Object { [int]$_ }; \"waiting for $ids\"; "
              "Wait-Process -Id $ids -Timeout 60 -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1; "
              "Remove-Item -LiteralPath $env:CR_DIR -Recurse -Force; \"removed: $(-not (Test-Path $env:CR_DIR))\" } "
              "*> (Join-Path $env:TEMP 'crashreport-uninstall.log')")  # what happened, for a bug report
    # CREATE_NO_WINDOW, not DETACHED_PROCESS: without a console PowerShell exits at once and runs nothing.
    # Started in TEMP: a process whose working folder is target_dir would keep it from being deleted.
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                     env=env, cwd=os.environ.get("TEMP") or None, creationflags=NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
