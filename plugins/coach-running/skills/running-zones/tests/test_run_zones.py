import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import run_zones as rz  # noqa: E402


class PaceZonesTest(unittest.TestCase):
    def setUp(self):
        self.z = {z["zone"]: z for z in rz.pace_zones(rz.parse_pace("4:50"))}

    def test_friel_bounds_metric(self):
        # threshold 4:50/km = 290 s
        self.assertEqual(self.z["Z1"]["fast"], "6:14")   # 129%
        self.assertEqual(self.z["Z2"]["fast"], "5:31")   # 114%
        self.assertEqual(self.z["Z5c"]["slow"], "4:20")  # just faster than Z5b's 90%

    def test_threshold_pace_is_in_z5a(self):
        self.assertEqual(self.z["Z5a"]["slow"], "4:50")
        self.assertEqual(self.z["Z4"]["fast"], "4:51")

    def test_contiguous_and_getting_faster(self):
        zs = rz.pace_zones(290)
        for a, b in zip(zs, zs[1:]):
            self.assertEqual(b["slow_s"], a["fast_s"] - 1, (a["zone"], b["zone"]))
            if b["fast_s"] is not None:
                self.assertLessEqual(b["fast_s"], b["slow_s"])

    def test_imperial_is_per_mile(self):
        zi = {z["zone"]: z for z in rz.pace_zones(290, "imperial")}
        # 4:50/km = 7:47/mile; Z2 fast end 114% -> 8:52/mile
        self.assertEqual(zi["Z2"]["fast"], "8:52")

    def test_parse_pace(self):
        self.assertEqual(rz.parse_pace("4:50"), 290)
        for bad in ("450", "4:75", "0:00", "x:yy"):
            with self.assertRaises(ValueError):
                rz.parse_pace(bad)


class HrZonesTest(unittest.TestCase):
    def test_friel_run_hr(self):
        z = {x["zone"]: x for x in rz.hr_zones(172)}
        self.assertEqual(z["Z1"]["bpm_high"], 144)                    # < 85%
        self.assertEqual((z["Z2"]["bpm_low"], z["Z2"]["bpm_high"]), (145, 153))
        self.assertEqual(z["Z5a"]["bpm_low"], 171)
        self.assertIsNone(z["Z5c"]["bpm_high"])

    def test_markdown(self):
        md = rz.to_markdown(290, "metric", rz.pace_zones(290), rz.hr_zones(172), 172)
        self.assertIn("threshold 4:50 min/km", md)
        self.assertIn("| Z1 | Recovery | slower than 6:14 |", md)
        self.assertIn("LTHR 172 bpm", md)


if __name__ == "__main__":
    unittest.main()
