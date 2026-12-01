import json
import pathlib
import struct
import sys
import tempfile
import unittest
import xml.dom.minidom

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import workout_export as wx  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def parse_fit(data: bytes):
    """Minimal reader for the files we write: returns (header, list of (local, values))."""
    hsize, proto, profile, size, magic = struct.unpack("<BBHI4s", data[:12])
    assert magic == b".FIT"
    assert wx.fit_crc(data[:12]) == struct.unpack("<H", data[12:14])[0], "header crc"
    assert wx.fit_crc(data[:-2]) == struct.unpack("<H", data[-2:])[0], "file crc"
    assert len(data) == hsize + size + 2
    pos, defs, msgs = hsize, {}, []
    while pos < hsize + size:
        h = data[pos]; pos += 1
        local = h & 0x0F
        if h & 0x40:
            _, arch, gnum, n = struct.unpack("<BBHB", data[pos:pos + 5]); pos += 5
            fields = [struct.unpack("<BBB", data[pos + 3 * i:pos + 3 * i + 3]) for i in range(n)]
            pos += 3 * n
            defs[local] = (gnum, fields)
        else:
            gnum, fields = defs[local]
            vals = {}
            for num, fsize, base in fields:
                raw = data[pos:pos + fsize]; pos += fsize
                if base == wx.STRING:
                    vals[num] = raw.split(b"\x00")[0].decode()
                else:
                    vals[num] = int.from_bytes(raw, "little")
            msgs.append((gnum, vals))
    return msgs


