import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_package  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def good_report():
    persp = [{"type": "standings", "start_s": 0, "end_s": 3}]
    t = 3
    for kind in ("chase_far", "cockpit"):
        for idx in (0, 7):
            persp.append({"type": kind, "car_index": idx, "start_s": t, "end_s": t + 10})
            t += 10
    return {
        "schema_version": 1,
        "race": {"track": "example", "session_start_iso": "2026-01-01T20:00:00Z"},
        "report_deadline_iso": "2026-01-03T20:00:00Z",
        "incident": {"id": 1, "lap": 3, "drivers": [
            {"name": "A", "car_index": 0, "role": "reporter"},
            {"name": "B", "car_index": 7, "role": "reported"}]},
        "video": {"file": "incident.mp4", "perspectives": persp},
        "comment_draft": "Contact at the apex; I was alongside.",
    }


def make_video(path: Path, seconds: int):
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"color=c=black:s=64x64:d={seconds}", "-pix_fmt", "yuv420p", str(path)],
        check=True)


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not installed")
class ValidatePackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def write_package(self, report, seconds=45, extra_video=False):
        make_video(self.tmp / "incident.mp4", seconds)
        if extra_video:
            make_video(self.tmp / "second.mp4", 5)
        (self.tmp / "report.md").write_text("Report", encoding="utf-8")
        (self.tmp / "report.json").write_text(json.dumps(report), encoding="utf-8")

    def test_valid_package(self):
        self.write_package(good_report())
        self.assertEqual(validate_package.validate(self.tmp), [])

    def test_too_long(self):
        self.write_package(good_report(), seconds=200)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R13") for p in problems))

    def test_too_long_allowed_for_blue_flag(self):
        self.write_package(good_report(), seconds=200)
        self.assertEqual(validate_package.validate(self.tmp, blue_flag=True), [])

    def test_two_videos(self):
        self.write_package(good_report(), extra_video=True)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R2") for p in problems))

    def test_missing_cockpit(self):
        report = good_report()
        report["video"]["perspectives"] = [p for p in report["video"]["perspectives"]
                                           if not (p["type"] == "cockpit" and p.get("car_index") == 7)]
        self.write_package(report)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R9") for p in problems))

    def test_standings_must_be_first(self):
        report = good_report()
        report["video"]["perspectives"].reverse()
        self.write_package(report)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R5") for p in problems))


if __name__ == "__main__":
    unittest.main()
