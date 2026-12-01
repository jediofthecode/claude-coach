import gzip
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import activity_store as st  # noqa: E402
import coach_workspace as ws  # noqa: E402
import fit_activity as fit  # noqa: E402
import fit_builder as fb  # noqa: E402

CSV_FIX = ROOT / "tests" / "fixtures" / "intervals_activities_sample.csv"
SCRIPT = ROOT / "scripts" / "activity_store.py"
WORKOUT_EXPORT = ROOT.parent / "workout-export"


class DecodeTest(unittest.TestCase):
    def one(self, data):
        info = fit.summaries(data)
        self.assertEqual(len(info["sessions"]), 1)
        return info, info["sessions"][0]

    def test_session_summary(self):
        info, s = self.one(fb.activity())
        self.assertEqual((info["file_type"], info["serial"]), (4, 3412345678))
        self.assertEqual(s["type"], "Ride")
        self.assertEqual(s["start_utc"], "2027-01-04T11:01:00+00:00")
        self.assertEqual(s["start_local"], "2027-01-04T12:01:00")  # from the activity's local_timestamp
        self.assertFalse(s["local_time_guessed"])
        self.assertEqual((s["total_timer_time"], s["total_distance"]), (5400, 40000))
        self.assertEqual((s["avg_heart_rate"], s["avg_power"], s["normalized_power"]), (135, 180, 200))
        self.assertAlmostEqual(s["training_stress_score"], 66.7)
        self.assertAlmostEqual(s["intensity_factor"], 0.667)

    def test_big_endian_matches_little_endian(self):
        self.assertEqual(fit.summaries(fb.activity(little=False)), fit.summaries(fb.activity()))

    def test_invalid_values_are_none(self):
        _, s = self.one(fb.activity(avg_power=None, np=None, tss=None, intensity=None, distance_m=None))
        for k in ("avg_power", "normalized_power", "training_stress_score", "intensity_factor",
                  "total_distance"):
            self.assertIsNone(s[k], k)

    def test_sub_sports(self):
        self.assertEqual(self.one(fb.activity(sub_sport=58))[1]["type"], "VirtualRide")
        self.assertEqual(self.one(fb.activity(sport=1, sub_sport=1))[1]["type"], "VirtualRun")
        self.assertEqual(self.one(fb.activity(sport=1, sub_sport=3))[1]["type"], "TrailRun")
        self.assertEqual(self.one(fb.activity(sport=99))[1]["type"], "Workout")

    def test_no_local_timestamp_uses_computer_zone(self):
        _, s = self.one(fb.activity(with_activity_msg=False))
        self.assertTrue(s["local_time_guessed"])

    def test_implausible_local_timestamp_is_ignored(self):
        """Zwift writes local_timestamp = 0; that must not turn into a 1989 start."""
        _, s = self.one(fb.activity(local_timestamp=0))
        self.assertTrue(s["local_time_guessed"])
        self.assertTrue(s["start_local"].startswith("2027-01-0"))

    def test_np_from_power_records_when_device_has_none(self):
        # 30 s blocks alternating 100/300 W: NP must sit well above the 200 W average
        watts = ([100] * 30 + [300] * 30) * 20
        _, s = self.one(fb.activity(np=None, record_watts=watts))
        self.assertTrue(s["np_computed"])
        rolled = [sum(watts[i - 29:i + 1]) / 30 for i in range(29, len(watts))]
        self.assertEqual(s["normalized_power"], round((sum(x ** 4 for x in rolled) / len(rolled)) ** 0.25))
        self.assertGreater(s["normalized_power"], 220)
        _, s = self.one(fb.activity(np=None, record_watts=[250] * 600))
        self.assertEqual(s["normalized_power"], 250)

    def test_np_window_when_session_timestamp_is_its_start(self):
        """Seen in a Garmin Connect export: session timestamp == start_time."""
        _, s = self.one(fb.activity(np=None, record_watts=[250] * 600, timer_s=600, session_ts_at_start=True))
        self.assertEqual(s["normalized_power"], 250)

    def test_device_np_is_kept_and_short_streams_give_none(self):
        _, s = self.one(fb.activity(np=200, record_watts=[250] * 600))
        self.assertEqual((s["normalized_power"], s["np_computed"]), (200, False))
        _, s = self.one(fb.activity(np=None))  # only 40 s of records
        self.assertIsNone(s["normalized_power"])
        self.assertEqual(fit.normalized_power([(t * 5, 200) for t in range(200)]), None)  # 5 s recording

    def test_streams_per_second(self):
        watts = [200] * 30 + [300] * 30
        data = fb.activity(record_watts=watts)
        out = fit.streams(data)
        self.assertEqual(out["time"], list(range(60)))
        self.assertEqual(out["watts"], watts)
        self.assertEqual(out["heartrate"], [130] * 60)
        self.assertNotIn("velocity", out)  # not recorded
        self.assertEqual((out["type"], out["start_local"]), ("Ride", "2027-01-04T12:01:00"))
        with self.assertRaises(fit.FitError):
            fit.streams(data, session=3)

    def test_streams_cli(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.fit"
            f.write_bytes(fb.activity(record_watts=[250] * 90))
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "fit_activity.py"), str(f), "--streams"],
                               capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r.stdout)["watts"], [250] * 90)

    def test_corrupt_and_truncated(self):
        data = bytearray(fb.activity())
        data[40] ^= 0xFF
        with self.assertRaises(fit.FitError):
            fit.decode(bytes(data))
        with self.assertRaises(fit.FitError):
            fit.decode(fb.activity()[:-10])
        with self.assertRaises(fit.FitError):
            fit.decode(b"not a fit file at all")

    def test_chained_files(self):
        a = fb.activity()
        b = fb.activity(start_utc="2027-01-05T08:00:00", sport=1, serial=1)
        self.assertEqual(len(fit.summaries(a + b)["sessions"]), 2)

    def test_reads_workout_file_from_workout_export(self):
        """A FIT written by the repo's own encoder decodes cleanly (and isn't an activity)."""
        sys.path.insert(0, str(WORKOUT_EXPORT / "scripts"))
        import workout_export as we
        w = json.loads((WORKOUT_EXPORT / "tests" / "fixtures" / "z2_6x10.json").read_text())
        info = fit.summaries(we.to_fit(w, ftp=300, created=1_800_000_000))
        self.assertEqual((info["file_type"], info["sessions"]), (5, []))


