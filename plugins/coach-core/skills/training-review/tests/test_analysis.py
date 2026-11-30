import json
import math
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import compliance as cp  # noqa: E402
import wellness_trends as wt  # noqa: E402

PLAN = """# Plan 2026-W49 (30 Nov–6 Dec 2026)

| Day | Indoor workout (+ file) | Outdoor workout | Coach notes |
|---|---|---|---|

## Sessions
```json
[
  {"date": "2026-12-01", "sport": "cycling", "family": "sweet_spot", "step": 4, "priority": "key",
   "minutes": 90, "main_set": "3x15 @ 88-93% FTP"},
  {"date": "2026-12-02", "sport": "running", "family": "easy", "priority": "supporting", "minutes": 40},
  {"date": "2026-12-03", "sport": "cycling", "family": "endurance", "priority": "supporting", "minutes": 60},
  {"date": "2026-12-05", "sport": "cycling", "family": "endurance", "priority": "key", "minutes": 180},
  {"date": "2026-12-06", "sport": "strength", "family": "gym", "priority": "optional", "minutes": 45}
]
```
"""


def act(day, sport, minutes, load=50, name="x", sid=None):
    return {"start": f"{day}T12:00:00", "sport": sport, "duration_s": minutes * 60, "load": load,
            "name": name, "source": "intervals.icu", "source_id": sid or f"{day}-{sport}-{minutes}"}


class ComplianceTest(unittest.TestCase):
    def test_parse_sessions_block(self):
        s = cp.sessions_from_plan(PLAN)
        self.assertEqual(len(s), 5)
        self.assertEqual(s[0]["main_set"], "3x15 @ 88-93% FTP")
        with self.assertRaises(cp.ComplianceError):
            cp.sessions_from_plan("# Plan\nno sessions")
        with self.assertRaises(cp.ComplianceError):
            cp.sessions_from_plan("## Sessions\n```json\n[not json\n```")

    def test_done_moved_missed_extra(self):
        acts = [act("2026-12-01", "cycling", 88, 80, "SS 3x15"),   # done
                act("2026-12-02", "running", 42, 35),               # done
                act("2026-12-06", "cycling", 170, 160, "Long"),     # key long ride moved Sat -> Sun
                act("2026-12-04", "other", 50, 10, "Gym"),          # strength moved Sun -> Fri
                act("2026-12-04", "running", 30, 25, "Bonus")]      # extra
        r = cp.compare(cp.sessions_from_plan(PLAN), acts)
        st = {(x["date"], x["sport"]): x["status"] for x in r["sessions"]}
        self.assertEqual(st, {("2026-12-01", "cycling"): "done", ("2026-12-02", "running"): "done",
                              ("2026-12-03", "cycling"): "missed", ("2026-12-05", "cycling"): "moved",
                              ("2026-12-06", "other"): "moved"})
        long_ride = next(x for x in r["sessions"] if x["date"] == "2026-12-05")
        self.assertEqual((long_ride["done_date"], long_ride["actual_min"], long_ride["duration_pct"]),
                         ("2026-12-06", 170, 94))
        s = r["summary"]
        self.assertEqual((s["done"], s["moved"], s["missed"], s["key_missed"], s["extra_sessions"]), (2, 2, 1, 0, 1))
        self.assertEqual(s["planned_min"], 415)
        self.assertEqual(s["time_compliance_pct"], round(100 * (88 + 42 + 170 + 50) / 415))
        self.assertEqual(s["actual_load"], 80 + 35 + 160 + 10 + 25)

    def test_key_sessions_claim_activities_first(self):
        """One long ride on Sunday: it counts for the key Saturday ride, not the Thursday endurance."""
        r = cp.compare(cp.sessions_from_plan(PLAN), [act("2026-12-06", "cycling", 175)])
        st = {x["date"]: x["status"] for x in r["sessions"] if x["sport"] == "cycling"}
        # the Saturday key ride is a day away; Tuesday's key session is five days away
        self.assertEqual(st, {"2026-12-01": "missed", "2026-12-03": "missed", "2026-12-05": "moved"})

    def test_same_day_beats_priority(self):
        """A Thursday ride is Thursday's session, even if a key session elsewhere was missed."""
        r = cp.compare(cp.sessions_from_plan(PLAN), [act("2026-12-03", "cycling", 60)])
        st = {x["date"]: x["status"] for x in r["sessions"] if x["sport"] == "cycling"}
        self.assertEqual(st["2026-12-03"], "done")

    def test_week_bounds_and_markdown(self):
        self.assertEqual(cp.week_bounds("2026-W49"), ("2026-11-30", "2026-12-06"))
        md = cp.to_markdown(cp.compare(cp.sessions_from_plan(PLAN), [act("2026-12-01", "cycling", 90)]))
        self.assertIn("1 done", md)
        self.assertIn("| 2026-12-05 | cycling |", md)

    def test_cli(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "plan.md").write_text(PLAN)
        (d / "acts.json").write_text(json.dumps([act("2026-12-01", "cycling", 90)]))
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "compliance.py"), "--plan",
                            str(d / "plan.md"), "--activities", str(d / "acts.json"), "--format", "json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["summary"]["done"], 1)


