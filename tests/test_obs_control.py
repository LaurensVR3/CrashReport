import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import obs_control  # noqa: E402


class SetIniValue(unittest.TestCase):
    def test_obs_file_with_bom(self):
        """OBS's user.ini starts with a BOM; its key must be replaced in place, written without spaces (D42)."""
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp) / "user.ini"
            ini.write_text("\ufeff[General]\nFirstRun=true\nConfirmOnExit=true\n\n[BasicWindow]\nX=1\n", encoding="utf-8")
            obs_control.set_ini_value(ini, "General", "ConfirmOnExit", "false", sep="=")
            lines = ini.read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual([l for l in lines if "ConfirmOnExit" in l], ["ConfirmOnExit=false"])
            self.assertEqual(lines.count("[General]"), 1)

    def test_default_keeps_spaces_and_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp) / "settings.ini"
            ini.write_text("[OBS]\nobs_port = 4455   ; port\n", encoding="utf-8")
            obs_control.set_ini_value(ini, "OBS", "obs_port", "4460")
            self.assertIn("obs_port = 4460   ; port", ini.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
