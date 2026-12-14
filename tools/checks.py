"""Setup checks for the desktop tool's first-run wizard (D31), and the one-click fixes it offers.

Each check returns a dict the page shows as one row: id, ok, title, detail and optionally fix (a button that
calls fix(id)) or link (a web page). Nothing here runs at import time or touches the network.

- Assetto Corsa: races.find_ac_dir() (Steam libraries).
- Custom Shaders Patch: its files in the AC folder (dwrite.dll and extension\\), not its version.
- The CrashReport app in AC: apps\\lua\\CrashReport\\manifest.ini. link_app() makes the junction setup.ps1 made.
- Replay autosave: Documents\\Assetto Corsa\\cfg\\replay.ini, [AUTOSAVE] ENABLED and [REPLAY] MAX_SIZE_MB
  (format seen on the dev PC, 2026-12-14). fix_replay() turns autosave on and raises the size limit, with a
  backup, and only while AC is closed (AC writes the file itself).
- OBS Studio: obs_control.obs_exe().
"""
import configparser
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import obs_control  # noqa: E402
import paths  # noqa: E402
import races  # noqa: E402

APP = paths.APP_SRC
CONTENT_MANAGER = "https://assettocorsa.club/content-manager.html"
OBS_DOWNLOAD = "https://obsproject.com"
# Content Manager's largest replay size (docs/DEV_SANDBOX.md step 4). TODO(verify): that a full LFM race fits
# (A8, spike S4) and that AC accepts this value when CM did not write it.
REPLAY_SIZE_MB = 2000
REPLAY_SIZE_ENOUGH_MB = 1000
REPLAY_RACES_KEPT = 10  # races.find_replay needs the race's replay to still be there when the tool runs
SETUP_BACKUP = ".crashreport-setup-backup"  # not ac_offline.ps1's .crashreport-backup, which it deletes


def replay_ini() -> Path:
    return races.documents() / "Assetto Corsa" / "cfg" / "replay.ini"


def read_ac_ini(path: Path) -> configparser.ConfigParser:
    ini = configparser.ConfigParser(inline_comment_prefixes=(";",), strict=False, interpolation=None)
    ini.optionxform = str.upper
    ini.read(path, encoding="utf-8-sig")
    return ini


def int_value(ini: configparser.ConfigParser, section: str, key: str, default: int) -> int:
    try:
        return int(ini.get(section, key, fallback=str(default)).strip())
    except ValueError:
        return default


def replay_state(path: Path) -> tuple[bool, int, int]:
    """(autosave on, size limit in MB, races kept) from AC's replay.ini. A missing file is AC's defaults,
    which the wizard treats as off."""
    ini = read_ac_ini(path)
    return (int_value(ini, "AUTOSAVE", "ENABLED", 0) == 1, int_value(ini, "REPLAY", "MAX_SIZE_MB", 0),
            int_value(ini, "AUTOSAVE", "RACE", 0))


def replay_ok(path: Path) -> bool:
    on, size, kept = replay_state(path)
    return on and size >= REPLAY_SIZE_ENOUGH_MB and (kept == -1 or kept >= 2)