class StoreBase(unittest.TestCase):
    def setUp(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.root, self.cache, self.inbox = tmp / "coach", tmp / "cache", tmp / "inbox"
        self.inbox.mkdir()
        ws.init(self.root)

    def write(self, name, data):
        p = self.inbox / name
        p.write_bytes(data)
        return p

    def import_fit(self, path):
        recs, why = st.from_fit(path)
        self.assertIsNone(why)
        return st.store_records(self.root, recs, path.name)

    def import_csv(self):
        recs, _, _ = st.from_csv(str(CSV_FIX))
        st.store_records(self.root, recs, CSV_FIX.name)

    def rows(self, **kw):
        return st.query(st.open_index(self.root, self.cache), **kw)


class FitStoreTest(StoreBase):
    def test_import_keeps_original_and_is_idempotent(self):
        p = self.write("ride.fit", fb.activity(start_utc="2027-02-01T08:00:00"))
        self.assertEqual(self.import_fit(p), {"added": 1, "updated": 0, "unchanged": 0})
        self.assertEqual(self.import_fit(p), {"added": 0, "updated": 0, "unchanged": 1})
        rec_path = next((self.root / "activities").rglob("*.json"))
        rec = json.loads(rec_path.read_text())
        self.assertEqual((rec["source"], rec["sport"], rec["start"]), ("fit", "cycling", "2027-02-01T09:00:00"))
        self.assertEqual((rec["duration_s"], rec["load"], rec["extra"]["load_basis"]),
                         (5400, 66.7, "device (device FTP 300)"))
        orig = self.root / "activities" / rec["original"]
        self.assertEqual(orig, rec_path.with_suffix(".fit"))
        self.assertEqual(orig.read_bytes(), p.read_bytes())

    def test_source_id_stable_across_file_names(self):
        a = st.from_fit(self.write("a.fit", fb.activity()))[0][0]["source_id"]
        b = st.from_fit(self.write("renamed.fit", fb.activity()))[0][0]["source_id"]
        c = st.from_fit(self.write("watch.fit", fb.activity(serial=99)))[0][0]["source_id"]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_gzipped(self):
        p = self.write("ride.fit.gz", gzip.compress(fb.activity()))
        self.import_fit(p)
        self.assertTrue(list((self.root / "activities").rglob("*.fit.gz")))

    def test_load_computed_from_np_when_device_has_none(self):
        recs, _ = st.from_fit(self.write("r.fit", fb.activity(tss=None, intensity=None, np=240, ftp=300,
                                                             timer_s=3600)))
        self.assertEqual((recs[0]["load"], recs[0]["intensity_factor"]), (64.0, 0.8))
        self.assertTrue(recs[0]["extra"]["load_basis"].startswith("computed"))
        recs, _ = st.from_fit(self.write("r2.fit", fb.activity(tss=None, intensity=None, np=None)))
        self.assertIsNone(recs[0]["load"])
        self.assertNotIn("load_basis", recs[0]["extra"])

    def test_zwift_style_file_uses_athlete_ftp(self):
        """No TSS, IF, NP or FTP in the session (as Zwift writes it): NP from records, load from --ftp."""
        f = self.write("z.fit", fb.activity(tss=None, intensity=None, np=None, ftp=None, timer_s=3600,
                                            local_timestamp=0, record_watts=[240] * 3600))
        self.assertIsNone(st.from_fit(f)[0][0]["load"])
        rec = st.from_fit(f, ftp=300)[0][0]
        self.assertEqual((rec["norm_power"], rec["load"], rec["intensity_factor"], rec["ftp_setting"]),
                         (240, 64.0, 0.8, 300))
        self.assertIn("NP from power records", rec["extra"]["load_basis"])
        self.assertIn("athlete FTP", rec["extra"]["load_basis"])
        self.assertTrue(rec["extra"]["local_time_guessed"])

    def test_athlete_ftp_beats_device_tss(self):
        """Watch set to FTP 288, athlete's working FTP 308: load follows 308, device TSS kept."""
        f = self.write("g.fit", fb.activity(timer_s=3600, np=231, ftp=288, tss=64.3, intensity=0.802))
        rec = st.from_fit(f, ftp=308)[0][0]
        self.assertEqual((rec["load"], rec["intensity_factor"], rec["ftp_setting"]), (56.2, 0.75, 308))
        self.assertEqual((rec["extra"]["device_tss"], rec["extra"]["device_ftp"]), (64.3, 288))
        self.assertEqual(rec["extra"]["load_basis"], "computed: NP, timer time, athlete FTP 308")
        self.assertEqual([(dev, mine) for _, dev, mine in st.ftp_mismatches([rec], 308)], [(288, 308)])
        self.assertEqual(st.ftp_mismatches([rec], 290), [])  # within 2%

    def test_indoor_ftp_for_indoor_rides(self):
        indoor = self.write("i.fit", fb.activity(sub_sport=58, timer_s=3600, np=240, tss=None, ftp=None))
        outdoor = self.write("o.fit", fb.activity(timer_s=3600, np=240, tss=None, ftp=None, serial=2))
        rec = st.from_fit(indoor, ftp=320, ftp_indoor=300)[0][0]
        self.assertEqual((rec["load"], rec["ftp_setting"]), (64.0, 300))
        self.assertIn("athlete indoor FTP 300", rec["extra"]["load_basis"])
        self.assertEqual(st.from_fit(outdoor, ftp=320, ftp_indoor=300)[0][0]["ftp_setting"], 320)
        self.assertEqual(st.from_fit(indoor, ftp=320)[0][0]["ftp_setting"], 320)  # no indoor FTP: general

    def test_cycling_ftp_not_applied_to_runs(self):
        run = self.write("r.fit", fb.activity(sport=1, timer_s=3600, np=250, tss=70, ftp=260))
        rec = st.from_fit(run, ftp=308)[0][0]
        self.assertEqual((rec["load"], rec["ftp_setting"]), (70, 260))

    def test_multisport_one_record_per_session_sharing_the_original(self):
        legs = [dict(start_utc="2027-03-01T08:00:00", sport=2, sub_sport=0, timer_s=3600, distance_m=30000,
                     avg_hr=140, avg_power=200, np=210, tss=50, intensity=0.7, ftp=300),
                dict(start_utc="2027-03-01T09:02:00", sport=1, sub_sport=0, timer_s=1800, distance_m=6000,
                     avg_hr=155, avg_power=None, np=None, tss=None, intensity=None, ftp=None)]
        self.assertEqual(self.import_fit(self.write("brick.fit", fb.activity(sessions=legs)))["added"], 2)
        recs = [json.loads(p.read_text()) for p in (self.root / "activities").rglob("*.json")]
        self.assertEqual(sorted(r["sport"] for r in recs), ["cycling", "running"])
        self.assertEqual(len({r["original"] for r in recs}), 1)
        self.assertEqual(len(list((self.root / "activities").rglob("*.fit"))), 1)

    def test_non_activity_is_skipped(self):
        recs, why = st.from_fit(self.write("w.fit", fb.activity(file_type=5)))
        self.assertEqual(recs, [])
        self.assertIn("not an activity", why)
        self.assertIn("FIT", st.from_fit(self.write("bad.fit", b"garbage" * 5))[1])


class DuplicateTest(StoreBase):
    """Ride 1001 in the CSV fixture starts 2027-01-04 12:00 local; the .fit at 12:01 local is the same ride."""

    def test_fit_matching_csv_counts_once(self):
        self.import_csv()
        self.import_fit(self.write("ride.fit", fb.activity()))
        rows = self.rows()
        self.assertEqual(len(rows), 6)
        self.assertEqual(next(r for r in rows if r["start"].startswith("2027-01-04"))["source"], "intervals.icu")
        all_rows = self.rows(include_duplicates=True)
        self.assertEqual(len(all_rows), 7)
        self.assertEqual(next(r for r in all_rows if r["source"] == "fit")["duplicate_of"], "intervals.icu:1001")

    def test_order_independent(self):
        self.import_fit(self.write("ride.fit", fb.activity()))
        self.assertEqual(len(self.rows()), 1)
        self.import_csv()
        rows = self.rows()
        self.assertEqual((len(rows), sum(r["source"] == "fit" for r in rows)), (6, 0))

    def test_outside_window_or_other_sport_is_not_a_duplicate(self):
        self.import_csv()
        self.import_fit(self.write("later.fit", fb.activity(start_utc="2027-01-04T11:03:00")))
        self.import_fit(self.write("run.fit", fb.activity(start_utc="2027-01-04T11:00:30", sport=1, serial=7)))
        self.assertEqual(len(self.rows()), 8)

    def test_two_devices_on_one_ride(self):
        self.import_fit(self.write("watch.fit", fb.activity(serial=1, avg_power=None, np=None, tss=None,
                                                           intensity=None)))
        self.import_fit(self.write("headunit.fit", fb.activity(start_utc="2027-01-04T11:01:40", serial=2)))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["avg_power"], 180)  # the recording with power counts

    def test_csv_export_skips_duplicates(self):
        self.import_csv()
        self.import_fit(self.write("ride.fit", fb.activity()))
        out = st.to_csv(self.rows())
        self.assertEqual(len(out.splitlines()), 1 + 6)


