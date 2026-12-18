"""Keeping CrashReport's data folder in bounds (D35) and taking it away on uninstall (D36).

The data folder (settings.ini [OUTPUT] output_dir, default Documents\\CrashReport) holds what CrashReport makes:
  logs\\                       race logs of the in-game app, one per session
  director\\                   per race <log>.incidents.json and <log>.processed; per replay run <run>.jsonl;
                              reports\\*.json (report data, one per video); shots\\<run>_i<n>_s<k>_*.png
  runs\\<yyyyMMdd_HHmmss>\\     ac_offline.ps1's evidence of each replay run (run.txt, CSP log)
  videos\\                     OBS's recording folder; make_package.py moves each video out of it
  <date>_<track>_<session>\\   the named videos (make_package.py)
plus, before D35, a copy of each recorded replay in Documents\\Assetto Corsa\\replay (run.txt names it).

prune() deletes what is older than the user's keep times ([DATA] in settings.ini), never anything of a race
whose report window (R17) is still open, and keeps a race's log as long as one of its videos stays.
Only paths CrashReport makes are touched, so a data folder shared with other files is safe.
"""
import configparser
import ctypes
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import races  # noqa: E402

KEEP_LOGS_DAYS, KEEP_VIDEOS_DAYS = 7, 14
KEEP_CHOICES = (7, 14, 30, 90, 0)  # 0: forever; every choice is longer than LFM+'s 72 h report window
WINDOW = timedelta(hours=72)       # R17, the longer of the two windows, so it holds for LFM and LFM+
DATA_KEYS = ("keep_logs_days", "keep_videos_days", "delete_video_when_done")
RACE_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}_")
RUN_REPLAY = re.compile(r"^replay: (.+?), track: ", re.M)


# --- settings --------------------------------------------------------------------------------------
def _days(ini: configparser.ConfigParser, key: str, default: int) -> int:
    try:
        return max(0, int(ini.get("DATA", key, fallback=str(default)).strip()))
    except ValueError:
        return default


def data_settings(ini: configparser.ConfigParser) -> dict:
    """settings.ini [DATA], with the defaults for installs from before D35."""
    old = ini.get("DATA", "old_output_dirs", fallback="")
    return {"keep_logs_days": _days(ini, "keep_logs_days", KEEP_LOGS_DAYS),
            "keep_videos_days": _days(ini, "keep_videos_days", KEEP_VIDEOS_DAYS),
            "delete_video_when_done": ini.get("DATA", "delete_video_when_done", fallback="false").strip().lower()
            in ("true", "1", "yes"),
            "old_output_dirs": [Path(p.strip()) for p in old.split("|") if p.strip()]}


# --- what belongs to which race ---------------------------------------------------------------------
@dataclass
class RaceData:
    log: Path | None                                     # None: report data whose log is gone
    started: datetime                                    # UTC
    reports: list[Path] = field(default_factory=list)   # report data (director\reports\*.json)
    runs: set[str] = field(default_factory=set)          # director runs that recorded it


def _started(log: Path) -> tuple[datetime, str]:
    try:
        header = races.header_of(log)
        return races.parse_utc(header["started_iso"]), header["started_iso"]
    except (OSError, ValueError, KeyError):
        return datetime.fromtimestamp(log.stat().st_mtime, timezone.utc), ""


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def race_data(out: Path) -> list[RaceData]:
    """Every log in <out>\\logs with the report data made for it (matched on the session start, as
    races.videos_of does)."""
    reports = [(p, _read(p)) for p in sorted((out / "director" / "reports").glob("*.json"))]
    found = []
    for log in sorted((out / "logs").glob("*.jsonl")):
        started, iso = _started(log)
        race = RaceData(log, started)
        for path, data in reports:
            if iso and data.get("race", {}).get("session_start_iso") == iso:
                race.reports.append(path)
                if data.get("video", {}).get("director_run"):
                    race.runs.add(data["video"]["director_run"])
        found.append(race)
    claimed = {p for r in found for p in r.reports}
    for path, data in reports:  # report data whose log the user deleted: still pruned by its race's date
        if path not in claimed:
            try:
                started = races.parse_utc(data["race"]["session_start_iso"])
            except (KeyError, ValueError, TypeError):
                started = _mtime(path)
            race = RaceData(None, started, [path], {data.get("video", {}).get("director_run")} - {None})
            found.append(race)
    return found


