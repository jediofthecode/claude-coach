import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import session_review as sr  # noqa: E402

FTP = 300


def ss_workout(reps=3, rep_s=600, rest_s=300, value=0.90):
    return {"name": "SS 3x10", "sport": "cycling", "steps": [
        {"type": "warmup", "duration_s": 600, "target": {"type": "power_pct", "from": 0.5, "to": 0.7}},
        {"type": "repeat", "count": reps, "steps": [
            {"type": "interval", "duration_s": rep_s, "target": {"type": "power_pct", "value": value}},
            {"type": "recovery", "duration_s": rest_s, "target": {"type": "power_pct", "value": 0.5}}]},
        {"type": "cooldown", "duration_s": 300, "target": {"type": "power_pct", "from": 0.6, "to": 0.4}}]}


def ride(blocks, hr=None):
    """blocks: [(seconds, watts)] -> streams with 1 s samples (HR 120 easy, 160 hard by default)."""
    watts = [w for s, w in blocks for _ in range(s)]
    out = {"time": list(range(len(watts))), "watts": watts}
    out["heartrate"] = hr if hr is not None else [160 if w >= 250 else 120 for w in watts]
    return out


class IndoorTest(unittest.TestCase):
    def test_timed_session_done_as_written(self):
        s = ride([(600, 180), (600, 270), (300, 150), (600, 270), (300, 150), (600, 270), (300, 150), (300, 140)])
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual([x["start"] for x in r["reps"]], ["10:00", "25:00", "40:00"])
        self.assertEqual({x["verdict"] for x in r["reps"]}, {"on_target"})
        self.assertEqual(r["reps"][0]["pct_ftp"], 90)
        self.assertEqual(r["reps"][1]["rest_before_s"], 300)
        self.assertEqual(r["sets"][0]["fade_pct"], 0.0)
        self.assertTrue(r["sets"][0]["progression_ready"])
        self.assertEqual(r["session"]["work_in_band_pct"], 100)
        self.assertEqual(r["flags"], [])
        self.assertIn("tss", r["session"])

    def test_fade_on_last_rep(self):
        s = ride([(600, 180), (600, 270), (300, 150), (600, 268), (300, 150), (600, 245), (300, 150), (300, 140)])
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual(r["reps"][2]["verdict"], "under")
        st = r["sets"][0]
        self.assertLess(st["fade_pct"], -3)
        self.assertFalse(st["progression_ready"])
        self.assertTrue(any("below the first" in f for f in r["flags"]))

    def test_rep_cut_short(self):
        s = ride([(600, 180), (600, 270), (300, 150), (360, 270), (240, 120), (300, 150),
                  (600, 270), (300, 150), (300, 140)])
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual(r["reps"][1]["verdict"], "cut_short")
        self.assertEqual([x["verdict"] for x in (r["reps"][0], r["reps"][2])], ["on_target", "on_target"])

    def test_session_stopped_before_last_rep(self):
        s = ride([(600, 180), (600, 270), (300, 150), (600, 270), (120, 150)])
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual(r["reps"][2]["verdict"], "not_done")
        self.assertTrue(any("recorded vs" in f for f in r["flags"]))

    def test_short_rest_flagged(self):
        s = ride([(600, 180), (600, 270), (120, 150), (600, 270), (300, 150), (600, 270), (300, 150), (300, 140)])
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual(r["reps"][1]["rest_before_s"], 120)
        self.assertTrue(any(f.startswith("rest before") for f in r["flags"]))


class OutdoorTest(unittest.TestCase):
    def test_lap_button_rests_are_found(self):
        """Longer warm-up to the climb, long descents between reps, noisy power, pauses."""
        import random
        rnd = random.Random(4)
        blocks = [(900, 170), (600, 270), (420, 90), (600, 272), (540, 80), (600, 266), (600, 150)]
        watts = [max(0, w + rnd.randint(-25, 25)) for s, w in blocks for _ in range(s)]
        time = list(range(len(watts)))
        del time[1700:1760], watts[1700:1760]  # a stop at a junction during the first descent
        s = {"time": time, "watts": watts}
        r = sr.review(ss_workout(), s, FTP)
        self.assertEqual([x["start"] for x in r["reps"]], ["15:00", "32:00", "51:00"])
        self.assertEqual({x["verdict"] for x in r["reps"]}, {"on_target"})
        self.assertNotIn("heartrate", s)
        self.assertNotIn("hr", r["reps"][0])


