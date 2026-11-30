import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import thresholds as t  # noqa: E402


class CyclingTest(unittest.TestCase):
    def test_protocols(self):
        self.assertEqual(t.ftp_ramp(390), 292)
        self.assertEqual(t.ftp_20min(310), 294)
        self.assertEqual(t.ftp_8min([330, 326]), 295)

    def test_8min_needs_two_efforts(self):
        with self.assertRaises(ValueError):
            t.ftp_8min([330])


class RunningTest(unittest.TestCase):
    def test_30min_tt(self):
        self.assertEqual(t.pace_str(t.run_30min(6.0)), "5:00")

    def test_race_estimate_is_slower_than_10k_pace(self):
        p10k = t.parse_time("48:30") / 10
        thr = t.run_from_race(10, t.parse_time("48:30"))
        self.assertGreater(thr, p10k)        # ~60-min pace is slower than a 48:30 10k
        self.assertLess(thr - p10k, 15)      # but only by seconds per km
        # a 60-minute race predicts itself
        self.assertAlmostEqual(t.run_from_race(12, 3600), 300, places=6)

    def test_parse_time(self):
        self.assertEqual(t.parse_time("48:30"), 2910)
        self.assertEqual(t.parse_time("1:02:03"), 3723)
        for bad in ("abc", "0:00", "5"):
            with self.assertRaises(ValueError):
                t.parse_time(bad)


if __name__ == "__main__":
    unittest.main()
