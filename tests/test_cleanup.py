import configparser
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import cleanup  # noqa: E402
import races  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "lfm-t1-crash.jsonl"  # race 2026-12-12 16:31:51 UTC
RACE = datetime(2026, 12, 12, 16, 31, 51, tzinfo=timezone.utc)


def old(path: Path, days: float) -> None:
    """Make a file look days older than the race (for the sweep of things no race claims)."""
    t = (RACE - timedelta(days=days)).timestamp()
    os.utime(path, (t, t))


class Folder:
    """A data folder with one race: its log, marker, cached incidents, a director run, one video with its
    report data and shot, and an ac_offline run folder that copied the replay."""

    def __init__(self, tmp: Path):
        self.out = tmp / "CrashReport"
        self.replay_root = tmp / "Assetto Corsa" / "replay"
        self.log = self.out / "logs" / "20261212-173151_vhe_interlagos_s1.jsonl"
        self.log.parent.mkdir(parents=True)
        shutil.copyfile(FIXTURE, self.log)
        header = races.header_of(self.log)
        director = self.out / "director"
        (director / "reports").mkdir(parents=True)
        (director / "shots").mkdir()
        self.marker = races.marker(self.out, self.log)
        self.marker.write_text("x\n", encoding="utf-8")
        self.incidents = director / f"{self.log.stem}.incidents.json"
        self.incidents.write_text("{}", encoding="utf-8")
        self.run = director / "20261212_180000.jsonl"
        self.run.write_text("{}\n", encoding="utf-8")
        self.shot = director / "shots" / "20261212_180000_i1_s1_chase.png"
        self.shot.write_bytes(b"png")
        self.video = self.out / "2026-12-12_vhe_interlagos_race" / "x - Lap 1.mp4"
        self.video.parent.mkdir()
        self.video.write_bytes(b"\0" * 1000)
        self.report = director / "reports" / "x - Lap 1.json"
        self.report.write_text(json.dumps({
            "race": {"session_start_iso": header["started_iso"]}, "incident": {"id": 1},
            "video": {"file": str(self.video), "director_run": "20261212_180000"}, "filed": True}), encoding="utf-8")
        self.runs = self.out / "runs" / "20261212_180000"
        self.runs.mkdir(parents=True)
        (self.runs / "run.txt").write_text("replay: AC_x_R_1_vhe_interlagos_gp.acreplay, track: vhe_interlagos/gp\n",
                                           encoding="utf-8")
        self.replay_root.mkdir(parents=True)
        (self.replay_root / "temp").mkdir()
        self.copy = self.replay_root / "AC_x_R_1_vhe_interlagos_gp.acreplay"
        self.copy.write_bytes(b"replay")
        self.users_replay = self.replay_root / "my best lap.acreplay"
        self.users_replay.write_bytes(b"mine")


class PruneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.f = Folder(self.tmp)
        for p in (self.f.run, self.f.shot, self.f.runs, self.f.marker, self.f.incidents):
            old(p, 0)

    def prune(self, days_after: float, logs=7, videos=14, dry_run=False):
        return cleanup.prune(self.f.out, logs, videos, self.f.replay_root, now=RACE + timedelta(days=days_after),
                             dry_run=dry_run)

    def test_nothing_while_the_report_window_is_open(self):
        self.assertEqual(self.prune(2, logs=7, videos=7)["files"], 0)
        self.assertTrue(self.f.video.is_file())

    def test_log_stays_while_its_video_does(self):
        done = self.prune(10)  # logs 7 days, videos 14
        self.assertEqual(done["videos"], 0)
        self.assertTrue(self.f.log.is_file())
        self.assertTrue(self.f.run.is_file() and self.f.shot.is_file() and self.f.incidents.is_file())
        self.assertFalse(self.f.runs.exists())  # run evidence follows the log keep time, with its replay copy
        self.assertFalse(self.f.copy.exists())
        self.assertTrue(self.f.users_replay.is_file())

    def test_video_then_log(self):
        done = self.prune(15)
        self.assertEqual(done["videos"], 1)
        self.assertGreaterEqual(done["bytes"], 1000)
        self.assertFalse(self.f.video.exists())
        self.assertFalse(self.f.video.parent.exists())  # the empty race folder too
        self.assertFalse(self.f.shot.exists())
        # the log and report data go in the same pass: no video is left to keep them
        self.assertFalse(self.f.log.exists())
        self.assertFalse(self.f.report.exists() or self.f.marker.exists() or self.f.incidents.exists())
        self.assertFalse(self.f.run.exists())

    def test_card_stays_when_only_the_video_goes(self):
        self.prune(15, logs=30, videos=14)
        self.assertTrue(self.f.log.is_file())
        data = json.loads(self.f.report.read_text(encoding="utf-8"))
        self.assertEqual(data["video"]["deleted"]["why"], "kept 14 days")
        race = races.Race(self.f.log, races.header_of(self.f.log), RACE, RACE, "", None, "videos ready")
        [listed] = races.videos_of(self.f.out, race)  # still listed: the card says "Video deleted"
        self.assertTrue(listed["video"]["deleted"])

    def test_forever(self):
        self.assertEqual(self.prune(400, logs=0, videos=0)["files"], 0)
        self.assertTrue(self.f.video.is_file() and self.f.log.is_file() and self.f.copy.is_file())

    def test_dry_run_counts_without_deleting(self):
        done = self.prune(15, dry_run=True)
        self.assertEqual(done["videos"], 1)
        self.assertTrue(self.f.video.is_file() and self.f.log.is_file())
        self.assertNotIn("deleted", json.loads(self.f.report.read_text(encoding="utf-8"))["video"])

    def test_report_without_log(self):
        self.f.log.unlink()
        self.prune(15, logs=30, videos=14)
        self.assertFalse(self.f.video.exists())


class SettingsTests(unittest.TestCase):
    def test_defaults_and_values(self):
        ini = configparser.ConfigParser(inline_comment_prefixes=(";",), interpolation=None)
        self.assertEqual(cleanup.data_settings(ini), {"keep_logs_days": 7, "keep_videos_days": 14,
                                                      "delete_video_when_done": False, "old_output_dirs": []})
        ini.read_string("[DATA]\nkeep_logs_days = 0\nkeep_videos_days = x\ndelete_video_when_done = true\n"
                        "old_output_dirs = D:\\a | E:\\b\n")
        s = cleanup.data_settings(ini)
        self.assertEqual((s["keep_logs_days"], s["keep_videos_days"], s["delete_video_when_done"]), (0, 14, True))
        self.assertEqual(s["old_output_dirs"], [Path("D:\\a"), Path("E:\\b")])

    def test_example_has_the_defaults(self):
        ini = races.read_settings(ROOT / "app" / "CrashReport" / "settings.example.ini")
        s = cleanup.data_settings(ini)
        self.assertEqual((s["keep_logs_days"], s["keep_videos_days"], s["delete_video_when_done"]),
                         (cleanup.KEEP_LOGS_DAYS, cleanup.KEEP_VIDEOS_DAYS, False))


class UsageAndRemoveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.f = Folder(self.tmp)

    def test_usage(self):
        used = cleanup.usage(self.f.out)
        self.assertEqual(used["videos"], 1000)
        self.assertEqual(used["logs"], FIXTURE.stat().st_size)
        self.assertGreater(used["other"], 0)

    def test_done_videos(self):
        self.assertEqual(cleanup.done_videos(self.f.out), [(self.f.report, self.f.video)])

    def test_remove_data_leaves_other_files(self):
        mine = self.f.out / "my notes.txt"
        mine.write_text("keep", encoding="utf-8")
        cleanup.remove_data(self.f.out, self.f.replay_root)
        self.assertEqual(sorted(p.name for p in self.f.out.iterdir()), ["my notes.txt"])
        self.assertFalse(self.f.copy.exists())
        self.assertTrue(self.f.users_replay.is_file())
        mine.unlink()
        cleanup.remove_data(self.f.out)
        self.assertFalse(self.f.out.exists())

    def test_human(self):
        self.assertEqual(cleanup.human(540 << 20), "540 MB")
        self.assertEqual(cleanup.human(int(1.7 * (1 << 30))), "1.7 GB")
        self.assertEqual(cleanup.human(12), "12 bytes")


if __name__ == "__main__":
    unittest.main()