class ShortRepsTest(unittest.TestCase):
    def test_30_15s(self):
        w = {"name": "3x13 30/15", "sport": "cycling", "steps": [
            {"type": "warmup", "duration_s": 900, "target": {"type": "power_pct", "from": 0.5, "to": 0.75}}]}
        blocks = [(900, 190)]
        for st in range(3):
            w["steps"].append({"type": "repeat", "count": 13, "steps": [
                {"type": "interval", "duration_s": 30, "target": {"type": "power_pct", "value": 1.2}},
                {"type": "recovery", "duration_s": 15, "target": {"type": "power_pct", "value": 0.5}}]})
            w["steps"].append({"type": "recovery", "duration_s": 180, "target": {"type": "power_pct", "value": 0.5}})
            blocks += [(30, 360), (15, 150)] * 12 + [(30, 330 if st == 2 else 360), (15, 150), (180, 140)]
        blocks.append((600, 160))
        r = sr.review(w, ride(blocks), FTP)
        self.assertEqual(len(r["reps"]), 39)
        self.assertEqual(r["reps"][0]["start"], "15:00")
        self.assertEqual(r["reps"][13]["start"], f"{(900 + 13 * 45 + 180) // 60}:{(900 + 13 * 45 + 180) % 60:02d}")
        self.assertEqual(sum(x["verdict"] == "on_target" for x in r["reps"]), 38)
        self.assertEqual(r["reps"][38]["verdict"], "under")

    def test_long_ride_is_quick(self):
        import time
        w = ss_workout(reps=6, rep_s=900, rest_s=300)
        blocks = [(600, 180)] + [(900, 270), (300, 150)] * 6 + [(5400, 180)]
        t = time.time()
        r = sr.review(w, ride(blocks), FTP)
        self.assertLess(time.time() - t, 5)
        self.assertEqual({x["verdict"] for x in r["reps"]}, {"on_target"})


