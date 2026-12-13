import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import obs_control  # noqa: E402
import races  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "lfm-t1-crash.jsonl"  # race 2026-12-12 16:31:51 UTC, one incident
START = datetime(2026, 12, 12, 16, 31, 51, tzinfo=timezone.utc).timestamp()
REPLAY_NAME = "AC_121226-{}_{}_ks_mazda_mx5_cup_vhe_interlagos_acf_gp_lfm.acreplay"


def touch(path: Path, mtime: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    os.utime(path, (mtime, mtime))


class RaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.out, self.replays = self.tmp / "out", self.tmp / "replay"
        self.log = self.out / "logs" / "20261212-173151_vhe_interlagos_s1.jsonl"
        self.log.parent.mkdir(parents=True)
        shutil.copyfile(FIXTURE, self.log)
        self.replays.mkdir()

    def test_race_replay_not_the_qualifying_one(self):
        touch(self.replays / REPLAY_NAME.format("173151", "Q"), START + 1)      # saved as the race starts
        touch(self.replays / REPLAY_NAME.format("135519", "R"), START - 4 * 3600)  # an earlier race
        touch(self.replays / REPLAY_NAME.format("175516", "R"), START + 24 * 60)
        touch(self.replays / REPLAY_NAME.format("195516", "R"), START + 3 * 3600)  # a later race
        header = races.header_of(self.log)
        self.assertEqual(races.find_replay(header, self.replays).name, REPLAY_NAME.format("175516", "R"))

    def test_new_race_with_its_incident(self):
        touch(self.replays / REPLAY_NAME.format("175516", "R"), START + 24 * 60)
        [race] = races.list_races(self.out, self.replays, now=datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc))
        self.assertEqual(race.state, "new")
        self.assertEqual(race.server, "example server")
        self.assertEqual(len(race.incidents), 1)
        self.assertEqual(race.steps, 2 * 4 + 1)  # 4 cars, chase and cockpit each, plus the top view
        self.assertEqual(race.deadline, datetime(2026, 12, 14, 16, 31, 51, tzinfo=timezone.utc))

    def test_states(self):
        late = datetime(2026, 12, 15, tzinfo=timezone.utc)
        [race] = races.list_races(self.out, self.replays, now=late)
        self.assertEqual(race.state, "window closed")
        early = datetime(2026, 12, 13, tzinfo=timezone.utc)
        [race] = races.list_races(self.out, self.replays, now=early)
        self.assertEqual(race.state, "no replay")
        races.marker(self.out, self.log).write_text("C:\\x.mp4\n", encoding="utf-8")
        [race] = races.list_races(self.out, self.replays, now=early)
        self.assertEqual(race.state, "videos ready")

    def test_qualifying_logs_are_not_races(self):
        q = self.out / "logs" / "20261212-172031_vhe_interlagos_s0.jsonl"
        header = races.header_of(self.log)
        header["session_type"] = 2
        q.write_text(json.dumps(header) + "\n", encoding="utf-8")
        self.assertEqual(len(races.list_races(self.out, self.replays)), 1)

    def test_progress(self):
        lines = [{"type": "start"},
                 {"type": "incident", "incident": 1, "of": 2, "drivers": {"0": "#7 | A B", "10": "#11 | C D"}},
                 {"type": "recording_started", "ok": True},
                 {"type": "step", "car": 0, "view": "chase"}, {"type": "step_end"},
                 {"type": "step", "car": 10, "view": "cockpit"}]
        self.assertEqual(races.progress(lines, 9), (1, "incident 1 of 2: #11 C D, cockpit"))
        self.assertEqual(races.progress([], 9), (0, "AC is loading the replay"))


class ObsSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.config = self.tmp / "config.json"
        self.settings = self.tmp / "settings.ini"
        self.settings.write_text("[OUTPUT]\noutput_dir = C:\\x\n\n[OBS]\nrecord = false   ; comment\nobs_host = 127.0.0.1\n",
                                 encoding="utf-8")

    def test_websocket_off_is_turned_on_with_backup(self):
        self.config.write_text(json.dumps({"server_enabled": False, "server_port": 4455, "auth_required": False,
                                           "server_password": "", "alerts_enabled": False}), encoding="utf-8")
        port, password = obs_control.prepare_websocket(self.settings, self.config)
        data = json.loads(self.config.read_text(encoding="utf-8"))
        self.assertTrue(data["server_enabled"] and data["auth_required"])
        self.assertEqual(data["server_password"], password)
        self.assertFalse(data["alerts_enabled"])  # other keys kept
        self.assertTrue((self.tmp / "config.json.crashreport-backup").is_file())
        ini = races.read_settings(self.settings)
        self.assertEqual(ini.get("OBS", "obs_password"), password)
        self.assertEqual(ini.get("OBS", "record"), "true")
        self.assertEqual(ini.get("OUTPUT", "output_dir"), "C:\\x")
        self.assertIn("; comment", self.settings.read_text(encoding="utf-8"))

    def test_users_own_password_is_kept(self):
        self.config.write_text(json.dumps({"server_enabled": True, "server_port": 4456, "auth_required": True,
                                           "server_password": "theirs"}), encoding="utf-8")
        before = self.config.read_bytes()
        self.assertEqual(obs_control.prepare_websocket(self.settings, self.config, obs_running=True), (4456, "theirs"))
        self.assertEqual(self.config.read_bytes(), before)
        self.assertFalse((self.tmp / "config.json.crashreport-backup").exists())

    def test_never_changes_a_running_obs(self):
        self.config.write_text(json.dumps({"server_enabled": False}), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            obs_control.prepare_websocket(self.settings, self.config, obs_running=True)
        self.assertEqual(json.loads(self.config.read_text(encoding="utf-8")), {"server_enabled": False})


if __name__ == "__main__":
    unittest.main()
