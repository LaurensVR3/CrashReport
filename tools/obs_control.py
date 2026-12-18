"""OBS for the desktop tool (D41): CrashReport records with its own OBS, next to the user's, so the user's OBS,
its profiles, scenes and websocket settings are never touched and the user can keep streaming or recording.

The own OBS is the user's OBS install, not a copy: %LOCALAPPDATA%\\CrashReport\\obs holds a junction to each of
the install's folders (bin, data, obs-plugins, ...) and a real config folder. Started from that folder with
--portable, OBS keeps its settings in ..\\..\\config relative to the exe's path as started; --multi lets it run
next to the user's OBS (spike S8, A30). Its obs-websocket gets its own port and password, written to
settings.ini [OBS] for the in-game app. The profile and scene collection it records with are made by
app/CrashReport/obs.lua (D19), inside this OBS.
"""
import json
import os
import secrets
import socket
import subprocess
import time
from pathlib import Path

import paths

OWN_DIR = paths.LOCAL / "CrashReport" / "obs"
OWN_PORTS = range(4460, 4480)
OWN_ARGS = ["--portable", "--multi", "--minimize-to-tray", "--disable-updater", "--disable-shutdown-check"]
NO_WINDOW = subprocess.CREATE_NO_WINDOW


def obs_exe() -> Path | None:
    import winreg
    roots = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OBS Studio") as key:
            roots.append(Path(winreg.QueryValueEx(key, "")[0]))
    except OSError:
        pass
    roots.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "obs-studio")
    for root in roots:
        exe = root / "bin" / "64bit" / "obs64.exe"
        if exe.is_file():
            return exe
    return None


def set_ini_value(path: Path, section: str, key: str, value: str, sep: str = " = ") -> None:
    """Set key = value in [section] of an ini file, keeping every other line and comment. OBS's own ini files
    need sep="=": OBS does not see a key written with spaces around the = (2026-12-18)."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []  # OBS writes a BOM
    out, in_section, done = [], False, False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            if in_section and not done:
                out.append(f"{key}{sep}{value}")
                done = True
            in_section = stripped.lower() == f"[{section.lower()}]"
        elif in_section and not done and stripped.split("=")[0].strip().lower() == key.lower() and "=" in stripped:
            comment = line[line.index(";"):] if ";" in line else ""
            out.append(f"{key}{sep}{value}" + (f"   {comment}" if comment else ""))
            done = True
            continue
        out.append(line)
    if not done:
        if not in_section:
            out += ["", f"[{section}]"]
        out.append(f"{key}{sep}{value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def link_install(exe: Path, own: Path = OWN_DIR) -> Path:
    """Junctions in own to each folder of the OBS install exe belongs to (<root>\\bin\\64bit\\obs64.exe); a
    junction that points elsewhere (OBS moved) is made again, one whose folder is gone is removed. Returns the
    own OBS's exe."""
    root = exe.parents[2]
    own.mkdir(parents=True, exist_ok=True)
    wanted = {d.name.lower(): d for d in root.iterdir() if d.is_dir() and d.name.lower() != "config"}
    for link in own.iterdir():
        if paths.is_link(link) and (link.name.lower() not in wanted
                                    or os.path.realpath(link) != os.path.realpath(wanted[link.name.lower()])):
            os.rmdir(link)  # the junction itself, never the folder it points to
    for name, src in wanted.items():
        link = own / src.name
        if not link.exists():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(src)], check=True, capture_output=True,
                           creationflags=NO_WINDOW)
    return own / exe.relative_to(root)