class OtherTargetsTest(unittest.TestCase):
    def test_running_pace(self):
        w = {"name": "4x4'", "sport": "running", "steps": [
            {"type": "warmup", "duration_s": 600},
            {"type": "repeat", "count": 4, "steps": [
                {"type": "interval", "duration_s": 240,
                 "target": {"type": "pace", "low_s_per_km": 245, "high_s_per_km": 235}},
                {"type": "recovery", "duration_s": 120}]},
            {"type": "cooldown", "duration_s": 600}]}
        v = [2.8] * 600
        for rep in range(4):
            v += [1000 / 240] * 240 + [2.5] * 120
        v += [2.8] * 600
        r = sr.review(w, {"time": list(range(len(v))), "velocity": v})
        self.assertEqual([x["pace"] for x in r["reps"]], ["4:00/km"] * 4)
        self.assertEqual({x["verdict"] for x in r["reps"]}, {"on_target"})

    def test_steady_ride_decoupling(self):
        w = {"name": "Z2 2h", "sport": "cycling", "steps": [
            {"type": "steady", "duration_s": 7200, "target": {"type": "power_pct", "low": 0.56, "high": 0.75}}]}
        hr = [130] * 3600 + [142] * 3600
        r = sr.review(w, ride([(7200, 200)], hr=hr), FTP)
        self.assertEqual(r["reps"][0]["verdict"], "on_target")
        self.assertAlmostEqual(r["session"]["decoupling_pct"], -100 * (1 / 130 - 1 / 142) / (1 / 130) * -1, 0)
        self.assertGreater(r["session"]["decoupling_pct"], 5)
        self.assertTrue(any("decoupling" in f for f in r["flags"]))

    def test_outdoor_steady_ride_with_coasting(self):
        """Seen on a real ride: rolling terrain, ~9% coasting. Not 'cut short', judged on NP."""
        w = {"name": "Z2 90'", "sport": "cycling", "steps": [
            {"type": "steady", "duration_s": 5400, "target": {"type": "power_pct", "low": 0.56, "high": 0.75}}]}
        blocks = [(50, 230), (40, 0), (60, 160), (30, 0), (70, 220), (50, 150)] * 23
        r = sr.review(w, ride(blocks, hr=[138] * sum(s for s, _ in blocks)), FTP)
        rep = r["reps"][0]
        self.assertEqual((rep["verdict"], rep["judged_on"]), ("on_target", "np"))
        self.assertGreaterEqual(rep["held_pct"], 95)
        self.assertGreater(r["session"]["vi"], 1.1)
        self.assertIn("indicative only", r["session"]["decoupling_note"])
        self.assertFalse(any("decoupling" in f for f in r["flags"]))

    def test_outdoor_ride_against_indoor_blocks_is_flagged(self):
        w = {"name": "Z2 4x10", "sport": "cycling", "steps": [{"type": "repeat", "count": 4, "steps": [
            {"type": "interval", "duration_s": 600, "target": {"type": "power_pct", "value": 0.71}},
            {"type": "recovery", "duration_s": 60, "target": {"type": "power_pct", "value": 0.55}}]}]}
        r = sr.review(w, ride([(50, 230), (10, 0)] * 45), FTP)
        self.assertTrue(any("outdoor ride" in f for f in r["flags"]))
        r = sr.review(w, ride([(600, 210), (60, 160)] * 4), FTP)
        self.assertFalse(any("outdoor ride" in f for f in r["flags"]))

    def test_decoupling_ignores_coasting(self):
        out = [200, 0] * 1000
        hr = [130] * 2000
        self.assertEqual(sr.decoupling(out, hr), 0)

    def test_intervals_icu_stream_list(self):
        s = ride([(600, 180), (600, 270), (300, 150), (600, 270), (300, 150), (600, 270), (300, 150), (300, 140)])
        icu = [{"type": "time", "data": s["time"]}, {"type": "watts", "data": s["watts"]},
               {"type": "heartrate", "data": s["heartrate"]}, {"type": "altitude", "data": [0] * len(s["time"])}]
        r = sr.review(ss_workout(), icu, FTP)
        self.assertEqual([x["start"] for x in r["reps"]], ["10:00", "25:00", "40:00"])

    def test_errors(self):
        s = ride([(1200, 200)])
        with self.assertRaises(sr.ReviewError):
            sr.review(ss_workout(), s)  # no FTP
        with self.assertRaises(sr.ReviewError):
            sr.review(ss_workout(), {"time": s["time"], "heartrate": s["heartrate"]}, FTP)  # no power
        with self.assertRaises(sr.ReviewError):
            sr.review({"name": "x", "steps": [{"type": "free", "duration_s": 60}]}, s, FTP)


class CliTest(unittest.TestCase):
    def test_markdown(self):
        s = ride([(600, 180), (600, 270), (300, 150), (600, 270), (300, 150), (600, 270), (300, 150), (300, 140)])
        with tempfile.TemporaryDirectory() as d:
            wp, sp = pathlib.Path(d) / "w.json", pathlib.Path(d) / "s.json"
            wp.write_text(json.dumps(ss_workout()))
            sp.write_text(json.dumps(s))
            out = subprocess.run([sys.executable, str(ROOT / "scripts" / "session_review.py"), "--workout", str(wp),
                                  "--streams", str(sp), "--ftp", "300"], capture_output=True, text=True, check=True)
        self.assertIn("| interval 1/3 | 10:00 |", out.stdout)
        self.assertIn("ready to progress", out.stdout)


if __name__ == "__main__":
    unittest.main()
