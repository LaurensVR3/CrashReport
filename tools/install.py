"""CrashReport.exe installs and updates itself (D32). Only used when frozen (paths.FROZEN); the repo keeps
tools/setup.ps1 and the link to app/CrashReport.

- install_self(): a CrashReport.exe run from anywhere but the install folder (a download) copies itself to
  %LOCALAPPDATA%\\Programs\\CrashReport (per user, no admin rights), with desktop and Start menu icons and an
  entry in Windows' Installed apps, then starts the installed copy. Running a newer download updates it.
- install_app(ac_dir): puts the in-game app into <AC>\\apps\\lua\\CrashReport, or updates its files. A user's
  settings.ini is never replaced. A link there (a developer's) is left alone.
- uninstall(): what Installed apps > Uninstall (or Settings > Uninstall) runs: every file CrashReport made goes,
  OBS's websocket settings are put back; race logs and videos go only if the user says so (D36).
Nothing here uses the network.
"""
import ctypes
import os
import re
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

import cleanup
import obs_control
import paths
import races
from version import VERSION

EXE_NAME = "CrashReport.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CrashReport"
CSIDL_PROGRAMS, CSIDL_DESKTOPDIRECTORY = 0x02, 0x10
NO_WINDOW = subprocess.CREATE_NO_WINDOW
OBS_DIR = Path(os.environ.get("APPDATA", "")) / "obs-studio"
RUN_APPS = "lua-crashreport-run"  # CSP's Lua apps folder during a replay run (tools/ac_offline.ps1, D38)
OBS_NAME = "CrashReport"  # the profile and scene collection app/CrashReport/obs.lua makes (D19)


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
        shutil.rmtree(paths.LOCAL / "CrashReport" / "update", ignore_errors=True)  # an in-tool update's download
        return True
    target_dir.mkdir(parents=True, exist_ok=True)
    # An in-tool update (D40) starts this exe while the old window is still closing: wait for it to let go.
    for attempt in range(20):
        try:
            shutil.copyfile(exe, target)
            break
        except PermissionError:
            if attempt == 19:
                message("CrashReport is open. Close its window, then start this download again to update it.")
                return False
            time.sleep(0.5)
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
    if paths.is_link(target):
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


def data_folders(ini) -> list[Path]:
    """Every data folder CrashReport used: the current one and the earlier ones (settings.ini [DATA])."""
    found = []
    for folder in [races.output_dir(ini), *cleanup.data_settings(ini)["old_output_dirs"]]:
        if folder.is_dir() and all(folder.resolve() != f.resolve() for f in found):
            found.append(folder)
    return found


def obs_current(obs_dir: Path) -> set[str]:
    """OBS's current profile and scene collection (global.ini before OBS 31, user.ini since;
    TODO(verify) the file name on the rig's OBS)."""
    names = set()
    for name in ("user.ini", "global.ini"):
        path = obs_dir / name
        if path.is_file():
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            names |= set(re.findall(r"^(?:Profile|ProfileDir|SceneCollection|SceneCollectionFile)=(.*?)\s*$", text, re.M))
    return names


def run_leftovers(ac_docs: Path, ac_dir: Path | None = None) -> list[str]:
    """What an interrupted replay run (ac_offline.ps1) left changed: the names of AC's settings files it has
    not put back yet, and "apps" while CSP still loads Lua apps from the run's folder (D38)."""
    cfg = ac_docs / "cfg"
    names = sorted({p.name.rsplit(".crashreport-", 1)[0] for folder in (cfg, cfg / "extension")
                    for suffix in ("backup", "absent") for p in folder.glob(f"*.crashreport-{suffix}")})
    if ac_dir and (ac_dir / "apps" / RUN_APPS).exists():
        names.append("apps")
    return names


def restore_run(ac_docs: Path, ac_dir: Path | None = None) -> list[str]:
    """Settings > Restore my Assetto Corsa settings, and uninstall: put back what ac_offline.ps1 puts back after
    a run. A backup holds the user's own file; a file the run created (an .crashreport-absent note) goes.
    Returns run_leftovers from before."""
    found = run_leftovers(ac_docs, ac_dir)
    cfg = ac_docs / "cfg"
    for folder in (cfg, cfg / "extension"):  # extension\general.ini: D38
        for left in folder.glob("*.crashreport-backup"):
            shutil.copyfile(left, folder / left.name[: -len(".crashreport-backup")])
            left.unlink()
        for note in folder.glob("*.crashreport-absent"):
            (folder / note.name[: -len(".crashreport-absent")]).unlink(missing_ok=True)
            note.unlink()
    if ac_dir:
        remove_run_apps(ac_dir)
    return found


