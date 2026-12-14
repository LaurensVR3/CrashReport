import configparser
import shutil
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
