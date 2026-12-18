import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import find_incidents  # noqa: E402
import make_package  # noqa: E402
from test_validate_package import make_video  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "lfm-t1-crash.jsonl"


def director_log(video: Path | None, cars=(0, 10, 4, 12)) -> list[dict]:
    """What director.lua writes for one incident: 2 views per car, then the top view."""
    rows = [{"type": "start"}, {"type": "incident", "incident": 1, "of": 1, "cars": list(cars), "clock_s": 10.0}]
    if video:
        rows.append({"type": "recording_started", "ok": True, "clock_s": 12.0})
    t = 13.0
    for car in cars:
        for view in ("chase", "cockpit"):
            rows += [{"type": "step", "car": car, "view": view, "clock_s": t},
                     {"type": "step_end", "clock_s": t + 10}]
            t += 10
    rows += [{"type": "step", "car": cars[0], "view": "top", "clock_s": t}, {"type": "step_end", "clock_s": t + 10}]
    if video:
        rows.append({"type": "recording_stopped", "ok": True, "output_path": str(video), "clock_s": t + 11})
    rows.append({"type": "done"})
    return rows


class MakePackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.incidents = self.tmp / "incidents.json"  # the T1 crash, as tools/find_incidents.py writes it
        find_incidents.main([str(FIXTURE), "-o", str(self.incidents)])

    def run_build(self, video: Path | None):
        director = self.tmp / "director" / "run.jsonl"
        director.parent.mkdir()
        director.write_text("\n".join(json.dumps(r) for r in director_log(video)), encoding="utf-8")
        return make_package.build(self.incidents, director, self.tmp / "out", lfm_plus=False)

    def report_data(self, video: Path) -> dict:
        path = self.tmp / "director" / "reports" / (video.stem + ".json")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_only_some_incidents(self):
        """D43: a run that played only incident 2 (as its incident 1) names and fills in only incident 2, with the
        number its name has among all of the race's incidents."""
        data = json.loads(self.incidents.read_text(encoding="utf-8"))
        data["incidents"] = data["incidents"] * 2  # two incidents with the same drivers and lap
        self.incidents.write_text(json.dumps(data), encoding="utf-8")
        video = self.tmp / "obs.mp4"
        make_video(video, 95)
        director = self.tmp / "director" / "run.jsonl"
        director.parent.mkdir()
        director.write_text("\n".join(json.dumps(r) for r in director_log(video)), encoding="utf-8")
        [(out, problems, _)] = make_package.build(self.incidents, director, self.tmp / "out", False, only=[2])
        self.assertEqual(problems, [])
        self.assertEqual(out.name, "example server - Driver 0 vs Driver 10 - Lap 1 (2).mp4")
        report = self.report_data(out)
        self.assertEqual((report["incident"]["id"], report["video"]["director_incident"]), (2, 1))
        self.assertEqual(len(report["video"]["perspectives"]), 1 + 2 * 4 + 1)

    def test_names(self):
        self.assertEqual(make_package.server_id("lowfuelmotorsport.com | 346028|1"), "346028-1")
        self.assertEqual(make_package.race_id("lowfuelmotorsport.com | 346028|1"), "346028")
        self.assertEqual(make_package.race_id("lowfuelmotorsport.com | Mazda Cup | DRY Practice 1 EU"), "")
        self.assertEqual(make_package.race_id("my server | 12|1"), "")
        self.assertEqual(make_package.display("#11 | Sam Example"), "#11 Sam Example")
        self.assertEqual(make_package.file_safe('a/b: "c"?'), "a-b- -c")

    def test_t1_crash_package_is_valid(self):
        video = self.tmp / "obs.mp4"
        make_video(video, 95)
        [(out, problems, summary)] = self.run_build(video)
        self.assertEqual(problems, [])
        self.assertEqual(out.parent.name, "2026-12-12_vhe_interlagos_race")
        self.assertEqual(out.name, "example server - Driver 0 vs Driver 10 - Lap 1.mp4")
        self.assertTrue(out.is_file())
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()), [out.name])  # only the video for the user
        self.assertIn("Driver 4", summary)
        report = self.report_data(out)
        self.assertEqual(report["incident"]["lap"], 1)
        self.assertEqual(report["incident"]["category"], "Causing a collision in Lap 1")
        self.assertEqual(report["report_deadline_iso"], "2026-12-14T16:31:51Z")
        self.assertEqual([d["role"] for d in report["incident"]["drivers"]], ["reporter", "involved", "involved", "involved"])
        persp = report["video"]["perspectives"]
        self.assertEqual(persp[0], {"type": "standings", "start_s": 0, "end_s": 95.0})
        self.assertEqual(persp[1], {"type": "chase_far", "car_index": 0, "start_s": 1.0, "end_s": 11.0})
        self.assertEqual(persp[-1]["type"], "free_cam")

    def test_report_text_stays_factual(self):
        make_video(self.tmp / "obs.mp4", 95)
        [(out, _, _)] = self.run_build(self.tmp / "obs.mp4")
        report = self.report_data(out)
        text = report["comment_draft"].lower()
        for word in ("fault", "caused", "his fault", "dive", "reckless", "punted"):
            self.assertNotIn(word, text)
        self.assertNotIn("reported", [d["role"] for d in report["incident"]["drivers"]])

    def test_failed_recording_marks_video_missing(self):
        [(out, problems, _)] = self.run_build(None)
        self.assertTrue(any(p.startswith("R2") for p in problems))
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