def remove_traces(delete_data: bool, folders: list[Path], obs_dir: Path = OBS_DIR, ac_docs: Path | None = None,
                  local_dir: Path = paths.LOCAL / "CrashReport") -> list[str]:
    """Uninstall (D36): everything CrashReport made outside its program folder and the in-game app. Returns
    notes for what had to stay."""
    notes = []
    ac_docs = ac_docs or races.documents() / "Assetto Corsa"
    # OBS: CrashReport's own profile and scene collection (app/CrashReport/obs.lua), and the websocket
    # settings put back as they were (obs_control.prepare_websocket kept a backup).
    if OBS_NAME in obs_current(obs_dir):
        notes.append("OBS still has CrashReport's profile or scene collection selected, so it stays. "
                     "Pick your own in OBS, then delete the one named CrashReport.")
    else:
        shutil.rmtree(obs_dir / "basic" / "profiles" / OBS_NAME, ignore_errors=True)
        for scene in (obs_dir / "basic" / "scenes").glob(f"{OBS_NAME}.json*"):
            scene.unlink(missing_ok=True)
    config = obs_dir / "plugin_config" / "obs-websocket" / "config.json"
    backup = config.with_name(config.name + ".crashreport-backup")
    if backup.is_file():
        shutil.copyfile(backup, config)
        backup.unlink()
    # Assetto Corsa: replay autosave stays on (useful anyway); the wizard's backup goes. A backup left by an
    # interrupted replay run holds the user's own settings: put it back, as ac_offline.ps1 would have.
    (ac_docs / "cfg" / "replay.ini.crashreport-setup-backup").unlink(missing_ok=True)
    restore_run(ac_docs)
    for folder in folders:
        for copy in cleanup.replay_copies(folder, ac_docs / "replay"):
            copy.unlink(missing_ok=True)
        if delete_data:
            cleanup.remove_data(folder)
    obs_control.remove_own(local_dir / "obs")  # CrashReport's own OBS (D41): its junctions first, never OBS itself
    shutil.rmtree(local_dir, ignore_errors=True)  # settings without AC, and the window's WebView2 data
    return notes


def remove_run_apps(ac_dir: Path) -> None:
    """The Lua apps folder of an interrupted report run (ac_offline.ps1, D38): a link to the in-game app.
    os.rmdir removes the link itself, never the app it points to."""
    folder = ac_dir / "apps" / RUN_APPS
    link = folder / "CrashReport"
    try:
        if paths.is_link(link) or link.exists():
            os.rmdir(link)
        folder.rmdir()
    except OSError:
        pass


def uninstall(target_dir: Path = paths.INSTALL_DIR) -> None:
    """What Installed apps > Uninstall runs, and Settings > Uninstall (D36): every file CrashReport made goes;
    the race logs and videos only if the user says so."""
    ac = races.find_ac_dir()
    app = paths.app_dir(ac) if ac else None
    if not message("Remove CrashReport from this PC?\n\nThis removes the program, its icons, the in-game app and "
                   "what CrashReport set up in OBS. Next you choose whether your race logs and videos go too.",
                   ask=True):
        return
    if races.running("acs.exe"):
        message("Close Assetto Corsa first, then uninstall again.")
        return
    if races.running("obs64.exe"):
        message("Close OBS first, then uninstall again: CrashReport puts OBS's settings back as they were.")
        return
    ini = races.read_settings(races.SETTINGS)  # before the in-game app, and its settings.ini, goes
    folders = data_folders(ini)
    used = sum(sum(cleanup.usage(f).values()) for f in folders)
    delete_data = used > 0 and message(
        f"Also delete your race logs and videos?\n\n{cleanup.human(used)} in\n" + "\n".join(f"  {f}" for f in folders)
        + "\n\nYes deletes them for good. No keeps them; you can delete the folder yourself later.", ask=True)
    for lnk in shortcuts():
        lnk.unlink(missing_ok=True)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass
    if ac:
        remove_run_apps(ac)
    if app and app.is_dir() and not paths.is_link(app):
        shutil.rmtree(app, ignore_errors=True)
    notes = remove_traces(delete_data, folders)
    message("CrashReport is removed." + "".join(f"\n\n{n}" for n in notes))
    # This exe runs from target_dir, so the folder goes once every CrashReport process has exited: this one,
    # in a onefile build the launcher that started it, and a window that started this uninstall. A log in
    # TEMP only if the folder could not be removed (for a bug report).
    env = dict(os.environ, CR_DIR=str(target_dir))
    script = ("& { Get-Process -Name CrashReport -ErrorAction SilentlyContinue | Wait-Process -Timeout 60 "
              "-ErrorAction SilentlyContinue; Start-Sleep -Seconds 1; "
              "try { Remove-Item -LiteralPath $env:CR_DIR -Recurse -Force -ErrorAction Stop } "
              "catch { $_ | Out-String | Set-Content (Join-Path $env:TEMP 'crashreport-uninstall.log') } }")
    # CREATE_NO_WINDOW, not DETACHED_PROCESS: without a console PowerShell exits at once and runs nothing.
    # Started in TEMP: a process whose working folder is target_dir would keep it from being deleted.
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                     env=env, cwd=os.environ.get("TEMP") or None, creationflags=NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