def video_of(data: dict) -> Path | None:
    file = data.get("video", {}).get("file")
    return Path(file) if file else None


def _size(path: Path) -> int:
    try:
        if path.is_dir():
            return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
        return path.stat().st_size if path.is_file() else 0
    except OSError:
        return 0


class _Tally:
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run  # count only: what a change of the keep times would delete
        self.files, self.bytes, self.videos = 0, 0, 0

    def delete(self, path: Path) -> bool:
        """Delete a file or folder; False when it is in use (a video open in a player: next time)."""
        if not path.exists():
            return True
        size = _size(path)
        try:
            if not self.dry_run:
                shutil.rmtree(path) if path.is_dir() else path.unlink()
        except OSError:
            return False
        self.files += 1
        self.bytes += size
        return True

    def result(self) -> dict:
        return {"files": self.files, "bytes": self.bytes, "videos": self.videos}


def mark_deleted(report: Path, why: str, now: datetime | None = None) -> None:
    """The report data stays (the card shows "Video deleted"); the video's path stays in it for the name."""
    data = _read(report)
    if not data:
        return
    data.setdefault("video", {})["deleted"] = {"at": f"{(now or datetime.now(timezone.utc)):%Y-%m-%dT%H:%M:%SZ}",
                                               "why": why}
    report.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _remove_empty(folder: Path) -> None:
    try:
        folder.rmdir()  # only when empty
    except OSError:
        pass


# --- prune ------------------------------------------------------------------------------------------
def prune(out: Path, keep_logs_days: int, keep_videos_days: int, replay_root: Path | None = None,
          now: datetime | None = None, dry_run: bool = False) -> dict:
    """Delete (for good: the point is the space) what is older than the keep times. 0 days keeps forever.
    Returns {files, bytes, videos} for the page to say what was freed, or with dry_run what would be."""
    now = now or datetime.now(timezone.utc)
    tally = _Tally(dry_run)
    log_cutoff = now - timedelta(days=keep_logs_days) if keep_logs_days else None
    video_cutoff = now - timedelta(days=keep_videos_days) if keep_videos_days else None
    shots = out / "director" / "shots"
    kept_files: set[Path] = set()
    kept_runs: set[str] = set()
    for race in race_data(out):
        open_window = now < race.started + WINDOW
        videos_left = False
        for report in race.reports:
            data = _read(report)
            video = video_of(data)
            if video is None or not video.is_file():
                continue
            if open_window or not video_cutoff or race.started >= video_cutoff or not tally.delete(video):
                videos_left = True
                continue
            tally.videos += 1
            played_as = data["video"].get("director_incident", data["incident"]["id"])
            for shot in shots.glob(f"{data['video'].get('director_run', '?')}_i{played_as}_*"):
                tally.delete(shot)
            if not dry_run:
                mark_deleted(report, f"kept {keep_videos_days} days", now)
                if RACE_DIR.match(video.parent.name):
                    _remove_empty(video.parent)
        files = [*race.reports, *(out / "director" / f"{run}.jsonl" for run in race.runs)]
        if race.log is not None:
            files += [race.log, races.marker(out, race.log), out / "director" / f"{race.log.stem}.incidents.json",
                      races.skip_file(out, race.log), out / "director" / f"{race.log.stem}.run.json"]
        if open_window or videos_left or not log_cutoff or race.started >= log_cutoff:
            kept_files.update(files)
            kept_runs.update(race.runs)
            continue
        for path in files:
            tally.delete(path)
        for run in race.runs:
            for shot in shots.glob(f"{run}_*"):
                tally.delete(shot)
    if log_cutoff:
        _sweep(out, log_cutoff, kept_files, kept_runs, tally, replay_root)
    if video_cutoff:  # recordings OBS left behind when naming them failed
        for left in (out / "videos").glob("*.mp4"):
            if _mtime(left) < video_cutoff:
                tally.delete(left)
    return tally.result()


def _mtime(path: Path) -> datetime:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    except OSError:
        return datetime.now(timezone.utc)


