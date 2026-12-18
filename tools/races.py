"""Races and their report videos, for the desktop tool (tools/report_app.pyw, D26).

A race is a race-session log (session_type 3) in <output_dir>\\logs. For each one this finds its autosaved
race replay, the player's incidents (tools/find_incidents.py), and the videos already made for it.
record_race() makes the videos: tools/ac_offline.ps1 plays the replay with the report view while OBS
records (D15 to D22), then tools/make_package.py names them (D23). A race that is done gets a
<output_dir>\\director\\<log>.processed marker (D25). Incidents are numbered 1.. in their incidents.json; each one
is recorded, or left out by the user before recording (<log>.skip.json, D43), or still to record.
"""
import configparser
import ctypes
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import find_incidents  # noqa: E402
import make_package  # noqa: E402
import paths  # noqa: E402

STEPS_PER_CAR = 2  # chase, cockpit (director.lua), plus one top view per incident


def documents() -> Path:
    """The user's Documents folder (may be redirected, e.g. to OneDrive)."""
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:  # CSIDL_PERSONAL
        return Path(buf.value)
    return Path.home() / "Documents"


def read_settings(path: Path | None = None) -> configparser.ConfigParser:
    ini = configparser.ConfigParser(inline_comment_prefixes=(";",), strict=False, interpolation=None)
    ini.read(path or SETTINGS, encoding="utf-8")
    return ini


def output_dir(ini: configparser.ConfigParser) -> Path:
    value = ini.get("OUTPUT", "output_dir", fallback="").strip()
    return Path(value) if value else documents() / "CrashReport"


@dataclass
class Race:
    log: Path
    header: dict
    started: datetime            # UTC
    deadline: datetime           # UTC, R17
    server: str
    replay: Path | None
    state: str                   # new, no incidents, videos ready, not reporting, no replay, window closed
    incidents: list = field(default_factory=list)
    incidents_file: Path | None = None
    recorded: set = field(default_factory=set)    # incident ids (1..) with a video
    skipped: dict = field(default_factory=dict)   # incident id -> the user's reason not to record it (D43)
    record_ids: list | None = None                # what the next run records; None: every pending incident

    @property
    def pending(self) -> list[int]:
        """Incident ids still to record: no video, and not left out by the user."""
        return [n for n in range(1, len(self.incidents) + 1) if n not in self.recorded and n not in self.skipped]

    @property
    def to_record(self) -> list[int]:
        return self.pending if self.record_ids is None else self.record_ids

    @property
    def title(self) -> str:
        return f"{self.started.astimezone():%a %d %b %H:%M}  {self.header.get('track_name') or self.header['track_id']}"

    @property
    def steps(self) -> int:
        return sum(STEPS_PER_CAR * (1 + len(self.incidents[n - 1]["other_cars"])) + 1 for n in self.to_record)


def header_of(log: Path) -> dict:
    with log.open(encoding="utf-8") as f:
        return json.loads(f.readline())


