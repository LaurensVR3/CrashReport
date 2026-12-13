import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import find_incidents  # noqa: E402

# 155 to 175 s of a real LFM race (2026-12-12, driver names replaced). The player (car 0) crashed
# in turn 1 on lap 1 at 163.9 s: first with car 10, then cars 4 and 12. Confirmed by the maintainer.
FIXTURE = ROOT / "tests" / "fixtures" / "lfm-t1-crash.jsonl"


class FindIncidentsTest(unittest.TestCase):
    def setUp(self):
        self.header, self.samples = find_incidents.read_log(FIXTURE)

    def test_finds_the_turn_one_crash_once(self):
        incidents = find_incidents.find_incidents(self.header, self.samples)
        self.assertEqual(len(incidents), 1)
        inc = incidents[0]
        self.assertAlmostEqual(inc["session_time_s"], 163.9, delta=0.2)
        self.assertEqual(inc["replay_frame"], 10853)
        self.assertEqual(inc["lap"], 0)
        self.assertEqual([c["car_index"] for c in inc["other_cars"]], [10, 4, 12])
        self.assertEqual(inc["other_cars"][0]["driver"], "Driver 10")

    def test_solo_hit_is_not_an_incident(self):
        samples = copy.deepcopy(self.samples)
        for s in samples:  # move every other car 1 km away: the same damage is now a solo hit
            for row in s["cars"]:
                if row[0] != 0:
                    row[1] += 1000
        self.assertEqual(find_incidents.find_incidents(self.header, samples), [])


if __name__ == "__main__":
    unittest.main()
