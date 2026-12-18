"""The desktop window's bridge (D31): every call the page (tools/ui) makes, as methods pywebview exposes to
JavaScript as window.pywebview.api.<name>(). Each returns plain JSON-safe data. The logic lives where it did
for the tkinter window (D26 to D29): races.py (races, videos, recording), obs_control.py (OBS), checks.py
(first-run setup), cleanup.py (the data folder's keep times, D35). Events during recording go to the page through window.evaluate_js("ui.on(...)").

Names starting with _ are not exposed to the page (pywebview's rule).
"""
import base64
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import checks  # noqa: E402
import install  # noqa: E402
import cleanup  # noqa: E402
import make_package  # noqa: E402
import obs_control  # noqa: E402
import paths  # noqa: E402
import races  # noqa: E402
import update  # noqa: E402
from version import VERSION  # noqa: E402

YOUTUBE_UPLOAD = "https://www.youtube.com/upload"
LFM_MY_RACES = "https://lowfuelmotorsport.com/myaccount/myraces"  # where reports are filed (maintainer)
LFM_AC_GUIDELINE = "https://drive.google.com/file/d/18DJYjeTdA-m0nyrs-yTVDbp9QD4xNTue/view"  # LFM guideline, AC
OPEN_URLS = {"youtube": YOUTUBE_UPLOAD, "lfm": LFM_MY_RACES, "guideline": LFM_AC_GUIDELINE,
             "releases": "https://github.com/LaurensVR3/CrashReport/releases/latest", "obs": checks.OBS_DOWNLOAD, "cm": checks.CONTENT_MANAGER, "steam": "steam://open/main"}
SECONDS_PER_INCIDENT, SECONDS_PER_RACE = 110, 60
URGENT_HOURS = 12
NOT_REPORTED = ("", "my fault", "racing incident")  # "" undoes it


def set_done(data: dict, filed: bool = False, not_reported: str = "") -> None:
    """A video is filed, or not reported for the user's reason, or neither: never both."""
    data["filed"] = bool(filed) and not not_reported
    if not_reported:
        data["not_reported"] = not_reported
    else:
        data.pop("not_reported", None)


VIDEO_LINK = re.compile(r"^https?://(www\.|m\.)?(youtube\.com/(watch\?|shorts/|live/)|youtu\.be/|streamable\.com/)\S+$")


# --- text --------------------------------------------------------------------------------------------
def local(dt: datetime) -> str:
    return dt.astimezone().strftime("%a %d %b %H:%M")


def hours_left(deadline: datetime, now: datetime | None = None) -> float:
    return (deadline - (now or datetime.now(timezone.utc))).total_seconds() / 3600


def left(deadline: datetime, now: datetime | None = None) -> str:
    h = hours_left(deadline, now)
    return "closed" if h <= 0 else f"{h:.0f} h left" if h >= 1 else f"{h * 60:.0f} min left"


def minutes(seconds: float) -> str:
    return f"about {max(1, round(seconds / 60))} min"


def track_name(race: races.Race) -> str:
    return race.header.get("track_name") or race.header["track_id"]


def nav_name(race: races.Race) -> str:
    """The race in the left list: an LFM race shows its race id instead of the layout's name, which online is
    often just "Online" ("Circuit Zolder - Online" -> "Circuit Zolder - 346090"; maintainer 2026-12-18)."""
    name = track_name(race)
    rid = make_package.race_id(race.header.get("server_name", ""))
    return f"{name.rsplit(' - ', 1)[0]} - {rid}" if rid else name


def description(race: races.Race, data: dict, drivers: list[str]) -> str:
    inc = data["incident"]
    server = data["race"].get("server_id") or race.server
    return (f"LFM incident report. {data['race'].get('track', '')}, server {server}, "
            f"{race.started.astimezone():%Y-%m-%d %H:%M}, lap {inc['lap']}, session time "
            f"{make_package.clock(inc.get('session_time_s', 0))}. Drivers: {', '.join(drivers)}.")


