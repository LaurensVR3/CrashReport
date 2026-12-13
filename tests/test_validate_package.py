import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_package  # noqa: E402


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


def box(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(body), kind) + body


def make_video(path: Path, seconds: int, version: int = 0):
    """An MP4 with only the boxes the validator reads: ftyp, mdat, moov/mvhd (timescale 1000)."""
    if version == 0:
        mvhd = bytes([0, 0, 0, 0]) + struct.pack(">IIII", 0, 0, 1000, seconds * 1000) + bytes(80)
    else:
        mvhd = bytes([1, 0, 0, 0]) + struct.pack(">QQIQ", 0, 0, 1000, seconds * 1000) + bytes(80)
    path.write_bytes(box(b"ftyp", b"isom" + bytes(4)) + box(b"mdat", bytes(64)) + box(b"moov", box(b"mvhd", mvhd)))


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
        persp = report["video"]["perspectives"]
        persp[0]["start_s"], persp[0]["end_s"] = 43, 46
        self.write_package(report)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R5") for p in problems))

    def test_standings_whole_video(self):
        report = good_report()
        report["video"]["perspectives"][0]["end_s"] = 43
        self.write_package(report)
        self.assertEqual(validate_package.validate(self.tmp), [])

    def test_others_involved_without_reported(self):
        report = good_report()
        report["incident"]["drivers"][1]["role"] = "involved"
        self.write_package(report)
        self.assertEqual(validate_package.validate(self.tmp), [])

    def test_reporter_alone(self):
        report = good_report()
        report["incident"]["drivers"] = report["incident"]["drivers"][:1]
        self.write_package(report)
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R8") for p in problems))

    def test_mp4_duration_64bit_header(self):
        make_video(self.tmp / "v.mp4", 95, version=1)
        self.assertAlmostEqual(validate_package.mp4_duration(self.tmp / "v.mp4"), 95.0)

    def test_unfinished_mp4(self):
        (self.tmp / "incident.mp4").write_bytes(box(b"ftyp", b"isom" + bytes(4)) + box(b"mdat", bytes(64)))
        (self.tmp / "report.md").write_text("Report", encoding="utf-8")
        (self.tmp / "report.json").write_text(json.dumps(good_report()), encoding="utf-8")
        problems = validate_package.validate(self.tmp)
        self.assertTrue(any(p.startswith("R13") for p in problems))


if __name__ == "__main__":
    unittest.main()
