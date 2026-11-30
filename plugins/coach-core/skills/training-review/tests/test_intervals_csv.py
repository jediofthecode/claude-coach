import csv
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "intervals_csv.py"
FIXTURE = ROOT / "tests" / "fixtures" / "intervals_activities_sample.csv"


def run(*args, path=FIXTURE):
    out = subprocess.run([sys.executable, "-I", str(SCRIPT), str(path), *args],
                         capture_output=True, text=True, check=True)
    return out.stdout


def write_mixed(weeks_spec, start=date(2027, 1, 4)):
    """weeks_spec: list of (ride_load, run_minutes); one ride + one run per week."""
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.writer(f)
    w.writerow(["id", "Type", "Date", "Moving Time", "Name", "Load"])
    for i, (load, run_min) in enumerate(weeks_spec):
        d = start + timedelta(weeks=i)
        w.writerow([f"r{i}", "Ride", f"{d.isoformat()}T10:00:00", 3600, "Ride", load])
        if run_min:
            w.writerow([f"n{i}", "Run", f"{(d + timedelta(days=2)).isoformat()}T07:00:00",
                        run_min * 60, "Run", run_min])
    f.close()
    return f.name


def write_weeks(weekly_loads, start=date(2027, 1, 4)):
    """One ride per week (on Monday) with the given load; returns a temp CSV path."""
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.writer(f)
    w.writerow(["id", "Type", "Date", "Moving Time", "Name", "Load", "FTP"])
    for i, load in enumerate(weekly_loads):
        d = start + timedelta(weeks=i)
        w.writerow([i, "Ride", f"{d.isoformat()}T10:00:00", 3600, f"Ride {i}", load, 300])
    f.close()
    return f.name


class IntervalsCsvTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(run("--weeks", "2", "--format", "json"))

    def test_weeks_and_partial(self):
        weeks = self.data["weeks"]
        self.assertEqual([w["week_start"] for w in weeks], ["2027-01-04", "2027-01-11"])
        self.assertTrue(weeks[0]["complete"])
        self.assertFalse(weeks[1]["complete"])

    def test_sport_split_and_totals(self):
        w = self.data["weeks"][0]
        self.assertEqual(w["by_sport"]["cycling"]["sessions"], 3)
        self.assertEqual(w["by_sport"]["running"]["sessions"], 1)
        self.assertEqual(w["by_sport"]["other"]["sessions"], 1)
        self.assertEqual(w["total_load"], 65 + 9 + 72 + 45 + 190)

    def test_units_and_parsing(self):
        acts = {a["name"]: a for a in self.data["weeks"][0]["activities"]}
        self.assertEqual(acts["Z2 with tempo"]["intensity_factor"], 0.667)  # percent -> IF
        self.assertEqual(acts["Z2 with tempo"]["distance_km"], 40.0)
        self.assertEqual(acts["Z2 with tempo"]["duration_min"], 90)
        self.assertTrue(acts["Sweet spot 3x12"]["indoor"])
        self.assertIn('Long "Z2" ride 🚴', acts)

    def test_unknown_columns_reported(self):
        self.assertIn("Elevation Gain", self.data["columns"]["ignored"])

    def test_platform_ftp(self):
        self.assertEqual(self.data["platform_ftp_setting"], 300)

    def test_markdown_renders(self):
        md = run("--weeks", "2")
        self.assertIn("| Week of | Type | Load |", md)
        self.assertIn("(partial)", md)



class BlockDetectionTest(unittest.TestCase):
    def summary(self, loads, *args):
        until = (date(2027, 1, 4) + timedelta(weeks=len(loads) - 1, days=6)).isoformat()
        return json.loads(run("--weeks", str(len(loads)), "--until", until, "--format", "json", *args,
                              path=write_weeks(loads)))

    def test_recovery_week_detected(self):
        s = self.summary([500, 540, 580, 320, 520, 560, 600])
        kinds = [w["kind"] for w in s["weeks"]]
        self.assertEqual(kinds, ["load", "load", "load", "recovery", "load", "load", "load"])

    def test_block_position_and_recovery_due(self):
        s = self.summary([500, 540, 580, 320, 520, 560, 600])
        self.assertEqual(s["block"]["last_recovery_week"], "2027-01-25")
        self.assertEqual(s["block"]["load_weeks_since_recovery"], 3)
        self.assertTrue(s["block"]["recovery_due"])

    def test_recovery_not_due_mid_block(self):
        s = self.summary([500, 540, 580, 320, 520, 560])
        self.assertEqual(s["block"]["load_weeks_since_recovery"], 2)
        self.assertFalse(s["block"]["recovery_due"])

    def test_custom_block_pattern(self):
        s = self.summary([500, 540, 580, 320, 520, 560, 600], "--block-pattern", "4+1")
        self.assertFalse(s["block"]["recovery_due"])

    def test_compares_load_weeks_only_and_flags_spikes(self):
        s = self.summary([500, 540, 580, 320, 520, 600, 610])
        pcts = [w["vs_previous_load_week_pct"] for w in s["weeks"]]
        # recovery week skipped: 520 is compared with 580, not with 320
        self.assertEqual(pcts, [None, 8, 7, None, -10, 15, 2])
        self.assertEqual(s["load_spikes"], ["2027-02-08"])
        self.assertEqual(s["load_trend"]["change_pct"], 2)

    def test_no_recovery_week_in_window(self):
        s = self.summary([500, 520, 540, 560])
        self.assertIsNone(s["block"]["last_recovery_week"])
        self.assertIn("widen", s["block"]["note"])

    def test_too_few_weeks_to_classify(self):
        s = self.summary([500, 300])
        self.assertEqual([w["kind"] for w in s["weeks"]], [None, None])
        self.assertIsNone(s["block"])



class RunningRampTest(unittest.TestCase):
    def summary(self, spec, *args):
        until = (date(2027, 1, 4) + timedelta(weeks=len(spec) - 1, days=6)).isoformat()
        return json.loads(run("--weeks", str(len(spec)), "--until", until, "--format", "json", *args,
                              path=write_mixed(spec)))

    def test_flags_running_increase_over_10_pct(self):
        s = self.summary([(500, 60), (520, 66), (540, 80), (300, 30), (520, 70)])
        pcts = [w["running_vs_previous_pct"] for w in s["weeks"]]
        # 66 vs 60 = +10% (ok), 80 vs 66 = +21% (spike), recovery skipped, 70 vs 80 = -12%
        self.assertEqual(pcts, [None, 10, 21, None, -12])
        self.assertEqual(s["running_spikes"], ["2027-01-18"])

    def test_athlete_override_raises_limit(self):
        s = self.summary([(500, 60), (520, 66), (540, 80)], "--running-limit", "25")
        self.assertEqual(s["running_spikes"], [])
        self.assertEqual(s["running_limit_pct"], 25)

    def test_no_running_no_flags(self):
        s = self.summary([(500, 0), (520, 0), (540, 0)])
        self.assertEqual(s["running_spikes"], [])


if __name__ == "__main__":
    unittest.main()
