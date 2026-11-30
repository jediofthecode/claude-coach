import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import fit_reps  # noqa: E402
import climb_time  # noqa: E402


class FitRepsTest(unittest.TestCase):
    def test_sweet_spot_on_short_climb(self):
        # 3x12' SS on a climb taking 8.5' -> 4x8.5' (real example)
        r = fit_reps.fit("sweet_spot", 3, 12, 5, 8.5, return_min=6)
        self.assertEqual((r["status"], r["reps"], r["rep_min"]), ("adapted", 4, 8.5))
        self.assertEqual(r["time_in_zone_change_pct"], -6)
        self.assertEqual(r["rest_min"], 6)  # descent is longer than planned rest

    def test_never_adds_time_in_zone(self):
        for fam, reps, rep, seg in [("threshold", 2, 20, 8.5), ("sweet_spot", 2, 20, 9),
                                    ("sweet_spot", 3, 15, 11), ("threshold", 4, 10, 9.5)]:
            r = fit_reps.fit(fam, reps, rep, 5, seg)
            self.assertLessEqual(r["time_in_zone_min"], reps * rep, (fam, reps, rep, seg))
            self.assertLessEqual(r["rep_min"], seg)

    def test_threshold_split_exactly(self):
        r = fit_reps.fit("threshold", 2, 20, 5, 8.5)
        self.assertEqual((r["reps"], r["rep_min"], r["time_in_zone_change_pct"]), (5, 8.0, 0))

    def test_stays_within_tolerance(self):
        r = fit_reps.fit("sweet_spot", 3, 20, 5, 13)
        self.assertGreaterEqual(r["time_in_zone_min"], 60 * (1 - fit_reps.TIZ_TOLERANCE))

    def test_unchanged_when_reps_fit(self):
        r = fit_reps.fit("vo2max", 5, 4, 4, 8.5)
        self.assertEqual((r["status"], r["reps"], r["rep_min"]), ("unchanged", 5, 4))

    def test_not_feasible_below_family_minimum(self):
        r = fit_reps.fit("tempo", 2, 20, 5, 8.5)
        self.assertEqual(r["status"], "not_feasible")
        self.assertIn("indoors", r["note"])

    def test_budget_cuts_reps(self):
        r = fit_reps.fit("sweet_spot", 3, 15, 5, 8.5, return_min=6, budget_min=50)
        self.assertEqual(r["status"], "shortened")
        self.assertLessEqual(r["main_set_min"], 50)

    def test_running_hill_repeats_on_short_hill(self):
        # 8x2' hill repeats on a hill that takes 1.5' -> more, shorter reps, jog back down
        r = fit_reps.fit("run_hill_repeats", 8, 2, 2, 1.5, return_min=2.5)
        self.assertEqual(r["status"], "adapted")
        self.assertLessEqual(r["rep_min"], 1.5)
        self.assertLessEqual(r["time_in_zone_min"], 16)
        self.assertGreaterEqual(r["time_in_zone_min"], 16 * 0.9)
        self.assertEqual(r["rest_min"], 2.5)

    def test_running_threshold_needs_long_enough_terrain(self):
        self.assertEqual(fit_reps.fit("run_threshold", 3, 10, 2, 4)["status"], "not_feasible")

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            fit_reps.fit("sprint", 3, 1, 1, 1)
        with self.assertRaises(ValueError):
            fit_reps.fit("tempo", 0, 10, 5, 12)


class ClimbTimeTest(unittest.TestCase):
    def test_more_power_is_faster(self):
        slow = climb_time.climb_minutes(3.0, 5, 78, 250)
        fast = climb_time.climb_minutes(3.0, 5, 78, 300)
        self.assertLess(fast, slow)

    def test_plausible_range(self):
        # 3 km at 5%, 78 kg rider at 270 W: roughly 9-11 minutes
        m = climb_time.climb_minutes(3.0, 5, 78, 270)
        self.assertTrue(9 <= m <= 11, m)

    def test_flat_speed_plausible(self):
        v = climb_time.speed_ms(200, 0, 87) * 3.6
        self.assertTrue(30 <= v <= 36, v)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            climb_time.climb_minutes(0, 5, 78, 250)


if __name__ == "__main__":
    unittest.main()
