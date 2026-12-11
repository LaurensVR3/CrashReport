import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import log_summary  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "race-log.example.jsonl"


class LogSummaryTest(unittest.TestCase):
    def setUp(self):
        self.out, self.problems = log_summary.summarise(FIXTURE)
        self.text = "\n".join(self.out)

    def test_header(self):
        self.assertIn("track: example_track", self.text)
        self.assertIn("player car index: 0", self.text)

    def test_counts_and_replay_frame(self):
        self.assertIn("sample 3", self.text)
        self.assertIn("contact 1", self.text)
        self.assertIn("counts up live", self.text)

    def test_gap_is_listed(self):
        self.assertIn("gaps over 1s: 1", self.text)

    def test_contact_and_event_name_the_driver(self):
        self.assertIn("car 0 (Example Driver A) collided_with 2", self.text)
        self.assertIn("disconnected car 1 (Example Driver B)", self.text)

    def test_truncated_last_line_and_error_line_are_problems(self):
        self.assertEqual(len(self.problems), 2)
        self.assertTrue(any("not valid JSON" in p for p in self.problems))
        self.assertTrue(any("nan" in p for p in self.problems))

    def test_fixture_lines_have_the_common_fields(self):
        required = json.loads((ROOT / "schemas" / "race-log.schema.json").read_text(encoding="utf-8"))["required"]
        for n, line in log_summary.read_lines(FIXTURE):
            if line is not None:
                for key in required:
                    self.assertIn(key, line, f"line {n} lacks {key}")


if __name__ == "__main__":
    unittest.main()
