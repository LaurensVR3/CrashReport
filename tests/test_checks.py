import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import checks  # noqa: E402
import races  # noqa: E402

# AC's own replay.ini as found on the dev PC (2026-12-14): autosave on, a tiny size limit.
REPLAY_INI = """[REPLAY]
MAX_SIZE_MB=26    ; specify a max size

[QUALITY]
LEVEL=3 ; 0=~7Hz , 1=~10Hz, 2=~15Hz 3=~30Hz 4=~60Hz

[AUTOSAVE]
ENABLED=1 ;if 0 you have the previous system
RACE=2 ;max number of race to be recorded (-1 = infinite)
QUALIFY=1 ;max number of qualify to be recorded (-1 = infinite)
"""


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.ini = self.tmp / "cfg" / "replay.ini"
        self.ini.parent.mkdir()
        self.ini.write_text(REPLAY_INI, encoding="utf-8")
        patcher = mock.patch.object(races, "running", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_state(self):
        self.assertEqual(checks.replay_state(self.ini), (True, 26, 2))
        self.assertFalse(checks.replay_ok(self.ini))

    def test_missing_file_is_off(self):
        self.assertEqual(checks.replay_state(self.tmp / "nope.ini"), (False, 0, 0))

    def test_fix_keeps_comments_and_backs_up(self):
        checks.fix_replay(self.ini)
        self.assertTrue(checks.replay_ok(self.ini))
        text = self.ini.read_text(encoding="utf-8")
        self.assertIn(f"MAX_SIZE_MB={checks.REPLAY_SIZE_MB} ; specify a max size", text)
        self.assertIn(f"RACE={checks.REPLAY_RACES_KEPT} ;max number of race", text)
        self.assertIn("LEVEL=3 ;", text)
        self.assertIn("QUALIFY=1", text)
        backup = self.ini.with_name("replay.ini" + checks.SETUP_BACKUP)
        self.assertEqual(backup.read_text(encoding="utf-8"), REPLAY_INI)
        checks.fix_replay(self.ini)  # a second fix keeps the first backup
        self.assertEqual(backup.read_text(encoding="utf-8"), REPLAY_INI)

    def test_fix_keeps_higher_user_values(self):
        self.ini.write_text("[REPLAY]\nMAX_SIZE_MB=4000\n[AUTOSAVE]\nENABLED=0\nRACE=-1\n", encoding="utf-8")
        checks.fix_replay(self.ini)
        self.assertEqual(checks.replay_state(self.ini), (True, 4000, -1))

    def test_fix_creates_missing_file(self):
        path = self.tmp / "new" / "replay.ini"
        checks.fix_replay(path)
        self.assertTrue(checks.replay_ok(path))

    def test_fix_refused_while_ac_runs(self):
        with mock.patch.object(races, "running", return_value=True):
            with self.assertRaises(RuntimeError):
                checks.fix_replay(self.ini)
        self.assertEqual(self.ini.read_text(encoding="utf-8"), REPLAY_INI)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.settings = self.tmp / "settings.ini"
        shutil.copyfile(ROOT / "app" / "CrashReport" / "settings.example.ini", self.settings)

    def test_account(self):
        checks.set_account(self.settings, True)
        ini = races.read_settings(self.settings)
        self.assertTrue(races.lfm_plus(ini))
        self.assertEqual(races.max_reports(ini), 3)
        checks.set_account(self.settings, False)
        ini = races.read_settings(self.settings)
        self.assertFalse(races.lfm_plus(ini))
        self.assertEqual(races.max_reports(ini), 2)

    def test_setup_done(self):
        self.assertFalse(checks.setup_done(races.read_settings(self.settings)))
        checks.mark_setup_done(self.settings)
        self.assertTrue(checks.setup_done(races.read_settings(self.settings)))
        self.assertEqual(races.output_dir(races.read_settings(self.settings)).name, "CrashReport")


class AppLinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.ac = self.tmp / "assettocorsa"
        self.app = self.tmp / "repo" / "app" / "CrashReport"
        self.app.mkdir(parents=True)
        (self.app / "manifest.ini").write_text("[ABOUT]\n", encoding="utf-8")

    @unittest.skipIf(checks.on_network_drive(Path(tempfile.gettempdir())), "junctions need a local drive")
    def test_link_then_kept(self):
        self.assertFalse(checks.app_linked(self.ac))
        checks.link_app(self.ac, self.app)
        self.assertTrue(checks.app_linked(self.ac))
        self.assertIn("Already linked", checks.link_app(self.ac, self.app))
        checks.app_link(self.ac).rmdir()  # removes the junction, not the app
        self.assertTrue((self.app / "manifest.ini").is_file())

    def test_plain_folder_is_not_replaced(self):
        checks.app_link(self.ac).mkdir(parents=True)
        with self.assertRaises(RuntimeError):
            checks.link_app(self.ac, self.app)


if __name__ == "__main__":
    unittest.main()
