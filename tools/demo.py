"""Made-up races for the desktop window (report_app.pyw --demo): screenshots for the README and trying the
window without race logs. Every driver here is invented (D30). Nothing is written to disk: links and ticks
live in memory, recording is simulated, and the videos don't exist (Play and Upload only say so).
"""
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import app_api
import races

FRAME = app_api.races.REPO / "docs" / "images" / "video-frame.jpg"  # names blurred (README)
YOU = "#7 | You Racer"
CARS = [{"car_index": i, "driver": d} for i, d in enumerate(
    [YOU, "#21 | Alex Sample", "#33 | Robin Testdriver", "#5 | Kim Placeholder", "#18 | Jo Madeup"])]


def _race(n: int, track: str, hours_ago: float, state: str, incidents: list, server: str) -> races.Race:
    started = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return races.Race(Path(f"demo/race{n}.jsonl"), {"track_name": track, "track_id": f"demo{n}",
                                                        "server_name": "lowfuelmotorsport.com | " + server.replace("-", "|"),
                                                        "player_car_index": 0, "cars": CARS}, started,
                      started + timedelta(hours=72), server, Path("demo.acreplay"), state, incidents)


def _video(race: races.Race, n: int, lap: int, others: list[str], filed=False, url="") -> dict:
    drivers = [{"name": YOU, "role": "reporter"}] + [{"name": o, "role": "involved"} for o in others]
    names = [app_api.make_package.display(o) for o in others]
    comment = f"Lap {lap}: contact between my car and {names[0]}."
    if len(names) > 1:
        comment += " Also involved: " + ", ".join(names[1:]) + "."
    name = f"{race.server} - #7 You Racer vs {names[0]} - Lap {lap}"
    return {"_path": f"demo/{name}.json", "race": {"track": race.header["track_name"], "server_id": race.server},
            "incident": {"id": n, "lap": lap, "session_time_s": 60.0 + 95 * lap, "drivers": drivers},
            "video": {"file": f"C:\\Users\\You\\Documents\\CrashReport\\{name}.mp4", "youtube_url": url},
            "comment_draft": comment, "filed": filed}


