import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import zones  # noqa: E402


class PowerZonesTest(unittest.TestCase):
    def setUp(self):
        self.z = {z["zone"]: z for z in zones.power_zones(295)}

    def test_coggan_bands(self):
        self.assertEqual((self.z["Z1"]["watts_low"], self.z["Z1"]["watts_high"]), (None, 162))
        self.assertEqual((self.z["Z2"]["watts_low"], self.z["Z2"]["watts_high"]), (163, 221))
        self.assertEqual((self.z["Z4"]["watts_low"], self.z["Z4"]["watts_high"]), (267, 310))
        self.assertEqual((self.z["Z7"]["watts_low"], self.z["Z7"]["watts_high"]), (443, None))

    def test_no_gaps_or_overlaps(self):
        main = [z for z in zones.power_zones(295) if z["zone"] != "SS"]
        for a, b in zip(main, main[1:]):
            self.assertEqual(b["watts_low"], a["watts_high"] + 1)

    def test_sweet_spot_sits_between_tempo_and_threshold(self):
        order = [z["zone"] for z in zones.power_zones(295)]
        self.assertEqual(order.index("SS") + 1, order.index("Z4"))
        self.assertEqual(order.index("SS") - 1, order.index("Z3"))
        self.assertEqual((self.z["SS"]["watts_low"], self.z["SS"]["watts_high"]), (248, 286))

    def test_rejects_bad_ftp(self):
        with self.assertRaises(ValueError):
            zones.power_zones(0)


class HrZonesTest(unittest.TestCase):
    def test_lthr_preferred_over_max_hr(self):
        hr = zones.hr_zones(lthr=168, max_hr=185)
        self.assertEqual(hr["basis"], "lthr")
        z2 = hr["zones"][1]
        self.assertEqual((z2["bpm_low"], z2["bpm_high"]), (137, 150))

    def test_max_hr_fallback_is_marked_approximate(self):
        hr = zones.hr_zones(max_hr=185)
        self.assertEqual(hr["basis"], "max_hr_approximate")
        self.assertEqual(hr["zones"][1]["bpm_high"], 130)
        for a, b in zip(hr["zones"], hr["zones"][1:]):
            self.assertEqual(b["bpm_low"], a["bpm_high"] + 1)

    def test_none_without_inputs(self):
        self.assertIsNone(zones.hr_zones())


class SummaryTest(unittest.TestCase):
    def test_w_per_kg_and_markdown(self):
        s = zones.summary(ftp=295, lthr=168, weight=78)
        self.assertEqual(s["w_per_kg"], 3.78)
        md = zones.to_markdown(s)
        self.assertIn("FTP 295 W (3.78 W/kg)", md)
        self.assertIn("| SS | Sweet spot | 84–97 % | 248–286 W |", md)
        self.assertIn("LTHR 168 bpm", md)


if __name__ == "__main__":
    unittest.main()