def is_video_link(text: str) -> bool:
    return bool(VIDEO_LINK.match(text.strip()))


# --- clipboard (Win32, stdlib only) --------------------------------------------------------------------
CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002


def _user32():
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    u.OpenClipboard.argtypes, u.OpenClipboard.restype = [wintypes.HWND], wintypes.BOOL
    u.GetClipboardData.argtypes, u.GetClipboardData.restype = [wintypes.UINT], wintypes.HANDLE
    u.SetClipboardData.argtypes, u.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
    k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL
    k.GlobalLock.argtypes, k.GlobalLock.restype = [wintypes.HGLOBAL], wintypes.LPVOID
    k.GlobalUnlock.argtypes, k.GlobalUnlock.restype = [wintypes.HGLOBAL], wintypes.BOOL
    k.GlobalFree.argtypes, k.GlobalFree.restype = [wintypes.HGLOBAL], wintypes.HGLOBAL
    return u, k


def _open_clipboard(u) -> bool:
    for _ in range(10):  # another program may hold it for a moment
        if u.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def clipboard_set(text: str) -> bool:
    u, k = _user32()
    data = text.encode("utf-16-le") + b"\0\0"
    if not _open_clipboard(u):
        return False
    try:
        u.EmptyClipboard()
        handle = k.GlobalAlloc(GMEM_MOVEABLE, len(data))
        pointer = k.GlobalLock(handle)
        ctypes.memmove(pointer, data, len(data))
        k.GlobalUnlock(handle)
        if not u.SetClipboardData(CF_UNICODETEXT, handle):
            k.GlobalFree(handle)
            return False
        return True
    finally:
        u.CloseClipboard()


def clipboard_get() -> str:
    u, k = _user32()
    if not _open_clipboard(u):
        return ""
    try:
        handle = u.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        pointer = k.GlobalLock(handle)
        try:
            return ctypes.wstring_at(pointer) if pointer else ""
        finally:
            k.GlobalUnlock(handle)
    finally:
        u.CloseClipboard()


