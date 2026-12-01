import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import training_habits as th  # noqa: E402

SCRIPT = ROOT / "scripts" / "training_habits.py"
MON = date(2026, 11, 2)  # a Monday; 4 weeks of data run to Sunday 2026-11-29


def rec(day: date, minutes: int, sport="cycling", indoor=False, hour=12, **kw):
    t = {"cycling": "VirtualRide" if indoor else "Ride", "running": "Run"}.get(sport, "WeightTraining")
    r = {"start": datetime(day.year, day.month, day.day, hour).isoformat(), "type": t,
         "sport": sport, "indoor": indoor, "name": kw.pop("name", ""), "duration_s": minutes * 60}
    r.update(kw)
    return r


def typical_block(weeks=4):
    """Tue 60' indoor, Thu 45' run, Sat 180' outdoor with power, every week."""
    out = []
    for w in range(weeks):
        m = MON + timedelta(weeks=w)
        out += [rec(m + timedelta(1), 60, indoor=True, name="Zwift - Sweet spot", avg_power=230, avg_hr=150),
                rec(m + timedelta(3), 45, sport="running", avg_hr=145),
                rec(m + timedelta(5), 180, avg_power=190, norm_power=205, avg_hr=140)]
    return out


class WindowTest(unittest.TestCase):
    def test_ends_on_last_complete_sunday(self):
        self.assertEqual(th.window(date(2026, 12, 1), 4), (date(2026, 11, 2), date(2026, 11, 29)))

    def test_sunday_counts_as_complete(self):
        self.assertEqual(th.window(date(2026, 11, 29), 1), (date(2026, 11, 23), date(2026, 11, 29)))


