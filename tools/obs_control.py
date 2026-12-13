"""OBS for the desktop tool (D27): make sure obs-websocket is on, start OBS when it is not running, close it
again afterwards only if this tool started it. The profile and scene collection used while recording are
switched and restored by app/CrashReport/obs.lua (D19); this file never touches the user's profile or scenes.

obs-websocket's settings (OBS 28+, seen on OBS 33): %APPDATA%\\obs-studio\\plugin_config\\obs-websocket\\
config.json with server_enabled, server_port, auth_required, server_password. OBS reads it at start, so it
is only changed while OBS is closed, after a one-time backup (config.json.crashreport-backup).
"""
import json
import os
import secrets
import socket
import subprocess
import time
from pathlib import Path

CONFIG = Path(os.environ.get("APPDATA", "")) / "obs-studio" / "plugin_config" / "obs-websocket" / "config.json"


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


def set_ini_value(path: Path, section: str, key: str, value: str) -> None:
    """Set key = value in [section] of an ini file, keeping every other line and comment."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    out, in_section, done = [], False, False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            if in_section and not done:
                out.append(f"{key} = {value}")
                done = True
            in_section = stripped.lower() == f"[{section.lower()}]"
        elif in_section and not done and stripped.split("=")[0].strip().lower() == key.lower() and "=" in stripped:
            comment = line[line.index(";"):] if ";" in line else ""
            out.append(f"{key} = {value}" + (f"   {comment}" if comment else ""))
            done = True
            continue
        out.append(line)
    if not done:
        if not in_section:
            out += ["", f"[{section}]"]
        out.append(f"{key} = {value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def prepare_websocket(settings: Path, config: Path = CONFIG, port: int = 4455, obs_running: bool = False) -> tuple[int, str]:
    """Turn obs-websocket on with a password and put port and password in settings.ini. Keeps the user's own
    password if they set one. With OBS running only settings.ini is written (OBS reads its config at start).
    Returns (port, password)."""
    data = json.loads(config.read_text(encoding="utf-8")) if config.is_file() else {}
    password = data.get("server_password") or secrets.token_urlsafe(12)
    wanted = {"server_enabled": True, "auth_required": True, "server_password": password,
              "server_port": data.get("server_port") or port}
    if any(data.get(k) != v for k, v in wanted.items()):
        if obs_running:
            raise RuntimeError("OBS is open but its websocket is off. Close OBS: CrashReport turns the websocket on "
                               "and starts OBS itself.")
        backup = config.with_name(config.name + ".crashreport-backup")
        if config.is_file() and not backup.exists():
            backup.write_bytes(config.read_bytes())
        data.update(wanted)
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps(data, indent=4), encoding="utf-8")
    set_ini_value(settings, "OBS", "record", "true")
    set_ini_value(settings, "OBS", "obs_port", str(wanted["server_port"]))
    set_ini_value(settings, "OBS", "obs_password", password)
    return wanted["server_port"], password


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def start(settings: Path, timeout_s: float = 60) -> subprocess.Popen:
    """Start OBS (OBS must not be running): websocket on, minimized to the tray, then wait for the websocket."""
    exe = obs_exe()
    if exe is None:
        raise RuntimeError("OBS Studio is not installed. Install it from obsproject.com, then try again.")
    port, _ = prepare_websocket(settings)
    proc = subprocess.Popen([str(exe), "--minimize-to-tray", "--disable-updater"], cwd=str(exe.parent))
    end = time.time() + timeout_s
    while time.time() < end:
        if port_open(port):
            time.sleep(2)  # let OBS finish loading its scenes before the app switches them
            return proc
        if proc.poll() is not None:
            raise RuntimeError(f"OBS closed right after starting (code {proc.returncode}).")
        time.sleep(0.5)
    raise RuntimeError("OBS started but its websocket did not answer within a minute.")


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