class FitCliTest(unittest.TestCase):
    def test_import_folder(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        env = {**os.environ, "CLAUDE_COACH_HOME": str(tmp / "coach"), "XDG_CACHE_HOME": str(tmp / "cache"),
               "HOME": str(tmp)}
        ws.init(tmp / "coach")
        data = tmp / "coach" / "data"
        (data / "ride.fit").write_bytes(fb.activity())
        (data / "run.fit").write_bytes(fb.activity(start_utc="2027-01-07T06:30:30", sport=1, serial=5))
        (data / "workout.fit").write_bytes(fb.activity(file_type=5))
        run = lambda *a: subprocess.run([sys.executable, "-I", str(SCRIPT), *a],  # noqa: E731
                                        capture_output=True, text=True, env=env)
        self.assertEqual(run("import-csv", str(CSV_FIX)).returncode, 0)
        r = run("import-fit", str(data))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 added", r.stdout)
        self.assertIn("skipped workout.fit", r.stdout)
        self.assertIn("2 match an activity already stored", r.stdout)
        self.assertEqual(len(run("list").stdout.splitlines()), 6)
        self.assertIn("[duplicate of intervals.icu:1004]", run("list", "--all").stdout)
        self.assertNotEqual(run("import-fit", str(tmp / "empty-nowhere")).returncode, 0)


if __name__ == "__main__":
    unittest.main()