def parse_utc(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def log_seconds(log: Path) -> float:
    """How long the log ran: sim time of its last line minus its header's (0 if unreadable)."""
    try:
        with log.open("rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 1_000_000))
            last = json.loads(f.read().decode("utf-8", "replace").rstrip().rsplit("\n", 1)[-1])
        return max(0.0, last["sim_time_s"] - header_of(log)["sim_time_s"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0


def find_replay(header: dict, replay_dir: Path, seconds: float = 0) -> Path | None:
    """AC's autosaved race replay of this race: the first AC_*_R_*_<track>_<layout>.acreplay saved near or
    after the log's end. At the race start AC saves the qualifying replay with the same time, hence the _R_.
    A restarted race starts a new log, and AC saves the previous start's replay a second later (2026-12-15),
    so a replay only counts if saved after the race's second half began (or a minute before its end)."""
    started = parse_utc(header["started_iso"]).timestamp()
    after = started + max(seconds / 2, seconds - 60)
    pattern = f"AC_*_R_*_{header['track_id']}_{header.get('track_layout', '')}.acreplay"
    found = [p for p in replay_dir.glob(pattern) if p.stat().st_mtime > after]
    return min(found, key=lambda p: p.stat().st_mtime) if found else None


def marker(out: Path, log: Path) -> Path:
    return out / "director" / f"{log.stem}.processed"


def skip_file(out: Path, log: Path) -> Path:
    return out / "director" / f"{log.stem}.skip.json"


def load_skips(out: Path, log: Path) -> dict[int, str]:
    """Incidents the user chose not to record (D43): id -> "my fault" or "racing incident"."""
    try:
        return {int(k): v for k, v in json.loads(skip_file(out, log).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def set_skip(out: Path, log: Path, incident: int, reason: str) -> None:
    """Leave an incident out of recording for the user's reason, or ("") record it after all."""
    skips = load_skips(out, log)
    if reason:
        skips[incident] = reason
    else:
        skips.pop(incident, None)
    path = skip_file(out, log)
    if skips:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({str(k): v for k, v in sorted(skips.items())}, indent=2), encoding="utf-8")
    elif path.is_file():
        path.unlink()


def load_incidents(out: Path, log: Path) -> tuple[Path, list]:
    """The player's incidents in a race log, cached next to the director logs."""
    path = out / "director" / f"{log.stem}.incidents.json"
    if not path.is_file() or path.stat().st_mtime < log.stat().st_mtime:
        path.parent.mkdir(parents=True, exist_ok=True)
        find_incidents.main([str(log), "-o", str(path)])
    return path, json.loads(path.read_text(encoding="utf-8"))["incidents"]


def list_races(out: Path, replay_dir: Path, lfm_plus: bool = False, now: datetime | None = None) -> list[Race]:
    """Every race log, newest first, with what is left to do for it."""
    now = now or datetime.now(timezone.utc)
    races = []
    for log in sorted((out / "logs").glob("*.jsonl"), reverse=True):
        try:
            header = header_of(log)
        except (OSError, ValueError):
            continue
        if header.get("session_type") != 3:
            continue
        started = parse_utc(header["started_iso"])
        race = Race(log, header, started, started + timedelta(hours=72 if lfm_plus else 48),
                    make_package.server_id(header.get("server_name", "")) or header["track_id"],
                    find_replay(header, replay_dir, log_seconds(log)), "new")
        done = marker(out, log)
        if done.is_file() and "no incidents" in done.read_text(encoding="utf-8"):
            race.state = "no incidents"
        elif race.deadline <= now:
            race.state = "window closed"
        else:
            race.incidents_file, race.incidents = load_incidents(out, log)
            race.recorded = {v["incident"]["id"] for v in videos_of(out, race)}
            race.skipped = load_skips(out, log)
            if not race.incidents:
                race.state = "no incidents"
                done.write_text(f"{now:%Y-%m-%dT%H:%M:%S} no incidents\n", encoding="utf-8")
            elif not race.pending:
                race.state = "videos ready" if race.recorded else "not reporting"
            elif race.replay is None:
                race.state = "no replay"
        races.append(race)
    return races


def videos_of(out: Path, race: Race) -> list[dict]:
    """Report data (make_package.py) of the videos made for this race whose file still exists, or that
    CrashReport deleted itself (video.deleted, D35: the card stays, without the video)."""
    found = []
    for path in sorted((out / "director" / "reports").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        same = data.get("race", {}).get("session_start_iso") == race.header["started_iso"]
        video = data.get("video", {})
        if same and video.get("file") and (Path(video["file"]).is_file() or video.get("deleted")):
            data["_path"] = str(path)  # for save_report
            found.append(data)
    return sorted(found, key=lambda d: d["incident"]["id"])


def save_report(data: dict) -> None:
    """Write back report data from videos_of() after the desktop tool added youtube_url or filed."""
    path = Path(data["_path"])
    clean = {k: v for k, v in data.items() if not k.startswith("_")}
    path.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")


def thumbnail(out: Path, data: dict) -> Path | None:
    """The OBS screenshot of the reporter's chase view just after the contact (director.lua), if there is one."""
    run = data.get("video", {}).get("director_run")
    if not run:
        return None
    played_as = data["video"].get("director_incident", data["incident"]["id"])  # D43: its number in that run
    shots = sorted((out / "director" / "shots").glob(f"{run}_i{played_as}_s1_*.png"))
    return shots[0] if shots else None


def lfm_plus(ini: configparser.ConfigParser) -> bool:
    """settings.ini [OUTPUT] lfm_plus: 72 h to report instead of 48 h (R17)."""
    return ini.get("OUTPUT", "lfm_plus", fallback="false").strip().lower() in ("true", "1", "yes")


def max_reports(ini: configparser.ConfigParser) -> int:
    """settings.ini [OUTPUT] max_reports: LFM's reports per race (2, or 3 with LFM+; R1)."""
    try:
        return int(ini.get("OUTPUT", "max_reports", fallback="3" if lfm_plus(ini) else "2"))
    except ValueError:
        return 2


def find_ac_dir() -> Path | None:
    """Assetto Corsa in Steam's default library or one listed in libraryfolders.vdf."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
    except OSError:
        return None
    libraries = [steam]
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    if vdf.is_file():
        libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace"))]
    for lib in libraries:
        ac = lib / "steamapps" / "common" / "assettocorsa"
        if (ac / "acs.exe").is_file():
            return ac
    return None


# settings.ini as the in-game app reads it (paths.settings_file).
SETTINGS = paths.settings_file(find_ac_dir)


def running(image: str) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"], capture_output=True, text=True,
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return image.lower() in out.lower()


def progress(lines: list[dict], total_steps: int) -> tuple[int, str]:
    """Steps finished and a line of text, from the director log of a running replay run."""
    done, text = 0, "AC is loading the replay"
    drivers, incident = {}, ""
    for row in lines:
        kind = row.get("type")
        if kind == "incident":
            drivers = row.get("drivers", {})
            incident = f"incident {row['incident']} of {row['of']}"
            text = f"{incident}: starting the recording"
        elif kind == "step":
            name = make_package.display(drivers.get(str(row["car"]), f"car {row['car']}"))
            view = {"chase": "chase camera", "cockpit": "cockpit", "top": "from above"}.get(row["view"], row["view"])
            text = f"{incident}: {name}, {view}"
        elif kind == "step_end":
            done += 1
        elif kind == "recording_stopped":
            text = f"{incident}: saving the video"
        elif kind == "done":
            text = "closing AC"
    return min(done, total_steps), text


def read_log_lines(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass  # the last line may be half written
    return rows


def record_race(race: Race, out: Path, ac_dir: Path, lfm_plus: bool, on_progress) -> list[tuple[Path, list[str], str]]:
    """Play the race's replay with the report view while OBS records each incident, then name the videos.
    on_progress(steps_done, text) is called about twice a second. Returns make_package.build's results."""
    if not race.header.get("track_layout"):
        raise RuntimeError("Tracks without a layout are not supported yet.")  # ac_offline.ps1 -File cannot pass ''
    car = next(c["car_id"] for c in race.header["cars"] if c["car_index"] == race.header.get("player_car_index", 0))
    director = out / "director"
    ids = list(race.to_record)
    if not ids:
        return []
    played = race.incidents_file
    if ids != list(range(1, len(race.incidents) + 1)):  # some of them (D43): the director plays this file's
        everything = json.loads(race.incidents_file.read_text(encoding="utf-8"))
        everything["incidents"] = [race.incidents[n - 1] for n in ids]
        played = director / f"{race.log.stem}.run.json"
        played.write_text(json.dumps(everything, indent=2), encoding="utf-8")
    start = time.time()
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(paths.AC_OFFLINE),
           "-Replay", str(race.replay), "-Incidents", str(played), "-AcDir", str(ac_dir),
           "-Track", race.header["track_id"], "-Layout", race.header["track_layout"], "-Car", car,
           "-Seconds", str(60 + 150 * len(ids)), "-ShotEvery", "0", "-AppOutput", str(out),
           "-OutRoot", str(out / "runs")]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    run = None
    while proc.poll() is None:
        time.sleep(0.5)
        logs = [p for p in director.glob("*.jsonl") if p.stat().st_mtime >= start]
        if logs:
            run = max(logs, key=lambda p: p.stat().st_mtime)
            on_progress(*progress(read_log_lines(run), race.steps))
        else:
            on_progress(0, "AC is loading the replay")
    err = proc.stderr.read().strip()
    if proc.returncode != 0:
        raise RuntimeError(f"The replay run failed: {err.splitlines()[-1] if err else proc.returncode}")
    rows = read_log_lines(run) if run else []
    aborted = next((r.get("error") for r in rows if r.get("type") == "aborted"), None)
    if aborted:
        # Only CrashReport's own OBS is used (D41), started fresh for this race: this should not happen any more.
        raise RuntimeError(f"CrashReport's OBS answered \"{aborted}\", so this race wasn't recorded. Press the "
                           "button again.")
    if not any(r.get("type") == "done" for r in rows):
        raise RuntimeError(f"The replay run did not finish. See the newest folder in {out / 'runs'}.")
    results = make_package.build(race.incidents_file, run, out, lfm_plus, only=ids)
    if all(not problems for _, problems, _ in results):
        marker(out, race.log).write_text("\n".join(str(v) for v, _, _ in results) + "\n", encoding="utf-8")
    return results