def _sweep(out: Path, cutoff: datetime, kept_files: set[Path], kept_runs: set[str], tally: _Tally,
           replay_root: Path | None) -> None:
    """What no kept race claims and is older than the log keep time: director logs of failed runs, their
    shots, and ac_offline.ps1's run folders with the replay copies they made."""
    director = out / "director"
    prefixes = tuple(f"{run}_" for run in kept_runs)
    for path in [*director.glob("*.jsonl"), *director.glob("*.incidents.json"), *director.glob("*.processed"),
                 *director.glob("*.skip.json"), *director.glob("*.run.json")]:
        if path not in kept_files and _mtime(path) < cutoff:
            tally.delete(path)
    for shot in (director / "shots").glob("*"):
        if not (prefixes and shot.name.startswith(prefixes)) and _mtime(shot) < cutoff:
            tally.delete(shot)
    for run in (out / "runs").glob("*"):
        if run.is_dir() and _mtime(run) < cutoff:
            if replay_root is not None:
                for copy in replay_copies_of(run, replay_root):
                    tally.delete(copy)
            tally.delete(run)


# --- replay copies (ac_offline.ps1 before D35) --------------------------------------------------------
def replay_copies_of(run: Path, replay_root: Path) -> list[Path]:
    """The replay copy one replay run made in AC's replay folder (named on the first line of its run.txt)."""
    try:
        text = (run / "run.txt").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    found = []
    for name in RUN_REPLAY.findall(text):
        copy = replay_root / Path(name).name  # only straight in the replay folder, never temp\ (AC's own)
        if copy.suffix.lower() == ".acreplay" and copy.is_file():
            found.append(copy)
    return found


def replay_copies(out: Path, replay_root: Path) -> list[Path]:
    copies = []
    for run in (out / "runs").glob("*"):
        copies += [c for c in replay_copies_of(run, replay_root) if c not in copies]
    return copies


# --- one video, by the user's choice ---------------------------------------------------------------------
def done_videos(out: Path) -> list[tuple[Path, Path]]:
    """(report data, video) of every video still on disk whose card is done: filed or not reported (D33)."""
    found = []
    for report in sorted((out / "director" / "reports").glob("*.json")):
        data = _read(report)
        video = video_of(data)
        if (data.get("filed") or data.get("not_reported")) and video is not None and video.is_file():
            found.append((report, video))
    return found


class _SHFILEOPSTRUCTW(ctypes.Structure):
    from ctypes import wintypes as _w
    _fields_ = [("hwnd", _w.HWND), ("wFunc", _w.UINT), ("pFrom", _w.LPCWSTR), ("pTo", _w.LPCWSTR),
                ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", _w.BOOL), ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", _w.LPCWSTR)]


FO_DELETE = 3
FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 0x4, 0x10, 0x40, 0x400


def recycle(path: Path) -> bool:
    """Send a file to the Recycle Bin, so a slip can be undone. Windows deletes it for good where there is no
    Recycle Bin (a network drive). Returns whether the file is gone."""
    op = _SHFILEOPSTRUCTW(wFunc=FO_DELETE, pFrom=str(path.resolve()) + "\0",  # ctypes adds the second \0
                          fFlags=FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return not path.exists()


# --- space used, and everything at uninstall ---------------------------------------------------------------
def race_folders(out: Path) -> list[Path]:
    """The folders make_package.py put videos in: <out>\\<date>_<track>_<session>."""
    folders = set()
    for report in (out / "director" / "reports").glob("*.json"):
        video = video_of(_read(report))
        if video is not None and video.parent.parent == out and RACE_DIR.match(video.parent.name):
            folders.add(video.parent)
    return sorted(folders)


def usage(out: Path) -> dict:
    """Bytes CrashReport uses in the data folder: race logs, videos, everything else of its own."""
    videos = sum(_size(f) for f in race_folders(out)) + _size(out / "videos")
    return {"logs": _size(out / "logs"), "videos": videos,
            "other": _size(out / "director") + _size(out / "runs")}


def remove_data(out: Path, replay_root: Path | None = None) -> None:
    """Uninstall (D36): everything CrashReport made in this data folder, then the folder if nothing else is in
    it. Files of the user's own in a shared folder stay."""
    if replay_root is not None:
        for copy in replay_copies(out, replay_root):
            copy.unlink(missing_ok=True)
    for folder in race_folders(out):
        for report in (out / "director" / "reports").glob("*.json"):
            video = video_of(_read(report))
            if video is not None and video.parent == folder:
                video.unlink(missing_ok=True)
        _remove_empty(folder)
    for name in ("logs", "director", "runs", "videos"):
        shutil.rmtree(out / name, ignore_errors=True)
    _remove_empty(out)


def human(n: int) -> str:
    for unit, size in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= size:
            return f"{n / size:.1f} {unit}" if n < 10 * size else f"{n / size:.0f} {unit}"
    return f"{n} bytes"