# --- the bridge --------------------------------------------------------------------------------------
class Api:
    def __init__(self):
        if not races.SETTINGS.is_file():  # in the exe, before the in-game app could be installed
            races.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(paths.APP_SRC / "settings.example.ini", races.SETTINGS)
        self._window = None
        self._busy = False
        self._stop_after_race = False
        self._races: list[races.Race] = []
        self._load_settings()

    def _load_settings(self):
        ini = races.read_settings(races.SETTINGS)
        self._out = races.output_dir(ini)
        self._lfm_plus = races.lfm_plus(ini)
        self._max_reports = races.max_reports(ini)
        self._setup_done = checks.setup_done(ini)
        self._data = cleanup.data_settings(ini)
        self._replay_root = races.documents() / "Assetto Corsa" / "replay"
        self._replay_dir = self._replay_root / "temp"

    # Data sources; the demo (report_app.pyw --demo) replaces these three.
    def _list_races(self) -> list:
        return races.list_races(self._out, self._replay_dir, self._lfm_plus)

    def _videos(self, race) -> list[dict]:
        return races.videos_of(self._out, race)

    def _thumbnail(self, data: dict) -> Path | None:
        return races.thumbnail(self._out, data)

    def _emit(self, event: dict):
        if self._window is not None:
            self._window.evaluate_js(f"ui.on({json.dumps(event)})")

    def _race(self, race_id: str):
        return next((r for r in self._races if str(r.log) == race_id), None)

    # --- state -------------------------------------------------------------------------------------
    def state(self) -> dict:
        """Everything the page shows outside the video cards."""
        self._races = [r for r in self._list_races() if r.state != "window closed" or self._videos(r)]
        rows = []
        for r in self._races:
            videos = self._videos(r)
            filed = sum(1 for v in videos if v.get("filed"))
            done = sum(1 for v in videos if v.get("filed") or v.get("not_reported"))
            if r.state == "new":
                badge, tone = f"{len(r.pending)} to record", "todo"
            elif r.state == "not reporting":
                badge, tone = "Not reporting", "done"
            elif videos and done == len(videos):
                badge, tone = ("All filed" if filed == done else "All done"), "done"
            elif videos:
                badge, tone = (f"{done} of {len(videos)} done", "progress") if done else \
                    (f"{len(videos)} ready to file", "ready")
            else:
                badge, tone = {"no incidents": ("No incidents", "quiet"), "no replay": ("Replay missing", "bad"),
                               "window closed": ("Closed", "quiet")}.get(r.state, (r.state, "quiet"))
            closed = hours_left(r.deadline) <= 0
            rows.append({
                "id": str(r.log), "track": track_name(r), "nav": nav_name(r), "when": local(r.started), "server": r.server,
                "state": r.state, "badge": badge, "tone": tone, "videos": len(videos), "filed": filed,
                "deadline": local(r.deadline), "left": left(r.deadline),
                "urgent": tone not in ("done", "quiet") and not closed and hours_left(r.deadline) < URGENT_HOURS,
                "closed": closed})
        todo = [r for r in self._races if r.state == "new"]
        n = sum(len(r.pending) for r in todo)
        return {
            "version": VERSION, "setup_done": self._setup_done, "lfm_plus": self._lfm_plus, "max_reports": self._max_reports,
            "busy": self._busy, "races": rows, "status": self._status(),
            "todo": {"races": len(todo), "incidents": n,
                     "time": minutes(n * SECONDS_PER_INCIDENT + len(todo) * SECONDS_PER_RACE)},
        }

    def _status(self) -> list[dict]:
        items = []
        if races.find_ac_dir() is None:
            items.append({"text": "Assetto Corsa not found", "action": "setup", "label": "Setup"})
        elif not races.running("steam.exe"):
            items.append({"text": "Steam isn't running", "action": "steam", "label": "Start Steam"})
        if obs_control.obs_exe() is None:
            items.append({"text": "OBS isn't installed", "action": "obs", "label": "Get OBS"})
        return items

    def _incident_rows(self, race, ids) -> list[dict]:
        """Incidents without a video, for the race page: to record, or left out by the user (D43)."""
        names = {c["car_index"]: c.get("driver", "") for c in race.header.get("cars", [])}
        player = race.header.get("player_car_index", 0)
        rows = []
        for n in ids:
            inc = race.incidents[n - 1]
            cars = [player] + [o["car_index"] for o in inc["other_cars"]]
            rows.append({"id": n, "lap": inc.get("lap", 0) + 1,  # A19: LFM counts from lap 1
                         "drivers": [make_package.display(names.get(c) or f"car {c}") for c in cars],
                         "reason": race.skipped.get(n, "")})
        return rows

    def videos(self, race_id: str) -> dict:
        """The selected race's video cards, its incidents still to record and those the user left out, or the
        reason it has none."""
        race = self._race(race_id)
        if race is None:
            return {"cards": [], "pending": [], "skipped": [], "empty": "gone"}
        videos = self._videos(race)
        open_ = hours_left(race.deadline) > 0 and race.state != "window closed"
        pending = self._incident_rows(race, race.pending) if open_ else []
        skipped = self._incident_rows(race, sorted(n for n in race.skipped if n not in race.recorded)) if open_ else []
        extra = {"pending": pending, "skipped": skipped, "can_record": open_ and race.replay is not None,
                 "record_time": minutes(len(pending) * SECONDS_PER_INCIDENT + SECONDS_PER_RACE)}
        if not videos and not pending and not skipped:
            return {"cards": [], "empty": race.state, **extra}
        cards = []
        for n, data in enumerate(videos, start=1):
            inc = data["incident"]
            drivers = [make_package.display(d["name"]) for d in inc["drivers"]]
            server = data["race"].get("server_id") or race.server
            video = Path(data["video"]["file"])
            cards.append({
                "report": data["_path"], "n": n, "of": len(videos), "lap": inc["lap"], "drivers": drivers,
                "file": str(video), "name": video.name, "has_thumb": self._thumbnail(data) is not None,
                "server": server, "race_when": local(race.started), "message": data.get("comment_draft", ""),
                "description": description(race, data, drivers), "title": video.stem,
                "youtube_url": data["video"].get("youtube_url", ""), "filed": bool(data.get("filed")),
                "deleted": bool(data["video"].get("deleted")) and not video.is_file(),
                "not_reported": data.get("not_reported", ""), "deadline": local(race.deadline), "left": left(race.deadline),
            })
        reporting = sum(1 for v in videos if not v.get("not_reported")) + len(pending)
        return {"cards": cards, "empty": "", "too_many": reporting > self._max_reports,
                "max_reports": self._max_reports, **extra}

    def thumbnail(self, report: str) -> str:
        """The card's picture as a data: URI (an html= page cannot load files), or ''."""
        try:
            data = self._report(report)
        except (OSError, ValueError):
            return ""
        shot = self._thumbnail(data)
        if shot is None or not shot.is_file():
            return ""
        kind = "jpeg" if shot.suffix.lower() in (".jpg", ".jpeg") else "png"
        return f"data:image/{kind};base64," + base64.b64encode(shot.read_bytes()).decode("ascii")

    # --- a card's fields -----------------------------------------------------------------------------
    def _report(self, report: str) -> dict:
        path = Path(report)
        if path.resolve().parent != (self._out / "director" / "reports").resolve():  # only report data this tool listed
            raise ValueError("not a report of this tool")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["_path"] = str(path)
        return data

    def set_link(self, report: str, url: str) -> dict:
        url = url.strip()
        if url and not url.startswith(("http://", "https://")):
            return {"ok": False, "message": "That isn't a link. Copy the video's link from YouTube's Share button."}
        data = self._report(report)
        data["video"]["youtube_url"] = url
        races.save_report(data)
        return {"ok": True, "message": ""}

    def set_filed(self, report: str, filed: bool) -> dict:
        data = self._report(report)
        set_done(data, filed=filed)
        races.save_report(data)
        return {"ok": True, "deleted": self._delete_when_done(data)}

    def set_not_reported(self, report: str, reason: str) -> dict:
        """The user's own choice not to report this video (issue #1; D33). The tool never decides fault."""
        if reason not in NOT_REPORTED:
            return {"ok": False}
        data = self._report(report)
        set_done(data, not_reported=reason)
        races.save_report(data)
        return {"ok": True, "deleted": self._delete_when_done(data)}

    def _delete_when_done(self, data: dict) -> bool:
        """[DATA] delete_video_when_done (D35): a card just marked done sends its video to the Recycle Bin."""
        if not self._data["delete_video_when_done"] or not (data.get("filed") or data.get("not_reported")):
            return False
        video = Path(data["video"]["file"])
        if not video.is_file() or not cleanup.recycle(video):
            return False
        cleanup.mark_deleted(Path(data["_path"]), "done")
        return True

    # --- actions -----------------------------------------------------------------------------------
    def copy(self, text: str) -> bool:
        return clipboard_set(text)

    def clipboard_link(self) -> str:
        """A video link on the clipboard (for the card the user just uploaded from), or ''."""
        text = clipboard_get().strip()
        return text if is_video_link(text) else ""

    def open(self, what: str) -> None:
        if what in OPEN_URLS:
            webbrowser.open(OPEN_URLS[what])
        elif what == "videos":
            self._out.mkdir(parents=True, exist_ok=True)
            os.startfile(self._out)
        elif what == "recycle":
            os.startfile("shell:RecycleBinFolder")

    def _video(self, path: str) -> Path:
        """A video this tool listed, never any path the page sends."""
        video = Path(path)
        for r in self._races:
            if any(Path(v["video"]["file"]) == video for v in self._videos(r)):
                return video
        raise ValueError("not a video of this tool")

    def play(self, path: str) -> None:
        os.startfile(self._video(path))

    def show_file(self, path: str) -> None:
        subprocess.Popen(["explorer", "/select,", str(self._video(path))])

    def upload(self, path: str) -> None:
        """D28: copy the title, select the file in Explorer to drag in, open YouTube's upload page."""
        video = self._video(path)
        clipboard_set(video.stem)
        self.show_file(path)
        webbrowser.open(YOUTUBE_UPLOAD)

    # --- recording ---------------------------------------------------------------------------------
    def can_record(self) -> dict:
        """Before recording: what stands in the way, for the page to explain."""
        if self._busy:
            return {"ok": False, "reason": "busy"}
        if not races.running("steam.exe"):
            return {"ok": False, "reason": "steam"}
        if races.running("acs.exe"):
            return {"ok": False, "reason": "ac_open"}
        return {"ok": True}

    def make_videos(self) -> dict:
        todo = [r for r in self._races if r.state == "new"]
        for r in todo:
            r.record_ids = None
        return self._start(todo)

    def _can_record_race(self, race) -> str:
        if race is None:
            return "gone"
        if race.state == "window closed" or hours_left(race.deadline) <= 0:
            return "closed"
        if race.replay is None:
            return "no_replay"
        return ""

    def record_race(self, race_id: str) -> dict:
        """This race's incidents still to record (D43)."""
        race = self._race(race_id)
        why = self._can_record_race(race)
        if why:
            return {"ok": False, "reason": why}
        race.record_ids = None
        return self._start([race]) if race.pending else {"ok": False, "reason": "nothing"}

    def record_incident(self, report: str) -> dict:
        """Record one video again (D43): its video, link and Filed tick are replaced; the race's others stay."""
        data = self._report(report)
        race = next((r for r in self._races if r.header.get("started_iso") == data["race"].get("session_start_iso")), None)
        why = self._can_record_race(race)
        if why:
            return {"ok": False, "reason": why}
        n = data["incident"]["id"]
        if not 1 <= n <= len(race.incidents):
            return {"ok": False, "reason": "no_incidents"}
        race.record_ids = [n]
        return self._start([race])

    def skip_incident(self, race_id: str, incident: int, reason: str) -> dict:
        """The user's choice not to record an incident (D43, like D33's on a card), or "" to record it after
        all. The tool never decides fault."""
        race = self._race(race_id)
        if race is None or reason not in NOT_REPORTED or not 1 <= int(incident) <= len(race.incidents):
            return {"ok": False}
        races.set_skip(self._out, race.log, int(incident), reason)
        return {"ok": True}

    def stop_after_race(self) -> None:
        self._stop_after_race = True

    def _start(self, todo: list) -> dict:
        check = self.can_record()
        if not check["ok"]:
            return check
        if not todo:
            return {"ok": False, "reason": "nothing"}
        self._busy, self._stop_after_race = True, False
        total_steps = sum(r.steps for r in todo)
        total_seconds = sum(len(r.to_record) for r in todo) * SECONDS_PER_INCIDENT + len(todo) * SECONDS_PER_RACE
        threading.Thread(target=self._work, args=(todo, total_steps, total_seconds), daemon=True).start()
        return {"ok": True, "races": len(todo), "steps": total_steps}

    def _work(self, todo: list, total_steps: int, total_seconds: float):
        """Background thread: per race, CrashReport's own OBS (D41), one AC launch, OBS closed again. A fresh OBS
        per race: a race the user stopped halfway leaves its OBS recording, which made the next race fail
        ("OBS is already recording", 2026-12-17)."""
        results, errors = [], []
        started_at = time.time()

        def progress(done, text):
            event = {"type": "progress", "done": done, "total": total_steps, "text": text}
            if done:
                elapsed = time.time() - started_at
                fraction = done / max(1, total_steps)
                remaining = max(elapsed / fraction * (1 - fraction), 20) if fraction > 0.15 else \
                    max(total_seconds - elapsed, 30)
                event["left"] = minutes(remaining) + " left"
            self._emit(event)

        try:
            ac_dir = races.find_ac_dir()
            base = 0
            for n, race in enumerate(todo, start=1):
                if self._stop_after_race:
                    break
                prefix = f"Race {n} of {len(todo)}: " if len(todo) > 1 else ""

                def report(done, text, base=base, prefix=prefix):
                    progress(base + done, prefix + text[:1].upper() + text[1:])
                obs = None
                try:
                    # D41: always CrashReport's own OBS; the user's OBS may be open, streaming or recording.
                    report(0, "starting OBS")
                    obs = self._start_obs()
                    results += self._record(race, ac_dir, report)
                except Exception as exc:  # one race failing must not stop the others
                    errors.append(f"{track_name(race)}, {local(race.started)}: {exc}")
                finally:
                    if obs is not None:
                        self._emit({"type": "progress", "done": None, "total": total_steps, "text": prefix + "Closing OBS"})
                        if not obs_control.stop(obs):
                            errors.append("CrashReport's OBS did not close by itself; close it when you like.")
                base += race.steps
        except Exception as exc:
            errors.append(str(exc))
            traceback.print_exc()
        finally:
            self._busy = False
            bad = [f"{Path(v).name}: {', '.join(p)}" for v, p, _ in results if p]
            self._emit({"type": "done", "videos": len(results), "errors": errors + bad})
            self._bring_to_front()

    def _start_obs(self):
        return obs_control.start(races.SETTINGS)

    def _record(self, race, ac_dir, report) -> list:
        return races.record_race(race, self._out, ac_dir, self._lfm_plus, report)

    def _bring_to_front(self):
        if self._window is None:
            return
        try:
            self._window.restore()
            self._window.show()
            ctypes.windll.user32.MessageBeep(0x40)  # MB_ICONASTERISK
        except Exception:  # cosmetic only
            pass

    def busy(self) -> bool:
        return self._busy

    # --- data: keep times, folder (D35) ------------------------------------------------------------
    def cleanup(self) -> dict:
        """Once when the window opens: delete what is past the keep times. Not while recording (OBS writes
        into the data folder, AC plays a replay)."""
        if self._busy:
            return {"bytes": 0, "videos": 0, "text": ""}
        root = None if races.running("acs.exe") else self._replay_root
        done = cleanup.prune(self._out, self._data["keep_logs_days"], self._data["keep_videos_days"], root)
        return self._freed(done)

    @staticmethod
    def _freed(done: dict) -> dict:
        text = ""
        if done["bytes"]:
            what = f"{done['videos']} old video{'s' if done['videos'] != 1 else ''}" if done["videos"] else "old race data"
            text = f"Cleaned up {what}: {cleanup.human(done['bytes'])} freed"
        return {**done, "text": text}

    def settings(self) -> dict:
        """The Settings window's Data tab."""
        default = races.documents() / "CrashReport"
        used = cleanup.usage(self._out)
        done = cleanup.done_videos(self._out)
        return {
            "version": VERSION, "frozen": paths.FROZEN, "folder": str(self._out),
            "is_default": self._out == default, "default_folder": str(default),
            "keep_logs_days": self._data["keep_logs_days"], "keep_videos_days": self._data["keep_videos_days"],
            "delete_video_when_done": self._data["delete_video_when_done"], "choices": list(cleanup.KEEP_CHOICES),
            "usage": {k: cleanup.human(v) for k, v in used.items()} | {"total": cleanup.human(sum(used.values()))},
            "usage_bytes": used,
            "done_videos": len(done), "done_bytes": cleanup.human(sum(v.stat().st_size for _, v in done)),
        }

    def preview_keep(self, keep_logs_days: int, keep_videos_days: int) -> dict:
        """What new keep times would delete right away, for the page to ask first."""
        done = cleanup.prune(self._out, int(keep_logs_days), int(keep_videos_days), self._replay_root, dry_run=True)
        return {**done, "size": cleanup.human(done["bytes"])}

    def set_data(self, key: str, value) -> dict:
        """Change one [DATA] value; new keep times apply at once."""
        if key not in cleanup.DATA_KEYS:
            return {"ok": False}
        if key == "delete_video_when_done":
            text = "true" if value else "false"
        elif int(value) in cleanup.KEEP_CHOICES:
            text = str(int(value))
        else:
            return {"ok": False}
        obs_control.set_ini_value(races.SETTINGS, "DATA", key, text)
        self._load_settings()
        freed = self.cleanup() if key != "delete_video_when_done" else self._freed({"files": 0, "bytes": 0, "videos": 0})
        return {"ok": True, "freed": freed["text"], "settings": self.settings()}

    def delete_done_videos(self) -> dict:
        """When the user turns delete_video_when_done on: the videos of cards already done, to the Recycle Bin."""
        n, size = 0, 0
        for report, video in cleanup.done_videos(self._out):
            bytes_ = video.stat().st_size
            if cleanup.recycle(video):
                cleanup.mark_deleted(report, "done")
                n, size = n + 1, size + bytes_
        return {"videos": n, "size": cleanup.human(size), "settings": self.settings()}

    def _can_move_folder(self) -> str:
        if self._busy:
            return "CrashReport is recording. Change the folder when it's done."
        if races.running("acs.exe"):
            return "Close Assetto Corsa first: the in-game app reads the folder when the game starts."
        return ""

    def choose_folder(self) -> dict:
        """Pick a new data folder. The old one's data stays there (maintainer, 2026-12-15) and is remembered for
        uninstall; new races go to the new one."""
        why = self._can_move_folder()
        if why:
            return {"ok": False, "message": why}
        import webview
        picked = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=str(self._out))
        if not picked:
            return {"ok": False, "message": ""}
        return self._set_folder(Path(picked[0] if isinstance(picked, (list, tuple)) else picked))

    def default_folder(self) -> dict:
        why = self._can_move_folder()
        return {"ok": False, "message": why} if why else self._set_folder(None)

    def _set_folder(self, folder: Path | None) -> dict:
        new = folder or races.documents() / "CrashReport"
        if new.resolve() == self._out.resolve():
            return {"ok": True, "message": "", "settings": self.settings()}
        try:
            new.mkdir(parents=True, exist_ok=True)
            probe = new / ".crashreport-write-test"
            probe.write_text("", encoding="utf-8")
            probe.unlink()
        except OSError:
            return {"ok": False, "message": f"CrashReport can't write to {new}. Pick another folder."}
        old = [p for p in self._data["old_output_dirs"] if p.resolve() != new.resolve()]
        if (self._out / "logs").is_dir() and all(p.resolve() != self._out.resolve() for p in old):
            old.append(self._out)
        obs_control.set_ini_value(races.SETTINGS, "DATA", "old_output_dirs", "|".join(str(p) for p in old))
        obs_control.set_ini_value(races.SETTINGS, "OUTPUT", "output_dir", str(folder) if folder else "")
        self._load_settings()
        return {"ok": True, "message": "", "settings": self.settings()}

    # --- updates (D40) -----------------------------------------------------------------------------
    def update_check(self, force: bool = False) -> dict:
        """Whether a newer CrashReport is released. Asks GitHub at most once a day (when the switch is on), or
        now with force (Check now). Only CrashReport.exe updates itself; from the repo, git does."""
        ini = races.read_settings(races.SETTINGS)
        enabled = ini.getboolean("UPDATE", "check", fallback=True)
        last = ini.getfloat("UPDATE", "last_check", fallback=0.0)
        available = ini.get("UPDATE", "available", fallback="").strip()
        answer = {"ok": True, "current": VERSION, "enabled": enabled, "frozen": paths.FROZEN, "message": ""}
        if paths.FROZEN and (force or (enabled and time.time() - last > update.DAY_S)):
            try:
                info = update.fetch_latest()
                available = info["version"] if info and update.is_newer(info["version"]) else ""
                obs_control.set_ini_value(races.SETTINGS, "UPDATE", "last_check", str(int(time.time())))
                obs_control.set_ini_value(races.SETTINGS, "UPDATE", "available", available)
            except Exception as exc:  # offline, GitHub down, rate limited: try again another day
                if force:
                    answer.update(ok=False, message=f"Couldn't reach GitHub ({exc.__class__.__name__}). Check your "
                                                    "internet connection and try again.")
        answer["available"] = available if update.is_newer(available) else ""
        last = races.read_settings(races.SETTINGS).getfloat("UPDATE", "last_check", fallback=0.0)
        answer["checked"] = time.strftime("%a %d %b %H:%M", time.localtime(last)) if last else ""
        return answer

    def set_update_check(self, on: bool) -> dict:
        obs_control.set_ini_value(races.SETTINGS, "UPDATE", "check", "true" if on else "false")
        return self.update_check()

    def update_install(self) -> dict:
        """Download the new exe, start it and close this window; the new exe waits for this one to close,
        installs itself over it and opens (install.install_self)."""
        if not paths.FROZEN:
            return {"ok": False, "message": "This copy runs from the repo: update it with git pull."}
        if self._busy:
            return {"ok": False, "message": "CrashReport is making videos. Update when it's done."}
        try:
            info = update.fetch_latest()
            if not info or not update.is_newer(info["version"]):
                return {"ok": False, "message": "You already have the newest CrashReport."}
            exe = update.download(info, lambda done, total: self._emit(
                {"type": "update_progress", "done": done, "total": total}))
        except Exception as exc:
            return {"ok": False, "message": f"The update didn't download: {exc}"}
        subprocess.Popen([str(exe)], cwd=str(exe.parent))
        threading.Timer(0.3, self._window.destroy).start()
        return {"ok": True}

    def restore_status(self) -> dict:
        """What a replay run that stopped halfway left changed (ac_offline.ps1 normally puts it back itself):
        AC's settings files and "apps" (D38), and whether OBS seems to be left on CrashReport's profile (A28)."""
        left = [] if self._busy else install.run_leftovers(races.documents() / "Assetto Corsa", races.find_ac_dir())
        return {"left": left, "obs": install.OBS_NAME in install.obs_current(install.OBS_DIR),
                "ac_running": races.running("acs.exe"), "busy": self._busy}

    def restore_layout(self) -> dict:
        """Settings > Restore my Assetto Corsa settings."""
        if self._busy:
            return {"ok": False, "message": "CrashReport is making videos. It puts your settings back by itself "
                                            "when it's done."}
        if races.running("acs.exe"):
            return {"ok": False, "message": "Close Assetto Corsa first. It saves its settings when it closes, "
                                            "which would undo this."}
        restored = install.restore_run(races.documents() / "Assetto Corsa", races.find_ac_dir())
        return {"ok": True, "restored": restored, "obs": install.OBS_NAME in install.obs_current(install.OBS_DIR)}

    def uninstall(self) -> dict:
        """Settings > Uninstall (CrashReport.exe only): the same uninstall as Windows' Installed apps runs. This
        window closes first, so the program's folder can go."""
        if not paths.FROZEN:
            return {"ok": False, "message": "Only CrashReport.exe uninstalls itself. This copy runs from the repo."}
        if self._busy:
            return {"ok": False, "message": "CrashReport is recording. Uninstall when it's done."}
        subprocess.Popen([sys.executable, "--uninstall"], cwd=os.environ.get("TEMP") or None)
        threading.Timer(0.3, self._window.destroy).start()
        return {"ok": True}

    # --- setup wizard ------------------------------------------------------------------------------
    def setup_checks(self) -> list[dict]:
        return checks.run_all()

    def setup_fix(self, check_id: str) -> dict:
        try:
            return {"ok": True, "message": checks.fix(check_id)}
        except (RuntimeError, OSError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}

    def set_account(self, lfm_plus: bool) -> None:
        checks.set_account(races.SETTINGS, bool(lfm_plus))
        self._load_settings()

    def finish_setup(self) -> None:
        checks.mark_setup_done(races.SETTINGS)
        self._load_settings()
