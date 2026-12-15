import configparser
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import checks  # noqa: E402
import install  # noqa: E402
import paths  # noqa: E402
import races  # noqa: E402
from version import VERSION  # noqa: E402


class VersionTests(unittest.TestCase):
    def test_manifest_matches(self):
        ini = configparser.ConfigParser(inline_comment_prefixes=(";",), strict=False, interpolation=None)
        ini.read(ROOT / "app" / "CrashReport" / "manifest.ini", encoding="utf-8")
        self.assertEqual(ini.get("ABOUT", "VERSION"), VERSION)


class SettingsPathTests(unittest.TestCase):
    def test_repo(self):
        self.assertEqual(paths.settings_file(lambda: None), ROOT / "app" / "CrashReport" / "settings.ini")

    def test_exe(self):
        with mock.patch.object(paths, "FROZEN", True):
            ac = Path("D:/SteamLibrary/steamapps/common/assettocorsa")
            self.assertEqual(paths.settings_file(lambda: ac), ac / "apps" / "lua" / "CrashReport" / "settings.ini")
            self.assertEqual(paths.settings_file(lambda: None), paths.LOCAL / "CrashReport" / "settings.ini")


class InstallAppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.ac = self.tmp / "assettocorsa"
        self.src = self.tmp / "bundle" / "app" / "CrashReport"
        self.src.mkdir(parents=True)
        for name in ("CrashReport.lua", "director.lua", "obs.lua", "manifest.ini"):
            (self.src / name).write_text(f"-- {name} v1\n", encoding="utf-8")
        shutil.copyfile(ROOT / "app" / "CrashReport" / "settings.example.ini", self.src / "settings.example.ini")
        (self.src / "settings.ini").write_text("obs_password = secret\n", encoding="utf-8")  # must never be copied
        patcher = mock.patch.object(races, "running", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.app = paths.app_dir(self.ac)

    def test_fresh_install(self):
        self.assertEqual(install.install_app(self.ac, self.src), "updated")
        self.assertEqual((self.app / "director.lua").read_text(encoding="utf-8"), "-- director.lua v1\n")
        self.assertEqual((self.app / "settings.ini").read_text(encoding="utf-8"),
                         (self.src / "settings.example.ini").read_text(encoding="utf-8"))
        self.assertEqual(install.install_app(self.ac, self.src), "up to date")

    def test_update_keeps_settings(self):
        install.install_app(self.ac, self.src)
        (self.app / "settings.ini").write_text("[OUTPUT]\nlfm_plus = true\n", encoding="utf-8")
        (self.src / "director.lua").write_text("-- director.lua v2\n", encoding="utf-8")
        self.assertEqual(install.install_app(self.ac, self.src), "updated")
        self.assertEqual((self.app / "director.lua").read_text(encoding="utf-8"), "-- director.lua v2\n")
        self.assertEqual((self.app / "settings.ini").read_text(encoding="utf-8"), "[OUTPUT]\nlfm_plus = true\n")

    def test_not_while_ac_runs(self):
        with mock.patch.object(races, "running", return_value=True):
            self.assertEqual(install.install_app(self.ac, self.src), "ac running")
        self.assertFalse(self.app.exists())

    @unittest.skipIf(checks.on_network_drive(Path(tempfile.gettempdir())), "junctions need a local drive")
    def test_developer_link_left_alone(self):
        repo_app = self.tmp / "repo" / "app" / "CrashReport"
        repo_app.mkdir(parents=True)
        (repo_app / "manifest.ini").write_text("dev\n", encoding="utf-8")
        checks.link_app(self.ac, repo_app)
        self.assertEqual(install.install_app(self.ac, self.src), "linked")
        self.assertEqual(sorted(p.name for p in repo_app.iterdir()), ["manifest.ini"])
        self.app.rmdir()  # the junction, not the repo folder


class InstallSelfTests(unittest.TestCase):
    def test_installed_copy_just_runs(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        exe = tmp / install.EXE_NAME
        exe.write_bytes(b"MZ")
        with mock.patch.object(install, "register") as register, mock.patch.object(install, "make_shortcut") as lnk:
            self.assertTrue(install.install_self(exe, tmp))
        register.assert_not_called()
        lnk.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class UninstallTests(unittest.TestCase):
    """remove_traces (D36) against a made-up user profile."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.obs = self.tmp / "obs-studio"
        (self.obs / "basic" / "profiles" / "CrashReport").mkdir(parents=True)
        (self.obs / "basic" / "profiles" / "Mine").mkdir()
        (self.obs / "basic" / "profiles" / "CrashReport" / "basic.ini").write_text("x", encoding="utf-8")
        scenes = self.obs / "basic" / "scenes"
        scenes.mkdir()
        for name in ("CrashReport.json", "CrashReport.json.bak", "Mine.json"):
            (scenes / name).write_text("{}", encoding="utf-8")
        (self.obs / "user.ini").write_text("[Basic]\nProfile=Mine\nProfileDir=Mine\nSceneCollection=Mine\n"
                                          "SceneCollectionFile=Mine\n", encoding="utf-8")
        ws = self.obs / "plugin_config" / "obs-websocket"
        ws.mkdir(parents=True)
        (ws / "config.json").write_text('{"server_enabled": true, "server_password": "ours"}', encoding="utf-8")
        (ws / "config.json.crashreport-backup").write_text('{"server_enabled": false}', encoding="utf-8")
        self.ac = self.tmp / "Assetto Corsa"
        cfg = self.ac / "cfg"
        cfg.mkdir(parents=True)
        (cfg / "replay.ini").write_text("[AUTOSAVE]\nENABLED=1\n", encoding="utf-8")
        (cfg / "replay.ini.crashreport-setup-backup").write_text("[AUTOSAVE]\nENABLED=0\n", encoding="utf-8")
        (cfg / "race.ini").write_text("crashreport's offline race\n", encoding="utf-8")
        (cfg / "race.ini.crashreport-backup").write_text("the user's race\n", encoding="utf-8")
        (cfg / "extension").mkdir()  # D38: created by the run (no user override before), so it goes
        (cfg / "extension" / "general.ini").write_text("[DEV]\nLUA_APPS_DIR=lua-crashreport-run\n", encoding="utf-8")
        (cfg / "extension" / "general.ini.crashreport-absent").write_text("", encoding="utf-8")
        self.out = self.tmp / "CrashReport"
        (self.out / "logs").mkdir(parents=True)
        (self.out / "logs" / "a.jsonl").write_text("{}", encoding="utf-8")
        (self.out / "runs" / "1").mkdir(parents=True)
        (self.out / "runs" / "1" / "run.txt").write_text("replay: AC_R_x.acreplay, track: t/l\n", encoding="utf-8")
        (self.ac / "replay").mkdir()
        (self.ac / "replay" / "AC_R_x.acreplay").write_bytes(b"copy")
        self.local = self.tmp / "Local" / "CrashReport"
        (self.local / "webview").mkdir(parents=True)

    def remove(self, delete_data: bool) -> list[str]:
        return install.remove_traces(delete_data, [self.out], self.obs, self.ac, self.local)

    def test_everything_goes_but_the_data_by_choice(self):
        self.assertEqual(self.remove(False), [])
        self.assertFalse((self.obs / "basic" / "profiles" / "CrashReport").exists())
        self.assertTrue((self.obs / "basic" / "profiles" / "Mine").is_dir())
        self.assertEqual(sorted(p.name for p in (self.obs / "basic" / "scenes").iterdir()), ["Mine.json"])
        ws = self.obs / "plugin_config" / "obs-websocket"
        self.assertEqual((ws / "config.json").read_text(encoding="utf-8"), '{"server_enabled": false}')
        self.assertFalse((ws / "config.json.crashreport-backup").exists())
        cfg = self.ac / "cfg"
        self.assertEqual(sorted(p.name for p in cfg.iterdir()), ["extension", "race.ini", "replay.ini"])
        self.assertEqual(list((cfg / "extension").iterdir()), [])
        self.assertEqual((cfg / "race.ini").read_text(encoding="utf-8"), "the user's race\n")
        self.assertIn("ENABLED=1", (cfg / "replay.ini").read_text(encoding="utf-8"))  # autosave stays on
        self.assertFalse((self.ac / "replay" / "AC_R_x.acreplay").exists())
        self.assertFalse(self.local.exists())
        self.assertTrue((self.out / "logs" / "a.jsonl").is_file())

    def test_run_apps_link_goes_app_stays(self):
        app = self.tmp / "AC" / "apps" / "lua" / "CrashReport"
        app.mkdir(parents=True)
        (app / "CrashReport.lua").write_text("--", encoding="utf-8")
        link = self.tmp / "AC" / "apps" / "lua-crashreport-run" / "CrashReport"
        link.parent.mkdir()
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(app)], check=True, capture_output=True)
        install.remove_run_apps(self.tmp / "AC")
        self.assertFalse(link.parent.exists())
        self.assertTrue((app / "CrashReport.lua").is_file())

    def test_restore_after_a_run_that_stopped(self):
        # D39: Settings > Restore my Assetto Corsa settings, without uninstalling anything.
        ac_dir = self.tmp / "AC"
        (ac_dir / "apps" / install.RUN_APPS).mkdir(parents=True)
        self.assertEqual(install.run_leftovers(self.ac, ac_dir), ["general.ini", "race.ini", "apps"])
        self.assertEqual(install.restore_run(self.ac, ac_dir), ["general.ini", "race.ini", "apps"])
        cfg = self.ac / "cfg"
        self.assertEqual((cfg / "race.ini").read_text(encoding="utf-8"), "the user's race\n")
        self.assertFalse((cfg / "extension" / "general.ini").exists())
        self.assertFalse((ac_dir / "apps" / install.RUN_APPS).exists())
        self.assertTrue((cfg / "replay.ini.crashreport-setup-backup").is_file())  # the wizard's, not a run's
        self.assertTrue((self.obs / "basic" / "profiles" / "CrashReport").is_dir())  # OBS untouched
        self.assertEqual(install.run_leftovers(self.ac, ac_dir), [])

    def test_data_too(self):
        self.remove(True)
        self.assertFalse(self.out.exists())

    def test_obs_profile_in_use_stays(self):
        (self.obs / "user.ini").write_text("[Basic]\nProfile=CrashReport\n", encoding="utf-8")
        [note] = self.remove(False)
        self.assertIn("CrashReport", note)
        self.assertTrue((self.obs / "basic" / "profiles" / "CrashReport").is_dir())

    def test_no_websocket_backup_leaves_config(self):
        ws = self.obs / "plugin_config" / "obs-websocket"
        (ws / "config.json.crashreport-backup").unlink()
        self.remove(False)
        self.assertIn("ours", (ws / "config.json").read_text(encoding="utf-8"))

    def test_data_folders(self):
        other = self.tmp / "D" / "CrashReport"
        other.mkdir(parents=True)
        ini = configparser.ConfigParser(inline_comment_prefixes=(";",), interpolation=None)
        ini.read_string(f"[OUTPUT]\noutput_dir = {self.out}\n[DATA]\nold_output_dirs = {other}|{self.out}|"
                        f"{self.tmp / 'gone'}\n")
        self.assertEqual(install.data_folders(ini), [self.out, other])