class HabitsTest(unittest.TestCase):
    def test_regular_week(self):
        h = th.habits(typical_block(), until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["confidence"], "good")
        self.assertEqual(h["sessions"], 12)
        self.assertEqual(h["hours_per_week"], {"median": 4.8, "load_weeks": 4.8, "max": 4.8})
        sa = h["suggested_availability"]
        self.assertEqual(sa["hours_per_week"], 5.0)
        self.assertEqual(sa["days"], {"tue": {"max_minutes": 60, "indoor_only": True},
                                      "thu": {"max_minutes": 45},
                                      "sat": {"max_minutes": 180}})
        self.assertEqual(h["sport_split"], {"cycling": 85, "running": 15})
        self.assertEqual(h["suggested_equipment"]["cycling"],
                         {"equipment": ["power_meter", "smart_trainer", "hr_strap"], "platforms": ["zwift"]})
        self.assertEqual(h["suggested_equipment"]["running"]["equipment"], ["gps_watch"])

    def test_occasional_day_not_suggested(self):
        recs = typical_block() + [rec(MON + timedelta(6), 90)]  # one Sunday ride in 4 weeks
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertNotIn("sun", h["suggested_availability"]["days"])
        self.assertEqual(h["days"]["sun"]["weeks_trained"], 1)

    def test_day_cap_from_upper_quartile_not_one_long_day(self):
        # Saturdays 210-240', one 300' outlier: the cap stays at a regular long day
        mins = [210, 220, 240, 230, 300, 215, 235, 225]
        recs = [rec(MON + timedelta(weeks=w, days=5), m) for w, m in enumerate(mins)]
        h = th.habits(recs, until=date(2027, 1, 3), weeks=8)
        self.assertEqual(h["days"]["sat"]["longest_min"], 300)
        self.assertEqual(h["suggested_availability"]["days"]["sat"], {"max_minutes": 240})

    def test_double_day_counts_as_one_day(self):
        recs = [rec(MON + timedelta(weeks=w, days=2), 50) for w in range(4)]
        recs.append(rec(MON + timedelta(days=2), 20, hour=18))  # double day: 70'
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["days"]["wed"]["longest_min"], 70)
        self.assertEqual(h["suggested_availability"]["days"]["wed"], {"max_minutes": 60})

    def test_recovery_week_left_out_of_suggested_hours(self):
        hours = [10, 10, 12, 6, 11, 12, 6, 11]  # two recovery weeks at 6 h
        recs = [rec(MON + timedelta(weeks=w, days=5), h * 60) for w, h in enumerate(hours)]
        h = th.habits(recs, until=date(2027, 1, 3), weeks=8)
        self.assertEqual(h["hours_per_week"]["median"], 10.5)
        self.assertEqual(h["hours_per_week"]["load_weeks"], 11.0)
        self.assertEqual(h["suggested_availability"]["hours_per_week"], 11.0)

    def test_week_off_counts_as_zero_hours(self):
        recs = [r for r in typical_block() if not "2026-11-09" <= r["start"][:10] <= "2026-11-15"]  # week 2 off
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["weeks_with_training"], 3)
        self.assertEqual(h["hours_per_week"]["median"], 4.8)
        self.assertEqual(th.habits(recs[:3], date(2026, 12, 1), 4)["hours_per_week"]["median"], 0.0)

    def test_mixed_indoor_day_not_indoor_only(self):
        recs = typical_block()
        recs[0] = rec(MON + timedelta(1), 60, indoor=False)
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["suggested_availability"]["days"]["tue"], {"max_minutes": 60})

    def test_ignores_other_sports_duplicates_and_outside_window(self):
        recs = [rec(MON, 60, sport="other"), rec(MON - timedelta(days=1), 60),
                rec(date(2026, 11, 30), 60)]
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual((h["sessions"], h["confidence"]), (0, "none"))
        self.assertIn("ask the athlete", th.to_text(h))

    def test_low_confidence_with_little_data(self):
        h = th.habits(typical_block()[:6], until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["confidence"], "low")
        self.assertNotIn("sport_split", th.habits(typical_block()[2::3], date(2026, 12, 1), 4))

    def test_no_power_outdoors_no_power_meter(self):
        recs = [rec(MON + timedelta(weeks=w, days=5), 120, avg_hr=140) for w in range(4)]
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["suggested_equipment"]["cycling"]["equipment"], ["hr_strap"])


    def test_zwift_from_source_or_device_not_only_name(self):
        for extra in ({"source": "ZWIFT"}, {"device_name": "Zwift"}):
            recs = [rec(MON + timedelta(weeks=w, days=1), 60, indoor=True, name="Sweet spot", extra=extra)
                    for w in range(4)]
            h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
            self.assertEqual(h["suggested_equipment"]["cycling"]["platforms"], ["zwift"])
        recs = [rec(MON + timedelta(weeks=w, days=1), 60, indoor=True, extra={"source": "GARMIN_CONNECT"})
                for w in range(4)]
        self.assertEqual(th.habits(recs, date(2026, 12, 1), 4)["suggested_equipment"]["cycling"]["platforms"], [])

    def test_ftp_the_rides_were_scored_with(self):
        recs = [rec(MON + timedelta(weeks=w, days=5), 120, ftp_setting=f)
                for w, f in enumerate([288, 308, 308, 295])]
        recs.append(rec(MON + timedelta(days=3), 45, sport="running", ftp_setting=999))  # not cycling
        h = th.habits(recs, until=date(2026, 12, 1), weeks=4)
        self.assertEqual(h["ftp_on_rides"], {"latest_w": 295, "latest_on": "2026-11-28",
                                             "values_w": [288, 295, 308]})
        self.assertIn("295 W (latest, 2026-11-28); seen: 288, 295, 308 W", th.to_text(h))
        self.assertNotIn("ftp_on_rides", th.habits(typical_block(), date(2026, 12, 1), 4))


class CliTest(unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin,
                              capture_output=True, text=True, check=True).stdout

    def test_json_from_stdin_skips_duplicates(self):
        recs = typical_block()
        recs.append(dict(recs[0], duplicate_of="intervals.icu:1"))
        out = json.loads(self.run_cli("--json", "-", "--until", "2026-12-01", "--weeks", "4",
                                      "--format", "json", stdin=json.dumps(recs)))
        self.assertEqual(out["sessions"], 12)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "a.csv"
            rows = ["Date,Type,Moving Time,Name,Avg HR"]
            for w in range(4):
                day = MON + timedelta(weeks=w, days=5)
                rows.append(f"{day}T09:00:00,Ride,7200,Long,140")
            rows.append(f"{MON}T09:00:00,WeightTraining,3600,Gym,")
            p.write_text("\n".join(rows) + "\n")
            out = self.run_cli("--csv", str(p), "--until", "2026-12-01", "--weeks", "4")
        self.assertIn("Suggested availability: 2.0 h/week; sat 120'", out)
        self.assertIn("4 cycling/running sessions in 4 weeks; confidence good", out)


if __name__ == "__main__":
    unittest.main()