def own_config(own: Path = OWN_DIR) -> tuple[int, str]:
    """The own OBS's websocket on (its port and password kept once chosen) and no first-run wizard. Returns
    (port, password)."""
    cfg = own / "config" / "obs-studio"
    ws = cfg / "plugin_config" / "obs-websocket" / "config.json"
    data = json.loads(ws.read_text(encoding="utf-8")) if ws.is_file() else {}
    port = data.get("server_port") if data.get("server_port") in OWN_PORTS else None
    if port is None or port_open(port):
        port = next((p for p in OWN_PORTS if not port_open(p)), OWN_PORTS[0])
    data.update(server_enabled=True, server_port=port, auth_required=True, alerts_enabled=False, first_load=False,
                server_password=data.get("server_password") or secrets.token_urlsafe(12))
    ws.parent.mkdir(parents=True, exist_ok=True)
    ws.write_text(json.dumps(data, indent=4), encoding="utf-8")
    for name in ("user.ini", "global.ini"):  # OBS 31+ reads user.ini, older global.ini
        if not (cfg / name).is_file():
            (cfg / name).write_text("[General]\nFirstRun=true\n", encoding="utf-8")
        # No "OBS is still currently active" question when CrashReport closes its OBS while it records (a run
        # the user stopped halfway, 2026-12-17): OBS would show its window and wait for a click.
        set_ini_value(cfg / name, "General", "ConfirmOnExit", "false", sep="=")
    return port, data["server_password"]


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def own_running(own: Path = OWN_DIR) -> list[int]:
    """Process ids of an own OBS still running (a run that stopped halfway); the user's OBS never matches."""
    # No double quotes: they do not survive the trip through the command line to PowerShell.
    script = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'obs64.exe' } | "
              "ForEach-Object { [string]$_.ProcessId + [char]9 + $_.CommandLine }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                         creationflags=NO_WINDOW).stdout
    mine = str(own).lower()
    return [int(line.split("\t")[0]) for line in out.splitlines() if "\t" in line and mine in line.lower()]


def start(settings: Path, timeout_s: float = 60) -> subprocess.Popen:
    """Start CrashReport's own OBS, minimized to the tray, and wait for its websocket. The user's OBS may run."""
    exe = obs_exe()
    if exe is None:
        raise RuntimeError("OBS Studio is not installed. Install it from obsproject.com, then try again.")
    for pid in own_running():  # left by a run that stopped halfway
        close_pid(pid)
    own_exe = link_install(exe)
    port, password = own_config()
    set_ini_value(settings, "OBS", "record", "true")
    set_ini_value(settings, "OBS", "obs_host", "127.0.0.1")
    set_ini_value(settings, "OBS", "obs_port", str(port))
    set_ini_value(settings, "OBS", "obs_password", password)
    proc = subprocess.Popen([str(own_exe), *OWN_ARGS], cwd=str(own_exe.parent))
    end = time.time() + timeout_s
    while time.time() < end:
        if port_open(port):
            time.sleep(2)  # let OBS finish loading its scenes before the app switches them
            return proc
        if proc.poll() is not None:
            raise RuntimeError(f"OBS closed right after starting (code {proc.returncode}).")
        time.sleep(0.5)
    stop(proc, 5)
    raise RuntimeError("OBS started but its websocket did not answer within a minute.")


def remove_own(own: Path = OWN_DIR) -> None:
    """Uninstall: the own OBS's junctions (never what they point to), then its config."""
    if own.is_dir():
        for link in own.iterdir():
            if paths.is_link(link):
                os.rmdir(link)
    import shutil
    shutil.rmtree(own, ignore_errors=True)


def main_windows(pid: int) -> list[int]:
    """Handles of the process's "OBS <version> - Profile: ..." windows, also when hidden in the tray."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            if title.value.startswith("OBS "):
                found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    return found


def close_pid(pid: int, timeout_s: float = 15) -> None:
    """Close an OBS by its process id the way its window would, then wait."""
    import ctypes
    for hwnd in main_windows(pid):
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    end = time.time() + timeout_s
    while time.time() < end and pid in own_running():
        time.sleep(0.5)


def stop(proc: subprocess.Popen | None, timeout_s: float = 30) -> bool:
    """Close OBS the way its own window would (WM_CLOSE to its main window, so no crash-recovery prompt next
    time). Only for an OBS this tool started. Started in the tray, OBS has no visible window, so taskkill's
    close does not reach it (seen 2026-12-13); the message goes to the hidden main window. Returns whether it
    closed."""
    import ctypes
    if proc is None or proc.poll() is not None:
        return True
    for hwnd in main_windows(proc.pid):
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    try:
        proc.wait(timeout_s)
        return True
    except subprocess.TimeoutExpired:
        return False
