import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import app_api  # noqa: E402
import races  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "lfm-t1-crash.jsonl"  # race 2026-12-12 16:31:51 UTC, one incident


class LinkTests(unittest.TestCase):
    def test_video_links(self):
        for good in ("https://youtu.be/abcDEF12345", "https://www.youtube.com/watch?v=abcDEF12345",
                     "https://youtube.com/shorts/abc", "https://streamable.com/xyz", " https://youtu.be/x \n"):
            self.assertTrue(app_api.is_video_link(good), good)
        for bad in ("", "youtu.be/abc", "https://example.com/watch?v=1", "hello https://youtu.be/x",
                    "https://www.youtube.com/upload"):
            self.assertFalse(app_api.is_video_link(bad), bad)

    def test_left(self):
        deadline = datetime(2026, 12, 14, 16, 0, tzinfo=timezone.utc)
        self.assertEqual(app_api.left(deadline, deadline - timedelta(hours=30)), "30 h left")
        self.assertEqual(app_api.left(deadline, deadline - timedelta(minutes=20)), "20 min left")
        self.assertEqual(app_api.left(deadline, deadline + timedelta(minutes=1)), "closed")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.out = self.tmp / "out"
        self.log = self.out / "logs" / "20261212-173151_vhe_interlagos_s1.jsonl"
        self.log.parent.mkdir(parents=True)
        shutil.copyfile(FIXTURE, self.log)
        header = races.header_of(self.log)
        self.video = self.out / "2026-12-12_vhe_interlagos_race" / "x - Lap 1.mp4"
        self.video.parent.mkdir()
        self.video.write_bytes(b"")
        self.report = self.out / "director" / "reports" / "x - Lap 1.json"
        self.report.parent.mkdir(parents=True)
        self.report.write_text(json.dumps({
            "race": {"track": "Interlagos", "session_start_iso": header["started_iso"], "server_id": "346028-1"},
            "incident": {"id": 1, "lap": 1, "session_time_s": 75.0, "drivers": [
                {"name": "#7 | You Racer", "role": "reporter"}, {"name": "#11 | Sam Example", "role": "involved"}]},
            "video": {"file": str(self.video), "director_run": "run1"},
            "comment_draft": "Lap 1: contact between my car and #11 Sam Example.",
        }), encoding="utf-8")
        races.marker(self.out, self.log).write_text(str(self.video) + "\n", encoding="utf-8")
        for name, value in (("SETTINGS", self.tmp / "settings.ini"),):
            patcher = mock.patch.object(races, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        shutil.copyfile(ROOT / "app" / "CrashReport" / "settings.example.ini", races.SETTINGS)
        races.SETTINGS.write_text(races.SETTINGS.read_text(encoding="utf-8").replace(
            "output_dir =  ", f"output_dir = {self.out}  "), encoding="utf-8")
        for target, value in ((races, "running"), (races, "find_ac_dir")):
            patcher = mock.patch.object(target, value, return_value=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.api = app_api.Api()
        self.api._replay_dir = self.tmp / "replay"
        self.api._window = None

    def test_state_and_cards(self):
        state = self.api.state()
        self.assertFalse(state["setup_done"])
        [race] = state["races"]
        self.assertEqual((race["state"], race["badge"], race["tone"]), ("window closed", "1 ready to file", "ready"))
        self.assertEqual(race["server"], "example server")
        cards = self.api.videos(race["id"])
        [card] = cards["cards"]
        self.assertEqual(card["drivers"], ["#7 You Racer", "#11 Sam Example"])
        self.assertEqual(card["server"], "346028-1")
        self.assertEqual(card["title"], "x - Lap 1")
        self.assertFalse(card["has_thumb"])
        self.assertEqual(self.api.thumbnail(card["report"]), "")
        self.assertIn("lap 1, session time 1:15.0", card["description"])

    def test_link_and_filed_are_saved(self):
        state = self.api.state()
        card = self.api.videos(state["races"][0]["id"])["cards"][0]
        self.assertFalse(self.api.set_link(card["report"], "not a link")["ok"])
        self.assertTrue(self.api.set_link(card["report"], " https://youtu.be/abc ")["ok"])
        self.api.set_filed(card["report"], True)
        saved = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(saved["video"]["youtube_url"], "https://youtu.be/abc")
        self.assertTrue(saved["filed"])
        self.assertNotIn("_path", saved)
        self.assertEqual(self.api.state()["races"][0]["badge"], "All filed")

    def test_not_reported(self):
        state = self.api.state()
        card = self.api.videos(state["races"][0]["id"])["cards"][0]
        self.assertFalse(self.api.set_not_reported(card["report"], "their fault")["ok"])
        self.api.set_filed(card["report"], True)
        self.assertTrue(self.api.set_not_reported(card["report"], "racing incident")["ok"])
        saved = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual((saved["filed"], saved["not_reported"]), (False, "racing incident"))
        self.assertEqual(self.api.state()["races"][0]["badge"], "All done")
        self.assertEqual(self.api.videos(state["races"][0]["id"])["cards"][0]["not_reported"], "racing incident")
        self.api.set_not_reported(card["report"], "")
        saved = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertNotIn("not_reported", saved)
        self.assertEqual(self.api.state()["races"][0]["badge"], "1 ready to file")

    def test_only_its_own_files(self):
        self.api.state()
        other = self.tmp / "elsewhere.json"
        other.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.api.set_filed(str(other), True)
        with self.assertRaises(ValueError):
            self.api.play(str(self.tmp / "evil.exe"))

    def test_record_refused_while_ac_runs(self):
        self.api.state()
        self.assertEqual(self.api.can_record(), {"ok": False, "reason": "ac_open"})  # running() is True for all

    def test_setup(self):
        self.api.set_account(True)
        self.assertTrue(self.api.state()["lfm_plus"])
        self.api.finish_setup()
        self.assertTrue(self.api.state()["setup_done"])


    # --- Settings > Data (D35) --------------------------------------------------------------------------
    def test_data_settings_round_trip(self):
        s = self.api.settings()
        self.assertEqual((s["keep_logs_days"], s["keep_videos_days"], s["delete_video_when_done"]), (7, 14, False))
        self.assertEqual(s["folder"], str(self.out))
        self.assertEqual(s["usage_bytes"]["logs"], self.log.stat().st_size)
        self.assertFalse(self.api.set_data("keep_logs_days", 3)["ok"])  # not a choice the page offers
        self.assertFalse(self.api.set_data("output_dir", "C:\\")["ok"])
        r = self.api.set_data("keep_videos_days", 30)
        self.assertTrue(r["ok"])
        self.assertEqual(r["settings"]["keep_videos_days"], 30)
        self.assertIn("keep_videos_days = 30", races.SETTINGS.read_text(encoding="utf-8"))
        self.assertTrue(self.api.set_data("delete_video_when_done", True)["settings"]["delete_video_when_done"])

    def test_delete_when_done(self):
        card = self.api.videos(self.api.state()["races"][0]["id"])["cards"][0]
        self.assertFalse(self.api.set_filed(card["report"], True)["deleted"])  # switch off: the video stays
        self.api.set_filed(card["report"], False)
        self.api.set_data("delete_video_when_done", True)
        with mock.patch.object(app_api.cleanup, "recycle", side_effect=lambda p: p.unlink() or True) as recycle:
            self.assertTrue(self.api.set_filed(card["report"], True)["deleted"])
        recycle.assert_called_once_with(self.video)
        saved = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(saved["video"]["deleted"]["why"], "done")
        [card] = self.api.videos(self.api.state()["races"][0]["id"])["cards"]
        self.assertTrue(card["deleted"])  # the card stays, without its video

    def test_delete_done_videos(self):
        card = self.api.videos(self.api.state()["races"][0]["id"])["cards"][0]
        self.api.set_not_reported(card["report"], "racing incident")
        self.assertEqual(self.api.settings()["done_videos"], 1)
        with mock.patch.object(app_api.cleanup, "recycle", side_effect=lambda p: p.unlink() or True):
            self.assertEqual(self.api.delete_done_videos()["videos"], 1)
        self.assertEqual(self.api.settings()["done_videos"], 0)

    def test_new_folder_starts_fresh(self):
        new = self.tmp / "elsewhere"
        with mock.patch.object(races, "running", return_value=False):
            r = self.api._set_folder(new)
        self.assertTrue(r["ok"])
        self.assertEqual(r["settings"]["folder"], str(new))
        self.assertEqual(self.api.state()["races"], [])  # the old folder's races stay there
        self.assertTrue(self.log.is_file())
        ini = races.read_settings(races.SETTINGS)
        self.assertEqual(app_api.cleanup.data_settings(ini)["old_output_dirs"], [self.out])

    def test_folder_not_while_ac_runs(self):
        self.assertFalse(self.api.default_folder()["ok"])  # running() is True for all


if __name__ == "__main__":
    unittest.main()