def set_ac_value(path: Path, section: str, key: str, value: str) -> None:
    """KEY=VALUE in AC's own style (no spaces), keeping the line's comment and every other line."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    out, in_section, done = [], False, False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            if in_section and not done:
                out.append(f"{key}={value}")
                done = True
            in_section = stripped.strip("[]").upper() == section.upper()
        elif in_section and not done and "=" in stripped and stripped.split("=")[0].strip().upper() == key.upper():
            comment = line[line.index(";"):] if ";" in line else ""
            out.append(f"{key}={value}" + (f" {comment}" if comment else ""))
            done = True
            continue
        out.append(line)
    if not done:
        if not in_section:
            out += ["", f"[{section}]"]
        out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def fix_replay(path: Path) -> None:
    """Autosave on, size limit up to REPLAY_SIZE_MB, at least REPLAY_RACES_KEPT races kept. Values the user
    already set higher stay. One backup next to the file, made only the first time."""
    if races.running("acs.exe"):
        raise RuntimeError("Close Assetto Corsa first: it writes this setting itself when it closes.")
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = path.with_name(path.name + SETUP_BACKUP)
    if path.is_file() and not backup.exists():
        shutil.copyfile(path, backup)
    _, size, kept = replay_state(path)
    set_ac_value(path, "AUTOSAVE", "ENABLED", "1")
    if size < REPLAY_SIZE_MB:
        set_ac_value(path, "REPLAY", "MAX_SIZE_MB", str(REPLAY_SIZE_MB))
    if kept != -1 and kept < REPLAY_RACES_KEPT:
        set_ac_value(path, "AUTOSAVE", "RACE", str(REPLAY_RACES_KEPT))


def csp_installed(ac_dir: Path) -> bool:
    return (ac_dir / "dwrite.dll").is_file() and (ac_dir / "extension").is_dir()


def app_link(ac_dir: Path) -> Path:
    return ac_dir / "apps" / "lua" / "CrashReport"


def app_linked(ac_dir: Path) -> bool:
    return (app_link(ac_dir) / "manifest.ini").is_file()


def on_network_drive(path: Path) -> bool:
    import ctypes
    text = str(path.resolve())
    if text.startswith("\\\\"):
        return True
    return ctypes.windll.kernel32.GetDriveTypeW(text[:3]) == 4  # DRIVE_REMOTE


def link_app(ac_dir: Path, app: Path = APP) -> str:
    """Link the app into AC (apps\\lua\\CrashReport -> this repo's app\\CrashReport) as a junction, which needs
    no admin rights. Anything already there is kept. Returns a line for the user."""
    link = app_link(ac_dir)
    if link.exists() or link.is_symlink():
        if link.is_symlink() or link.resolve() != link.absolute():  # a symlink or junction (3.11 has no is_junction)
            return f"Already linked: {link}"
        raise RuntimeError(f"{link} is a plain folder (a copy?). Delete it and try again, so the game and this "
                           "tool share one settings.ini.")
    if on_network_drive(app):
        raise RuntimeError("CrashReport is on a network drive, which needs a symbolic link made as administrator "
                           "(docs\\DEV_SANDBOX.md step 8). Or put CrashReport on a local drive.")
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(app)], capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    if not app_linked(ac_dir):
        raise RuntimeError(f"Could not link {link} to {app}.")
    return f"Linked {link} -> {app}"


def run_all() -> list[dict]:
    """Every check, in the order the wizard shows them."""
    ac = races.find_ac_dir()
    rows = [{"id": "ac", "ok": ac is not None, "title": "Assetto Corsa",
             "detail": str(ac) if ac else "Not found in your Steam libraries. Install it and run it once."}]
    if ac is None:
        rows.append({"id": "csp", "ok": False, "title": "Custom Shaders Patch", "detail": "Needs Assetto Corsa first."})
        rows.append({"id": "app", "ok": False, "title": "CrashReport app in the game",
                     "detail": "Needs Assetto Corsa first."})
    else:
        csp = csp_installed(ac)
        rows.append({"id": "csp", "ok": csp, "title": "Custom Shaders Patch",
                     "detail": "Installed." if csp else "Not installed. Install it with Content Manager "
                                                        "(Settings > Custom Shaders Patch).",
                     **({} if csp else {"link": {"label": "Get Content Manager", "open": "cm"}})})
        linked = app_linked(ac)
        rows.append({"id": "app", "ok": linked, "title": "CrashReport app in the game",
                     "detail": "Installed: it records your races." if linked else
                     "Not installed yet. It logs each race so CrashReport can find your incidents.",
                     **({} if linked else {"fix": "Install it"})})
    path = replay_ini()
    on, size, kept = replay_state(path)
    ok = replay_ok(path)
    if ok:
        detail = f"On, up to {size} MB per replay."
    elif not on:
        detail = "Off: AC must save each race's replay, or there is nothing to record the videos from."
    elif size < REPLAY_SIZE_ENOUGH_MB:
        detail = f"On, but only {size} MB per replay: too small to hold a whole race."
    else:
        detail = f"On, but AC keeps only {kept} race replay: the next race overwrites it."
    rows.append({"id": "replay", "ok": ok, "title": "Replay autosave", "detail": detail,
                 **({} if ok else {"fix": "Fix it"})})
    obs = obs_control.obs_exe()
    rows.append({"id": "obs", "ok": obs is not None, "title": "OBS Studio",
                 "detail": "Installed. CrashReport sets it up and starts it itself." if obs else
                 "Not installed. CrashReport uses it to record the videos (free).",
                 **({} if obs else {"link": {"label": "Get OBS", "open": "obs"}})})
    return rows


def fix(check_id: str) -> str:
    if check_id == "app":
        ac = races.find_ac_dir()
        if ac is None:
            raise RuntimeError("Assetto Corsa not found.")
        if paths.FROZEN:  # CrashReport.exe carries the app (D32); the repo links it (setup.ps1)
            import install
            result = install.install_app(ac)
            if result == "ac running":
                raise RuntimeError("Close Assetto Corsa first: it has the app loaded.")
            return "The in-game app is installed."
        return link_app(ac)
    if check_id == "replay":
        fix_replay(replay_ini())
        return "Replay autosave is on."
    raise ValueError(check_id)


def set_account(settings: Path, lfm_plus: bool) -> None:
    """LFM+ gives 72 h and 3 reports per race, free LFM 48 h and 2 (R1, R17)."""
    obs_control.set_ini_value(settings, "OUTPUT", "lfm_plus", "true" if lfm_plus else "false")
    obs_control.set_ini_value(settings, "OUTPUT", "max_reports", "3" if lfm_plus else "2")


def setup_done(ini: configparser.ConfigParser) -> bool:
    return ini.get("TOOL", "setup_done", fallback="false").strip().lower() in ("true", "1", "yes")


def mark_setup_done(settings: Path) -> None:
    obs_control.set_ini_value(settings, "TOOL", "setup_done", "true")


if __name__ == "__main__":  # tools/setup.ps1: python checks.py link <AC folder>
    if sys.argv[1:2] != ["link"] or len(sys.argv) != 3:
        sys.exit("usage: checks.py link <Assetto Corsa folder>")
    try:
        print("App in AC: " + link_app(Path(sys.argv[2])))
    except RuntimeError as exc:
        print(f"App in AC: not linked. {exc}")
        sys.exit(1)