class DemoApi(app_api.Api):
    def __init__(self):
        self._window = None
        self._busy = False
        self._stop_after_race = False
        self._out = Path("demo")
        self._lfm_plus, self._max_reports, self._setup_done = True, 3, True
        inc = [{"lap": 2, "other_cars": [{"car_index": 1}]}, {"lap": 7, "other_cars": [{"car_index": 4}]},
               {"lap": 10, "other_cars": [{"car_index": 2}, {"car_index": 3}]}]
        self._demo = [
            _race(1, "ACF Interlagos - GP - LFM v2", 1.2, "new", inc, "400211-1"),
            _race(2, "ACF Interlagos - GP - LFM v2", 4.2, "videos ready", [], "400187-1"),
            _race(3, "Circuit de Spa-Francorchamps", 30, "videos ready", [], "399870-2"),
            _race(4, "Brands Hatch - GP", 64, "no incidents", [], "399512-1"),
        ]
        r2, r3 = self._demo[1], self._demo[2]
        r2.incidents = [{"lap": 0, "other_cars": [{"car_index": 1}, {"car_index": 3}]}, {"lap": 8, "other_cars": [{"car_index": 2}]}]
        r3.incidents = [{"lap": 3, "other_cars": [{"car_index": 4}]}]
        r2.recorded, r3.recorded = {1, 2}, {1}
        self._demo_videos = {
            r2.log: [_video(r2, 1, 1, ["#21 | Alex Sample", "#4 | Chris Demo"], url="https://youtu.be/dQw4w9WgXcQ"),
                     _video(r2, 2, 9, ["#33 | Robin Testdriver"])],
            r3.log: [_video(r3, 1, 4, ["#12 | Sam Example"], filed=True, url="https://youtu.be/aBcD3fGh1jK")],
        }
        self._races = []
        self._data = {"keep_logs_days": 7, "keep_videos_days": 14, "delete_video_when_done": False,
                      "old_output_dirs": []}
        self._folder = "C:\\Users\\You\\Documents\\CrashReport"

    def _list_races(self):
        return self._demo

    def _videos(self, race):
        return self._demo_videos.get(race.log, [])

    def _thumbnail(self, data):
        return FRAME if FRAME.is_file() else None

    def _status(self):
        return []

    def _report(self, report):
        for videos in self._demo_videos.values():
            for v in videos:
                if v["_path"] == report:
                    return v
        raise ValueError(report)

    def set_link(self, report, url):
        url = url.strip()
        if url and not url.startswith(("http://", "https://")):
            return {"ok": False, "message": "That isn't a link. Copy the video's link from YouTube's Share button."}
        self._report(report)["video"]["youtube_url"] = url
        return {"ok": True, "message": ""}

    def set_filed(self, report, filed):
        data = self._report(report)
        app_api.set_done(data, filed=filed)
        return {"ok": True, "deleted": self._delete_when_done(data)}

    def set_not_reported(self, report, reason):
        if reason not in app_api.NOT_REPORTED:
            return {"ok": False}
        data = self._report(report)
        app_api.set_done(data, not_reported=reason)
        return {"ok": True, "deleted": self._delete_when_done(data)}

    def play(self, path):
        pass

    def show_file(self, path):
        pass

    def upload(self, path):
        app_api.clipboard_set(Path(path).stem)

    def can_record(self):
        return {"ok": False, "reason": "busy"} if self._busy else {"ok": True}

    def skip_incident(self, race_id, incident, reason):
        race = self._race(race_id)
        if reason:
            race.skipped[int(incident)] = reason
        else:
            race.skipped.pop(int(incident), None)
        if not race.pending:
            race.state = "videos ready" if race.recorded else "not reporting"
        elif race.state == "not reporting":
            race.state = "new"
        return {"ok": True}

    def _record(self, race, ac_dir, report):
        steps = race.steps
        texts = ["AC is loading the replay", "incident 1 of 2: #7 You Racer, chase camera",
                 "incident 1 of 2: #21 Alex Sample, cockpit", "incident 2 of 2: #33 Robin Testdriver, chase camera",
                 "incident 2 of 2: from above", "closing AC"]
        for i in range(steps + 1):
            report(i, texts[min(len(texts) - 1, i * len(texts) // (steps + 1))])
            time.sleep(1.2)
        made = {v["incident"]["id"]: v for v in self._demo_videos.get(race.log, [])}
        for n in race.to_record:
            inc = race.incidents[n - 1] if n <= len(race.incidents) else {"lap": n * 3, "other_cars": [{"car_index": 1}]}
            made[n] = _video(race, n, inc["lap"] + 1, [CARS[o["car_index"]]["driver"] for o in inc["other_cars"]])
            race.recorded.add(n)
        self._demo_videos[race.log] = [made[k] for k in sorted(made)]
        race.state = "videos ready" if not race.pending else "new"
        return [(Path(made[n]["video"]["file"]), [], "") for n in race.to_record]

    def _work(self, todo, total_steps, total_seconds):
        """The real _work with OBS and AC left alone: nothing on this PC is started or touched."""
        real = app_api.obs_control.start, app_api.races.running, app_api.races.find_ac_dir
        app_api.obs_control.start = lambda settings: None
        app_api.races.running = lambda image: False
        app_api.races.find_ac_dir = lambda: None
        try:
            super()._work(todo, total_steps, total_seconds)
        finally:
            app_api.obs_control.start, app_api.races.running, app_api.races.find_ac_dir = real

    # Settings > Data, in memory only
    def cleanup(self):
        return {"bytes": 0, "videos": 0, "text": ""}

    def settings(self):
        default = "C:\\Users\\You\\Documents\\CrashReport"
        done = [v for vs in self._demo_videos.values() for v in vs
                if (v.get("filed") or v.get("not_reported")) and not v["video"].get("deleted")]
        return {"version": app_api.VERSION, "frozen": True, "folder": self._folder,
                "is_default": self._folder == default, "default_folder": default,
                "keep_logs_days": self._data["keep_logs_days"], "keep_videos_days": self._data["keep_videos_days"],
                "delete_video_when_done": self._data["delete_video_when_done"],
                "choices": list(app_api.cleanup.KEEP_CHOICES),
                "usage": {"logs": "84 MB", "videos": "1.6 GB", "other": "12 MB", "total": "1.7 GB"},
                "usage_bytes": {"logs": 84 << 20, "videos": 1640 << 20, "other": 12 << 20},
                "done_videos": len(done), "done_bytes": f"{len(done) * 180} MB"}

    def preview_keep(self, keep_logs_days, keep_videos_days):
        shorter = 0 < int(keep_videos_days) < 30
        return {"files": 3 if shorter else 0, "bytes": (540 << 20) if shorter else 0, "videos": 3 if shorter else 0,
                "size": "540 MB" if shorter else "0 bytes"}

    def set_data(self, key, value):
        self._data[key] = bool(value) if key == "delete_video_when_done" else int(value)
        return {"ok": True, "freed": "", "settings": self.settings()}

    def delete_done_videos(self):
        n = 0
        for videos in self._demo_videos.values():
            for v in videos:
                if (v.get("filed") or v.get("not_reported")) and not v["video"].get("deleted"):
                    v["video"]["deleted"] = {"why": "done"}
                    n += 1
        return {"videos": n, "size": f"{n * 180} MB", "settings": self.settings()}

    def _delete_when_done(self, data):
        if self._data["delete_video_when_done"] and (data.get("filed") or data.get("not_reported")):
            data["video"]["deleted"] = {"why": "done"}
            return True
        return False

    def choose_folder(self):
        self._folder = "D:\\Racing\\CrashReport"
        return {"ok": True, "message": "", "settings": self.settings()}

    def default_folder(self):
        self._folder = "C:\\Users\\You\\Documents\\CrashReport"
        return {"ok": True, "message": "", "settings": self.settings()}

    def uninstall(self):
        return {"ok": False, "message": "This is the demo: nothing to uninstall."}

    def update_check(self, force=False):
        return {"ok": True, "current": "0.0.6", "available": "0.0.7", "enabled": True, "frozen": True,
                "checked": "Tue 15 Dec 12:40", "message": ""}

    def set_update_check(self, on):
        return {**self.update_check(), "enabled": on}

    def update_install(self):
        return {"ok": False, "message": "This is the demo: nothing to update."}

    def restore_status(self):
        return {"left": [], "obs": False, "ac_running": False, "busy": False}

    def restore_layout(self):
        return {"ok": True, "restored": ["acos.ini", "python.ini"], "obs": False}

    def setup_checks(self):
        return [
            {"id": "ac", "ok": True, "title": "Assetto Corsa", "detail": "C:\\Program Files (x86)\\Steam\\steamapps\\common\\assettocorsa"},
            {"id": "csp", "ok": True, "title": "Custom Shaders Patch", "detail": "Installed."},
            {"id": "app", "ok": True, "title": "CrashReport app in the game", "detail": "Installed: it records your races."},
            {"id": "replay", "ok": False, "title": "Replay autosave", "fix": "Fix it",
             "detail": "On, but only 26 MB per replay: too small to hold a whole race."},
            {"id": "obs", "ok": True, "title": "OBS Studio", "detail": "Installed. CrashReport sets it up and starts it itself."},
        ]

    def setup_fix(self, check_id):
        return {"ok": True, "message": "Replay autosave is on."}

    def set_account(self, lfm_plus):
        self._lfm_plus = bool(lfm_plus)

    def finish_setup(self):
        self._setup_done = True