def series(until: date, days: int, hrv, rhr, sleep=7.5):
    """Wellness rows ending at `until`; hrv/rhr are callables of the day index (0 = oldest)."""
    rows = []
    for i in range(days):
        d = until - timedelta(days=days - 1 - i)
        rows.append({"date": str(d), "hrv_rmssd": hrv(i), "resting_hr": rhr(i), "sleep_h": sleep})
    return rows


UNTIL = date(2026, 11, 30)
WOBBLE = [0, 2, -2, 1, -1, 3, -3]  # day-to-day variation so the baseline has a spread


class WellnessTrendsTest(unittest.TestCase):
    def test_normal_week(self):
        rows = series(UNTIL, 67, lambda i: 50 + WOBBLE[i % 7], lambda i: 50 + WOBBLE[i % 7] / 2)
        t = wt.trends(rows, UNTIL)
        self.assertEqual((t["hrv"]["status"], t["resting_hr"]["status"]), ("normal", "normal"))
        self.assertEqual(t["flags"], [])
        self.assertAlmostEqual(t["hrv"]["baseline_mean_ms"], 50, delta=1)

    def test_suppressed_hrv_and_raised_rhr_flagged_together(self):
        rows = series(UNTIL, 67, lambda i: (50 + WOBBLE[i % 7]) if i < 60 else 38,
                      lambda i: (50 + WOBBLE[i % 7] / 2) if i < 60 else 56)
        t = wt.trends(rows, UNTIL)
        self.assertEqual((t["hrv"]["status"], t["resting_hr"]["status"]), ("worse than normal", "worse than normal"))
        self.assertEqual(t["hrv"]["longest_run_outside_1sd"], 7)
        self.assertTrue(any("HRV down and resting HR up" in f for f in t["flags"]))
        self.assertTrue(any("coaching-safety" in f for f in t["flags"]))

    def test_hrv_uses_log_scale(self):
        rows = series(UNTIL, 67, lambda i: 50 + WOBBLE[i % 7], lambda i: 50)
        base = [math.log(r["hrv_rmssd"]) for r in rows[:60]]
        t = wt.trends(rows, UNTIL)
        self.assertAlmostEqual(t["hrv"]["baseline_mean"], sum(base) / 60, places=3)

    def test_single_bad_day_is_not_flagged(self):
        rows = series(UNTIL, 67, lambda i: 30 if i == 63 else 50 + WOBBLE[i % 7], lambda i: 50 + WOBBLE[i % 7] / 2)
        t = wt.trends(rows, UNTIL)
        self.assertLess(t["hrv"]["longest_run_outside_1sd"], 3)
        self.assertFalse(any("days in a row" in f for f in t["flags"]))

    def test_small_rhr_rise_needs_2_bpm(self):
        rows = series(UNTIL, 67, lambda i: 50 + WOBBLE[i % 7], lambda i: 50 if i < 60 else 51.5)
        rows = [{**r, "resting_hr": r["resting_hr"] + (0.2 if j % 2 else -0.2)} for j, r in enumerate(rows)]
        self.assertEqual(wt.trends(rows, UNTIL)["resting_hr"]["status"], "normal")

    def test_insufficient_data_and_missing_days(self):
        t = wt.trends(series(UNTIL, 10, lambda i: 50, lambda i: 50), UNTIL)
        self.assertEqual(t["hrv"]["status"], "insufficient data")
        rows = series(UNTIL, 67, lambda i: 50 + WOBBLE[i % 7], lambda i: 50 + WOBBLE[i % 7] / 2)
        for r in rows[-7:-3]:
            r["hrv_rmssd"] = None  # watch not worn 4 days
        self.assertEqual(wt.trends(rows, UNTIL)["hrv"]["status"], "insufficient data")

    def test_sleep(self):
        rows = series(UNTIL, 67, lambda i: 50 + WOBBLE[i % 7], lambda i: 50 + WOBBLE[i % 7] / 2)
        for r in rows[-3:]:
            r["sleep_h"] = 5.5
        t = wt.trends(rows, UNTIL)
        self.assertEqual(t["sleep"]["nights_under_6h"], 3)
        self.assertTrue(any("under 6 h" in f for f in t["flags"]))
        self.assertIn("Sleep:", wt.to_markdown(t))


if __name__ == "__main__":
    unittest.main()
