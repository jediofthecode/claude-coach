import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stimulus as st  # noqa: E402

SCRIPT = ROOT / "scripts" / "stimulus.py"


def ride(reps, rep_s, rest_s, low=0.88, high=0.93, warm_s=900, cool_s=600, name="SS"):
    return {"name": name, "sport": "cycling", "steps": [
        {"type": "warmup", "duration_s": warm_s, "target": {"type": "power_pct", "from": 0.5, "to": 0.7}},
        {"type": "repeat", "count": reps, "steps": [
            {"type": "interval", "duration_s": rep_s, "target": {"type": "power_pct", "low": low, "high": high}},
            {"type": "recovery", "duration_s": rest_s, "target": {"type": "power_pct", "value": 0.5}}]},
        {"type": "cooldown", "duration_s": cool_s, "target": {"type": "power_pct", "from": 0.6, "to": 0.45}}]}


INDOOR = ride(3, 720, 300)                       # 3x12' sweet spot
OUTDOOR = ride(4, 510, 420, warm_s=1500)         # 4x8'30 on a climb, descents as recovery, ride to the climb


class StimulusTest(unittest.TestCase):
    def test_climb_reshaped_sweet_spot_is_the_same_stimulus(self):
        r = st.compare(INDOOR, OUTDOOR)
        self.assertTrue(r["same_stimulus"], r["issues"])
        self.assertEqual(r["reference"]["bands_min"]["tempo_to_threshold"], 36.0)
        self.assertEqual(r["alternative"]["bands_min"]["tempo_to_threshold"], 34.0)
        self.assertGreater(r["alternative"]["minutes"], r["reference"]["minutes"])  # longer ride is fine
        self.assertIn("extra endurance", r["notes"][0])

    def test_too_little_time_in_zone(self):
        r = st.compare(INDOOR, ride(2, 600, 300))
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(any(i.startswith("tempo to threshold: 20.0 min vs 36.0 min") for i in r["issues"]))

    def test_different_intensity_is_not_the_same_session(self):
        r = st.compare(INDOOR, ride(3, 720, 300, low=0.98, high=1.02))
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(any(i.startswith("work intensity") for i in r["issues"]))

    def test_vo2_cannot_be_swapped_for_threshold(self):
        vo2 = ride(5, 180, 180, low=1.1, high=1.2)
        r = st.compare(vo2, ride(2, 450, 300, low=0.95, high=1.0))
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(any(i.startswith("above threshold") for i in r["issues"]))

    def test_more_is_not_the_same_either(self):
        self.assertFalse(st.compare(INDOOR, ride(4, 720, 300))["same_stimulus"])

    def test_endurance_ride_compares_on_load(self):
        z2 = {"name": "Z2", "sport": "cycling", "steps": [
            {"type": "steady", "duration_s": 7200, "target": {"type": "power_pct", "low": 0.65, "high": 0.72}}]}
        self.assertTrue(st.compare(z2, z2)["same_stimulus"])
        short = {**z2, "steps": [{**z2["steps"][0], "duration_s": 5400}]}
        r = st.compare(z2, short)
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(r["issues"][0].startswith("load"))
        long = {**z2, "steps": [{**z2["steps"][0], "duration_s": 10800}]}
        r = st.compare(z2, long)
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(r["issues"][0].startswith("load"))

    def test_indoor_variants_of_a_long_z2_ride(self):
        outdoor = {"name": "Z2 3h", "sport": "cycling", "steps": [
            {"type": "steady", "duration_s": 10800, "target": {"type": "power_pct", "low": 0.66, "high": 0.74}}]}
        ten_one = {"name": "Z2 10/1", "sport": "cycling", "steps": [
            {"type": "warmup", "duration_s": 600, "target": {"type": "power_pct", "from": 0.5, "to": 0.68}},
            {"type": "repeat", "count": 15, "steps": [
                {"type": "interval", "duration_s": 600, "target": {"type": "power_pct", "low": 0.68, "high": 0.75}},
                {"type": "recovery", "duration_s": 60, "target": {"type": "power_pct", "value": 0.55}}]},
            {"type": "cooldown", "duration_s": 300, "target": {"type": "power_pct", "from": 0.6, "to": 0.5}}]}
        blocks = {"name": "Z2 6x30", "sport": "cycling", "steps": [
            {"type": "repeat", "count": 3, "steps": [
                {"type": "steady", "duration_s": 1800, "target": {"type": "power_pct", "low": 0.64, "high": 0.7},
                 "cadence": 95},
                {"type": "steady", "duration_s": 1800, "target": {"type": "power_pct", "low": 0.7, "high": 0.75},
                 "cadence": 80}]}]}
        for variant in (ten_one, blocks):
            r = st.compare(outdoor, variant)
            self.assertTrue(r["same_stimulus"], (variant["name"], r["issues"]))
        two_hours = {**blocks, "steps": [{**blocks["steps"][0], "count": 2}]}
        self.assertFalse(st.compare(outdoor, two_hours)["same_stimulus"])

    def test_long_ride_capped_indoors(self):
        def z2(minutes, low, high):
            return {"name": f"Z2 {minutes}'", "sport": "cycling", "steps": [
                {"type": "steady", "duration_s": minutes * 60, "target": {"type": "power_pct", "low": low, "high": high}}]}
        outdoor = z2(240, 0.62, 0.72)                      # 4h outdoors, load ~180
        upper_z2 = z2(180, 0.70, 0.75)                     # 3h indoors, upper Z2, ~88% of the load
        r = st.compare(outdoor, upper_z2, indoor_max_min=180)
        self.assertTrue(r["same_stimulus"], r["issues"])
        self.assertIn("capped-indoor allowance", r["notes"][0])
        self.assertFalse(st.compare(outdoor, upper_z2)["same_stimulus"])   # without the cap: too little
        r = st.compare(outdoor, z2(180, 0.62, 0.72), indoor_max_min=180)    # just cut short
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(r["issues"][0].startswith("load"))
        r = st.compare(outdoor, z2(200, 0.70, 0.75), indoor_max_min=180)
        self.assertTrue(r["issues"][0].startswith("duration: 200.0 min is over the indoor cap of 180"))
        r = st.compare(outdoor, z2(180, 0.76, 0.85), indoor_max_min=180)    # made up with tempo
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(any(i.startswith("one version has work") for i in r["issues"]))

    def test_capped_ride_keeps_its_work(self):
        def long_ride(z2_min, ss_reps, low=0.68, high=0.74):
            return {"name": "Long + SS", "sport": "cycling", "steps": [
                {"type": "steady", "duration_s": z2_min * 60, "target": {"type": "power_pct", "low": low, "high": high}},
                {"type": "repeat", "count": ss_reps, "steps": [
                    {"type": "interval", "duration_s": 900, "target": {"type": "power_pct", "low": 0.88, "high": 0.93}},
                    {"type": "recovery", "duration_s": 300, "target": {"type": "power_pct", "value": 0.6}}]}]}
        outdoor = long_ride(150, 3)                        # 2h30 Z2 + 3x15' SS = 3h30
        r = st.compare(outdoor, long_ride(120, 3, 0.72, 0.75), indoor_max_min=180)   # 3h: less, higher Z2
        self.assertTrue(r["same_stimulus"], r["issues"])
        self.assertFalse(st.compare(long_ride(180, 3), long_ride(120, 3, 0.72, 0.75),
                                    indoor_max_min=180)["same_stimulus"])  # 4h -> 3h with work: too much lost
        r = st.compare(outdoor, long_ride(135, 2, 0.72, 0.75), indoor_max_min=180)  # cut a rep to fit: no
        self.assertFalse(r["same_stimulus"])
        self.assertTrue(any(i.startswith("tempo to threshold") for i in r["issues"]))

    def test_running_and_hr_targets_are_refused(self):
        run = {"name": "R", "sport": "running", "steps": [
            {"type": "steady", "duration_s": 600, "target": {"type": "pace", "low_s_per_km": 300, "high_s_per_km": 290}}]}
        with self.assertRaises(st.StimulusError):
            st.profile(run)
        hr = {"name": "H", "sport": "cycling", "steps": [
            {"type": "steady", "duration_s": 600, "target": {"type": "hr", "low_bpm": 120, "high_bpm": 140}}]}
        with self.assertRaises(st.StimulusError):
            st.profile(hr)

    def test_cli(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "in.json").write_text(json.dumps(INDOOR))
        (d / "out.json").write_text(json.dumps(OUTDOOR))
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(d / "in.json"), str(d / "out.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("same stimulus"))
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(d / "in.json"), str(d / "out.json"),
                            "--indoor-max", "30"], capture_output=True, text=True)
        self.assertIn("over the indoor cap of 30 min", r.stdout)
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(d / "in.json"), str(d / "nope.json")],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