class ValidationTest(unittest.TestCase):
    def test_rejects_unknown_sport_and_step(self):
        with self.assertRaises(wx.WorkoutError):
            wx.validate({"name": "x", "sport": "swim", "steps": [{"type": "free", "duration_s": 60}]})
        with self.assertRaises(wx.WorkoutError):
            wx.validate({"name": "x", "sport": "cycling", "steps": [{"type": "sprint", "duration_s": 60}]})

    def test_rejects_power_for_running(self):
        w = {"name": "x", "sport": "running",
             "steps": [{"type": "steady", "duration_s": 60, "target": {"type": "power_pct", "value": 0.8}}]}
        with self.assertRaises(wx.WorkoutError):
            wx.validate(w)

    def test_rejects_wrong_format_for_sport(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(wx.WorkoutError):
            wx.export(load("run_threshold.json"), ["zwo"], pathlib.Path(d))

    def test_total_duration(self):
        self.assertEqual(wx.total_seconds(load("z2_6x10.json")), 720 + 6 * 660 + 720)


class ZwoTest(unittest.TestCase):
    def setUp(self):
        self.xml = wx.to_zwo(load("z2_6x10.json"))

    def test_valid_xml_with_expected_blocks(self):
        doc = xml.dom.minidom.parseString(self.xml)
        names = [n.tagName for n in doc.getElementsByTagName("workout")[0].childNodes if n.nodeType == 1]
        self.assertEqual(names, ["Warmup", "IntervalsT", "Cooldown"])

    def test_intervals_attributes(self):
        doc = xml.dom.minidom.parseString(self.xml)
        it = doc.getElementsByTagName("IntervalsT")[0]
        self.assertEqual(it.getAttribute("Repeat"), "6")
        self.assertEqual(it.getAttribute("OnPower"), "0.72")
        self.assertEqual(it.getAttribute("Cadence"), "90")

    def test_open_step_becomes_free_ride_and_names_escaped(self):
        w = {"name": "A & B <test>", "sport": "cycling",
             "steps": [{"type": "steady", "duration_s": 600}]}
        x = wx.to_zwo(wx.validate(w))
        xml.dom.minidom.parseString(x)
        self.assertIn("FreeRide", x)


class ErgMrcTest(unittest.TestCase):
    def test_erg_needs_ftp(self):
        with self.assertRaises(wx.WorkoutError):
            wx.to_erg(load("z2_6x10.json"), None)

    def test_erg_watts_and_end_time(self):
        erg = wx.to_erg(load("z2_6x10.json"), 295)
        data = erg.split("[COURSE DATA]")[1].split("[END COURSE DATA]")[0].split()
        rows = list(zip(data[0::2], data[1::2]))
        self.assertEqual(rows[0], ("0.00", "133"))   # 45% of 295
        self.assertEqual(rows[-1], ("90.00", "118"))  # cooldown ends at 40%
        self.assertIn("FTP = 295", erg)

    def test_mrc_percent(self):
        mrc = wx.to_mrc(load("z2_6x10.json"))
        self.assertIn("MINUTES PERCENT", mrc)
        self.assertIn("12.00\t72.0", mrc)

    def test_open_steps_rejected(self):
        w = {"name": "x", "sport": "cycling", "steps": [{"type": "free", "duration_s": 60}]}
        with self.assertRaises(wx.WorkoutError):
            wx.to_mrc(wx.validate(w))


class FitTest(unittest.TestCase):
    def test_cycling_structure(self):
        msgs = parse_fit(wx.to_fit(load("z2_6x10.json"), created=1764500000))
        self.assertEqual(msgs[0], (0, {0: 5, 1: 255, 2: 0, 4: 1764500000 - wx.FIT_EPOCH}))
        workout = msgs[1][1]
        self.assertEqual((workout[4], workout[6], workout[8]), (2, 5, "Z2 6x10"))
        steps = [v for g, v in msgs if g == 27]
        interval, repeat = steps[1], steps[3]
        self.assertEqual((interval[2], interval[3], interval[5], interval[6]), (600000, 4, 70, 74))
        self.assertEqual((repeat[1], repeat[2], repeat[4]), (wx.DUR_REPEAT, 1, 6))

    def test_running_pace_and_hr(self):
        steps = [v for g, v in parse_fit(wx.to_fit(load("run_threshold.json"))) if g == 27]
        warm, interval, cool = steps[0], steps[1], steps[4]
        self.assertEqual((warm[3], warm[5], warm[6]), (wx.TGT_HR, 220, 245))  # bpm + 100
        self.assertEqual((interval[3], interval[5], interval[6]), (wx.TGT_SPEED, 3333, 3448))
        self.assertEqual(cool[3], wx.TGT_OPEN)

    def test_decodes_with_garmin_sdk_if_installed(self):
        try:
            from garmin_fit_sdk import Decoder, Stream
        except ImportError:
            self.skipTest("garmin-fit-sdk not installed")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "w.fit"
            p.write_bytes(wx.to_fit(load("z2_6x10.json")))
            dec = Decoder(Stream.from_file(str(p)))
            self.assertTrue(dec.check_integrity())
            msgs, errors = Decoder(Stream.from_file(str(p))).read()
            self.assertEqual(errors, [])
            self.assertEqual(msgs["workout_mesgs"][0]["num_valid_steps"], 5)
            self.assertEqual(msgs["workout_step_mesgs"][3]["repeat_steps"], 6)


def fit_step_list(w, outdoor=True):
    return [v for g, v in parse_fit(wx.to_fit(w, outdoor=outdoor)) if g == 27]


class OutdoorFitTest(unittest.TestCase):
    """Outside: efforts timed, everything around them waits for the lap button."""

    def test_intervals_on_a_climb(self):
        steps = fit_step_list(load("sst_2x20_climb.json"))
        got = [(s[0], s[1], s[2]) for s in steps]
        self.assertEqual(got, [
            ("Warm up ~15', lap at start", wx.DUR_OPEN, 0),
            ("SST 20'", wx.DUR_TIME, 1_200_000),          # the effort stays timed
            ("Recover 5'", wx.DUR_TIME, 300_000),          # guaranteed minimum rest
            ("To start, lap when ready", wx.DUR_OPEN, 0),  # descent / turn, any length
            ("Repeat x2", wx.DUR_REPEAT, 1),               # back to the SST step
            ("Cool down / home, lap to end", wx.DUR_OPEN, 0),
        ])
        self.assertEqual(steps[4][4], 2)
        sst, to_start = steps[1], steps[3]
        self.assertEqual((sst[3], sst[5], sst[6]), (wx.TGT_POWER, 88, 94))
        self.assertEqual((to_start[3], to_start[5], to_start[6], to_start[7]),
                         (wx.TGT_POWER, 40, 55, wx.INTENSITY["recovery"]))

    def test_long_endurance_ride_stays_timed_then_ride_home(self):
        w = {"name": "Z2 3h", "sport": "cycling", "steps": [
            {"type": "steady", "name": "Z2", "duration_s": 10800, "target": {"type": "power_pct", "low": 0.56, "high": 0.75}}]}
        steps = fit_step_list(w)
        self.assertEqual([(s[0], s[1], s[2]) for s in steps], [
            ("Z2 3h", wx.DUR_TIME, 10_800_000),
            ("Ride home, lap to end", wx.DUR_OPEN, 0),
        ])

    def test_running_hill_repeats(self):
        w = {"name": "Hills 6x90s", "sport": "running", "steps": [
            {"type": "warmup", "duration_s": 1200, "target": {"type": "hr", "low_bpm": 120, "high_bpm": 145}},
            {"type": "repeat", "count": 6, "steps": [
                {"type": "interval", "name": "Hill", "duration_s": 90, "target": {"type": "hr", "low_bpm": 165, "high_bpm": 178}},
                {"type": "recovery", "name": "Jog down", "duration_s": 120}]},
            {"type": "steady", "duration_s": 600, "target": {"type": "hr", "low_bpm": 130, "high_bpm": 150}}]}
        names = [s[0] for s in fit_step_list(w)]
        self.assertEqual(names, ["Warm up ~20', lap at start", "Hill 1:30", "Jog down 2'",
                                 "To start, lap when ready", "Repeat x6", "Steady 10'",
                                 "Run home, lap to end"])

    def test_names_fit_the_device_field(self):
        for s in fit_step_list(load("sst_2x20_climb.json")):
            self.assertLess(len(s[0].encode()), wx.NAME_LEN)

    def test_long_custom_names_keep_the_lap_cue(self):
        w = {"name": "x", "sport": "cycling", "steps": [
            {"type": "warmup", "name": "Easy spin out to the long climb by the lake", "duration_s": 1500},
            {"type": "steady", "name": "Tempo along the river road towards the bridge", "duration_s": 1800}]}
        names = [s[0] for s in fit_step_list(w)]
        self.assertTrue(names[0].endswith(" ~25', lap at start"), names[0])
        self.assertTrue(names[1].endswith(" 30'"), names[1])
        self.assertTrue(all(len(n.encode()) < wx.NAME_LEN for n in names))

    def test_indoor_file_is_unchanged(self):
        steps = fit_step_list(load("sst_2x20_climb.json"), outdoor=False)
        self.assertTrue(all(s[1] in (wx.DUR_TIME, wx.DUR_REPEAT) for s in steps))
        self.assertEqual(len(steps), 5)

    def test_outdoor_is_for_fit_only(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(wx.WorkoutError):
                wx.export(load("sst_2x20_climb.json"), ["zwo", "fit"], pathlib.Path(d), outdoor=True)
            paths = wx.export(load("sst_2x20_climb.json"), ["fit"], pathlib.Path(d), outdoor=True)
            self.assertEqual([p.name for p in paths], ["W50_Sat_SST_2x20_outdoor.fit"])

    def test_durations(self):
        self.assertEqual([wx.fmt_duration(x) for x in (90, 300, 3600, 5400, 10800)],
                         ["1:30", "5'", "1h", "1h30'", "3h"])

    def test_decodes_with_garmin_sdk_if_installed(self):
        try:
            from garmin_fit_sdk import Decoder, Stream
        except ImportError:
            self.skipTest("garmin-fit-sdk not installed")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "w.fit"
            p.write_bytes(wx.to_fit(load("sst_2x20_climb.json"), outdoor=True))
            msgs, errors = Decoder(Stream.from_file(str(p))).read()
            self.assertEqual(errors, [])
            kinds = [s["duration_type"] for s in msgs["workout_step_mesgs"]]
            self.assertEqual(kinds, ["open", "time", "time", "open", "repeat_until_steps_cmplt", "open"])


class CliExportTest(unittest.TestCase):
    def test_writes_all_cycling_formats(self):
        with tempfile.TemporaryDirectory() as d:
            paths = wx.export(load("z2_6x10.json"), ["zwo", "erg", "mrc", "fit"], pathlib.Path(d), 295)
            self.assertEqual(sorted(p.name for p in paths),
                             ["W49_Tue_Z2_6x10.erg", "W49_Tue_Z2_6x10.fit",
                              "W49_Tue_Z2_6x10.mrc", "W49_Tue_Z2_6x10.zwo"])


if __name__ == "__main__":
    unittest.main()
