import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import update  # noqa: E402

EXE_URL = "https://github.com/LaurensVR3/CrashReport/releases/download/v0.0.4/CrashReport.exe"


def answer(**over):
    """GitHub's releases/latest answer, cut down to what update.py reads."""
    data = {"tag_name": "v0.0.4", "draft": False, "prerelease": False,
            "html_url": "https://github.com/LaurensVR3/CrashReport/releases/tag/v0.0.4",
            "assets": [{"name": "THIRD_PARTY_LICENSES.txt", "browser_download_url": "https://github.com/x"},
                       {"name": "CrashReport.exe", "browser_download_url": EXE_URL, "size": 5,
                        "digest": "sha256:" + hashlib.sha256(b"hello").hexdigest()}]}
    data.update(over)
    return data


class UpdateTests(unittest.TestCase):
    def test_versions(self):
        self.assertTrue(update.is_newer("0.0.4", "0.0.3"))
        self.assertTrue(update.is_newer("0.1.0", "0.0.10"))
        self.assertFalse(update.is_newer("0.0.3", "0.0.3"))
        self.assertFalse(update.is_newer("0.0.2", "0.0.3"))
        self.assertFalse(update.is_newer("", "0.0.3"))

    def test_release_info(self):
        info = update.release_info(answer())
        self.assertEqual(info["version"], "0.0.4")
        self.assertEqual(info["url"], EXE_URL)
        self.assertEqual(info["sha256"], hashlib.sha256(b"hello").hexdigest())

    def test_no_exe_from_elsewhere_drafts_or_prereleases(self):
        other = answer(assets=[{"name": "CrashReport.exe", "browser_download_url": "https://example.com/x.exe"}])
        self.assertIsNone(update.release_info(other))
        self.assertIsNone(update.release_info(answer(prerelease=True)))
        self.assertIsNone(update.release_info(answer(assets=[])))

    def test_only_a_whole_download_becomes_the_exe(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        info = update.release_info(answer())
        part = tmp / "CrashReport.exe.part"
        part.write_bytes(b"hellx")
        with self.assertRaises(RuntimeError):
            update.verified(part, 5, hashlib.sha256(b"hellx").hexdigest(), info)
        self.assertFalse(part.exists())
        part.write_bytes(b"hello")
        exe = update.verified(part, 5, hashlib.sha256(b"hello").hexdigest(), info)
        self.assertEqual(exe.name, "CrashReport.exe")
        self.assertEqual(exe.read_bytes(), b"hello")


if __name__ == "__main__":
    unittest.main()
