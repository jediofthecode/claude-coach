import base64
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import activity_store as st  # noqa: E402
import coach_workspace as ws  # noqa: E402
import icu_client as icu  # noqa: E402
import icu_mcp  # noqa: E402

SERVER = ROOT / "scripts" / "icu_mcp.py"
CSV_FIX = ROOT.parent / "coach-workspace" / "tests" / "fixtures" / "intervals_activities_sample.csv"
WORKOUT_EXPORT = ROOT.parent / "workout-export"

# activity 1001 of the CSV fixture, as the API returns it (field names from the OpenAPI spec)
API_1001 = {"id": "1001", "start_date_local": "2027-01-04T12:00:00", "type": "Ride", "name": "Z2 with tempo",
            "moving_time": 5400, "elapsed_time": 5600, "distance": 40000.0, "average_heartrate": 135,
            "icu_weighted_avg_watts": 200, "icu_intensity": 66.66, "icu_training_load": 65, "icu_ftp": 300,
            "icu_weight": 72.0, "trainer": False, "device_name": "Garmin Edge 840", "source": "GARMIN_CONNECT"}


# ------------------------------------------------------------------ fakes

class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeHTTP:
    """Records requests; replies from a queue of (status, body, headers)."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, req, timeout):
        self.requests.append(req)
        status, body, headers = self.replies.pop(0)
        data = json.dumps(body).encode() if not isinstance(body, bytes) else body
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "err", headers or {}, io.BytesIO(data))
        return FakeResp(data)


class FakeClient:
    """Stands in for icu.Client inside the server."""

    def __init__(self):
        self.events_db, self.deleted, self.upserted, self.next_id = [], [], [], 100

    def get_athlete(self):
        return {"icu_weight": 80.0, "icu_resting_hr": 48,
                "sportSettings": [{"types": ["Ride", "VirtualRide"], "ftp": 308, "indoor_ftp": 295, "lthr": 168},
                                  {"types": ["Run"], "threshold_pace": 3.3333333, "pace_units": "MINS_KM"},
                                  {"types": ["Swim"], "threshold_pace": 0.8333333, "pace_units": "SECS_100M"},
                                  {"types": ["Ride", "Cyclocross"], "ftp": 300}]}

    def activities(self, oldest, newest=None):
        # second: the stub intervals.icu returns for Strava-sourced activities (seen live 2026-11-30)
        return [API_1001, {"id": "21176023373", "start_date_local": "2027-01-05T12:10:49", "source": "STRAVA",
                           "icu_athlete_id": "i1", "_note": "STRAVA activities are not available via the API"}]

    def activity_streams(self, activity_id, types):
        self.streams_asked = (activity_id, types)
        if activity_id == "empty":
            return []
        return [{"type": "time", "data": [0, 1, 2]}, {"type": "watts", "data": [200, 210, 220]},
                {"type": "heartrate", "data": [120, 121, 122]}, {"type": "velocity_smooth", "data": [8.0, 8.1, 8.2]},
                {"type": "cadence", "data": None}]

    def wellness(self, oldest, newest=None):
        return [{"id": "2027-01-05", "restingHR": 50, "hrv": 61.2, "sleepSecs": 27000, "ctl": 55.444},
                {"id": "2027-01-04", "restingHR": 48}]

    def events(self, oldest, newest, category=None):
        return [e for e in self.events_db if oldest <= e["start_date_local"][:10] <= newest
                and (category is None or e["category"] == category)]

    def get_event(self, i):
        return next(e for e in self.events_db if str(e["id"]) == str(i))

    # behaves like the live API (2026-11-30): ignores client uids, keeps external_id and tags,
    # replaces the description with the uploaded file's own
    def _stored(self, ev):
        e = {k: v for k, v in ev.items() if k not in ("uid", "file_contents_base64", "filename")}
        if "file_contents_base64" in ev:
            e["description"] = "Endurance from file.\n\n- 10m 72%"
        return e

    def create_events(self, events):
        out = []
        for ev in events:
            self.upserted.append(ev)
            self.next_id += 1
            self.events_db.append({**self._stored(ev), "id": self.next_id, "uid": f"server-{self.next_id}"})
            out.append(dict(self.events_db[-1]))
        return out

    def update_event(self, i, body):
        if "file_contents_base64" in body:
            self.upserted.append(body)
        e = next(x for x in self.events_db if x["id"] == i)
        e.update(self._stored(body))
        return dict(e)

    def delete_event(self, i):
        self.deleted.append(i)
        self.events_db = [e for e in self.events_db if e["id"] != i]


def text(result):
    return result["content"][0]["text"]


def payload(result):
    assert not result.get("isError"), text(result)
    return json.loads(text(result))


# ------------------------------------------------------------------ client

class ClientTest(unittest.TestCase):
    def test_auth_path_and_params(self):
        http = FakeHTTP((200, [API_1001], None))
        c = icu.Client("k3y", opener=http)
        self.assertEqual(c.activities("2027-01-01", "2027-01-31"), [API_1001])
        req = http.requests[0]
        self.assertEqual(req.full_url,
                         "https://intervals.icu/api/v1/athlete/0/activities?oldest=2027-01-01&newest=2027-01-31")
        self.assertEqual(req.get_header("Authorization"), "Basic " + base64.b64encode(b"API_KEY:k3y").decode())
        self.assertTrue(req.get_header("User-agent").startswith("claude-coach/"))

    def test_create_and_update_events(self):
        http = FakeHTTP((200, [], None), (200, {}, None))
        c = icu.Client("k", "i42", opener=http)
        c.create_events([{"external_id": "claude-coach:x"}])
        c.update_event(7, {"description": "d"})
        create, update = http.requests
        self.assertEqual(create.get_method(), "POST")
        self.assertIn("/athlete/i42/events/bulk?upsertOnUid=false&updatePlanApplied=false", create.full_url)
        self.assertEqual(json.loads(create.data), [{"external_id": "claude-coach:x"}])
        self.assertEqual((update.get_method(), update.full_url.split("/api/v1")[1]), ("PUT", "/athlete/i42/events/7"))

    def test_retries_on_429_with_retry_after(self):
        waits = []
        http = FakeHTTP((429, b"slow down", {"Retry-After": "7"}), (200, {"ok": 1}, None))
        self.assertEqual(icu.Client("k", opener=http, sleep=waits.append).get_athlete(), {"ok": 1})
        self.assertEqual(waits, [7.0])

    def test_gives_up_after_retries(self):
        http = FakeHTTP(*[(503, b"down", None)] * 4)
        with self.assertRaises(icu.IcuError):
            icu.Client("k", opener=http, sleep=lambda s: None).get_athlete()
        self.assertEqual(len(http.requests), 4)

    def test_bad_key_message(self):
        http = FakeHTTP((401, b"no", None))
        with self.assertRaisesRegex(icu.IcuError, "refused the API key"):
            icu.Client("k", opener=http).get_athlete()

    def test_missing_key(self):
        with self.assertRaisesRegex(icu.IcuError, "/plugin configure(.|\n)*shell profile"):
            icu.Client.from_env({})
        self.assertEqual(icu.Client.from_env({"INTERVALS_ICU_API_KEY": "k"}).athlete, "0")

    def test_plugin_setting_first_then_shell_fallback(self):
        auth = lambda env: icu.Client.from_env(env)._auth  # noqa: E731
        want = lambda k: "Basic " + base64.b64encode(f"API_KEY:{k}".encode()).decode()  # noqa: E731
        self.assertEqual(auth({"INTERVALS_ICU_API_KEY": "plug", "INTERVALS_ICU_API_KEY_FALLBACK": "shell"}),
                         want("plug"))
        for unset in ("", "${user_config.intervals_icu_api_key}"):
            env = {"INTERVALS_ICU_API_KEY": unset, "INTERVALS_ICU_API_KEY_FALLBACK": "shell",
                   "INTERVALS_ICU_ATHLETE_ID": "${user_config.intervals_icu_athlete_id}"}
            self.assertEqual(auth(env), want("shell"))
            self.assertEqual(icu.Client.from_env(env).athlete, "0")


# ------------------------------------------------------------------ mapping

class MappingTest(unittest.TestCase):
    def test_api_record_matches_csv_import(self):
        """The API and CSV give one record per activity: same file name, same numbers."""
        csv_rec = next(r for r in st.from_csv(str(CSV_FIX))[0] if r["source_id"] == "1001")
        api_rec = icu.activity_record(API_1001)
        for k in st.FIELDS + ["source", "source_id"]:
            if k == "avg_power":  # not in the CSV fixture
                continue
            self.assertEqual(api_rec[k], csv_rec[k], k)
        adir = pathlib.Path("/w/activities")
        self.assertEqual(st.record_path(adir, api_rec), st.record_path(adir, csv_rec))

    def test_trainer_flag_marks_indoor_and_stubs_are_skipped(self):
        self.assertTrue(icu.activity_record({**API_1001, "trainer": True})["indoor"])
        self.assertIsNone(icu.activity_record({"id": "i9", "type": "Ride", "source": "STRAVA"}))

    def test_settings_summary(self):
        s = icu.settings_summary(FakeClient().get_athlete(), FakeClient().get_athlete()["sportSettings"])
        self.assertEqual((s["weight_kg"], s["resting_hr"]), (80, 48))
        ride = s["sports"][0]
        self.assertEqual((ride["sport"], ride["ftp_w"], ride["indoor_ftp_w"], ride["lthr"]),
                         ("cycling", 308, 295, 168))
        run, swim, cx = s["sports"][1:]
        self.assertEqual((run["sport"], run["threshold_pace_min_km"]), ("running", "5:00"))
        self.assertEqual(swim["threshold_pace_per_100m"], "2:00")  # API stores m/s (seen live)
        self.assertEqual(cx["sport"], "cycling")

    def test_wellness_rows(self):
        rows = icu.wellness_rows(FakeClient().wellness("x"))
        self.assertEqual([r["date"] for r in rows], ["2027-01-04", "2027-01-05"])
        self.assertEqual(rows[1], {"date": "2027-01-05", "resting_hr": 50, "hrv_rmssd": 61.2,
                                   "sleep_h": 7.5, "ctl": 55.4})

    def test_week_dates(self):
        self.assertEqual(tuple(map(str, icu.week_dates("2026-W49"))), ("2026-11-30", "2026-12-06"))
        self.assertEqual(tuple(map(str, icu.week_dates("2026-W53"))), ("2026-12-28", "2027-01-03"))
        with self.assertRaises(icu.IcuError):
            icu.week_dates("2026-49")


# ------------------------------------------------------------------ server tools

class ServerBase(unittest.TestCase):
    def setUp(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.root, self.cache = tmp / "coach", tmp / "cache"
        ws.init(self.root)
        self.api = FakeClient()
        self.srv = icu_mcp.Server(lambda: self.api, lambda: self.root, self.cache)

    def call(self, name, **args):
        return self.srv.call_tool(name, args)

    def workout(self, name="W49_Tue_Z2.zwo", week="2026-W49"):
        d = self.root / "workouts" / week
        d.mkdir(parents=True, exist_ok=True)
        p = d / name
        p.write_text('<workout_file><name>x</name><workout></workout></workout_file>')
        return str(p)


class ReadToolsTest(ServerBase):
    def test_sync_activities_into_store_and_dedupe_with_csv(self):
        out = payload(self.call("sync_activities", oldest="2027-01-01", newest="2027-01-31"))
        self.assertEqual((out["added"], out["skipped_from_strava"]), (1, 1))
        self.assertIn("connect the sources directly", out["strava_note"])
        self.assertNotIn("skipped_without_data", out)
        # the CSV export of the same activities lands on the same record
        recs, _, _ = st.from_csv(str(CSV_FIX))
        counts = st.store_records(self.root, recs, CSV_FIX.name)
        self.assertEqual((counts["added"], counts["updated"] + counts["unchanged"]), (5, 1))
        rows = st.query(st.open_index(self.root, self.cache))
        self.assertEqual(len(rows), 6)
        self.assertEqual(payload(self.call("sync_activities", oldest="2027-01-01"))["unchanged"], 1)

    def test_activity_streams_by_date_saved_to_cache(self):
        out = payload(self.call("activity_streams", date="2027-01-04"))
        self.assertEqual((out["activity_id"], out["samples"]), ("1001", 3))
        self.assertEqual(out["channels"], ["watts", "heartrate", "velocity"])
        self.assertTrue(out["file"].startswith(str(self.cache)))
        saved = json.loads(pathlib.Path(out["file"]).read_text())
        self.assertEqual((saved["velocity"], saved["type"]), ([8.0, 8.1, 8.2], "Ride"))
        self.assertNotIn("cadence", saved)
        self.assertIn("velocity_smooth", self.api.streams_asked[1])

    def test_activity_streams_errors(self):
        r = self.call("activity_streams", date="2027-01-09")
        self.assertTrue(r.get("isError"))
        self.assertTrue(self.call("activity_streams", date="2027-01-04", sport="running").get("isError"))
        self.assertTrue(self.call("activity_streams", activity_id="empty").get("isError"))
        self.assertTrue(self.call("activity_streams", activity_id="../x").get("isError"))
        self.assertTrue(self.call("activity_streams").get("isError"))  # neither id nor date

    def test_sync_wellness_stores_days(self):
        out = payload(self.call("sync_wellness", oldest="2027-01-01", newest="2027-01-31"))
        self.assertEqual((out["added"], out["days_seen"]), (2, 2))
        self.assertEqual(payload(self.call("sync_wellness", newest="2027-01-31"))["range"][0], "2027-01-05")
        import wellness_store as wst
        self.assertEqual(wst.load_days(self.root)[1]["hrv_rmssd"], 61.2)

    def test_sync_needs_workspace_and_valid_dates(self):
        srv = icu_mcp.Server(lambda: self.api, lambda: self.root.parent / "none", self.cache)
        r = srv.call_tool("sync_activities", {"oldest": "2027-01-01"})
        self.assertTrue(r["isError"])
        self.assertIn("/coach-setup", text(r))
        self.assertTrue(self.call("sync_activities", oldest="2027-13-01")["isError"])
        self.assertTrue(self.call("wellness")["isError"])

    def test_settings_wellness_calendar(self):
        self.assertEqual(payload(self.call("athlete_settings"))["sports"][0]["indoor_ftp_w"], 295)
        self.assertEqual(len(payload(self.call("wellness", oldest="2027-01-01"))), 2)
        self.api.events_db.append({"id": 7, "category": "RACE_A", "start_date_local": "2026-12-05T00:00:00",
                                   "name": "Club race"})
        cal = payload(self.call("calendar", oldest="2026-11-30", newest="2026-12-06"))
        self.assertEqual(cal, [{"id": 7, "date": "2026-12-05", "category": "RACE_A", "name": "Club race",
                                "coach_created": False}])


class PushTest(ServerBase):
    def test_push_week_creates_then_updates(self):
        f = self.workout()
        w = [{"date": "2026-12-01", "file": f, "name": "Z2 6x10", "indoor": True, "minutes": 90, "load": 70,
              "description": "keep cadence 90"}]
        out = payload(self.call("push_week", week="2026-W49", workouts=w))
        ev = self.api.upserted[0]
        self.assertEqual((ev["category"], ev["start_date_local"], ev["type"], ev["external_id"], ev["tags"]),
                         ("WORKOUT", "2026-12-01T00:00:00", "VirtualRide", "claude-coach:2026-W49:W49_Tue_Z2",
                          ["claude-coach"]))
        self.assertEqual((ev["moving_time"], ev["icu_training_load"], ev["filename"]), (5400, 70, "W49_Tue_Z2.zwo"))
        self.assertNotIn("_notes", ev)
        self.assertIn(b"<workout_file>", base64.b64decode(ev["file_contents_base64"]))
        self.assertEqual((len(out["created"]), len(out["updated"])), (1, 0))
        stored = self.api.events_db[0]
        self.assertTrue(stored["description"].startswith("keep cadence 90\n\nEndurance from file."))
        self.assertTrue(out["created"][0]["coach_created"])
        out = payload(self.call("push_week", week="2026-W49", workouts=w))
        self.assertEqual((len(out["created"]), len(out["updated"])), (0, 1))
        self.assertEqual(len(self.api.events_db), 1)  # re-push updates, no duplicate
        self.assertEqual(self.api.events_db[0]["description"].count("keep cadence 90"), 1)

    def test_replace_removes_dropped_coach_workouts_only(self):
        a, b = self.workout("A.zwo"), self.workout("B.zwo")
        payload(self.call("push_week", week="2026-W49", workouts=[{"date": "2026-12-01", "file": a},
                                                                   {"date": "2026-12-03", "file": b}]))
        self.api.events_db.append({"id": 1, "category": "WORKOUT", "start_date_local": "2026-12-02T00:00:00",
                                   "name": "Athlete's own", "uid": "abc", "external_id": "garmin:1"})
        out = payload(self.call("push_week", week="2026-W49", workouts=[{"date": "2026-12-01", "file": a}]))
        self.assertEqual([e["name"] for e in out["removed"]], ["B"])
        self.assertEqual(sorted(e["name"] for e in self.api.events_db), ["A", "Athlete's own"])

    def test_other_version_in_the_notes(self):
        f = self.workout("W49_Sat_SS_3x12.zwo")
        payload(self.call("push_week", week="2026-W49", workouts=[
            {"date": "2026-12-05", "file": f, "indoor": True, "description": "Key session.",
             "other_version": "4x8'30 on the long climb at 88-93% FTP"}]))
        d = self.api.events_db[0]["description"]
        self.assertTrue(d.startswith("Key session.\n\nOutdoor version: 4x8'30 on the long climb"))
        self.assertIn("Tell the coach", d)
        self.assertIn("Endurance from file.", d)  # the file's steps stay below
        self.assertIn("Indoor version: x", icu.other_version_note(False, "x"))
        self.assertIsNone(icu.other_version_note(True, "  "))

    def test_swap_a_day_keeps_the_rest_of_the_week(self):
        indoor, tue = self.workout("W49_Sat_SS_3x12.zwo"), self.workout("W49_Tue_Z2.zwo")
        d = self.root / "workouts" / "2026-W49"
        outdoor = d / "W49_Sat_SS_3x12_outdoor.fit"
        sys.path.insert(0, str(WORKOUT_EXPORT / "scripts"))
        import workout_export as we
        w = json.loads((WORKOUT_EXPORT / "tests" / "fixtures" / "z2_6x10.json").read_text())
        outdoor.write_bytes(we.to_fit(w, ftp=300))
        payload(self.call("push_week", week="2026-W49", workouts=[
            {"date": "2026-12-01", "file": tue, "indoor": True},
            {"date": "2026-12-05", "file": indoor, "indoor": True, "other_version": "outdoor text"}]))
        out = payload(self.call("push_week", week="2026-W49", replace=False, workouts=[
            {"date": "2026-12-05", "file": str(outdoor), "indoor": False, "replaces": "W49_Sat_SS_3x12.zwo",
             "other_version": "3x12 sweet spot on the trainer"}]))
        self.assertEqual([e["name"] for e in out["removed"]], ["W49_Sat_SS_3x12"])
        names = sorted((e["name"], e["type"]) for e in self.api.events_db)
        self.assertEqual(names, [("W49_Sat_SS_3x12_outdoor", "Ride"), ("W49_Tue_Z2", "VirtualRide")])
        sat = next(e for e in self.api.events_db if e["name"].endswith("outdoor"))
        self.assertIn("Indoor version: 3x12 sweet spot", sat["description"])
        # swapping back works the same way; replaces takes a stem too
        payload(self.call("push_week", week="2026-W49", replace=False, workouts=[
            {"date": "2026-12-05", "file": indoor, "indoor": True, "replaces": "W49_Sat_SS_3x12_outdoor"}]))
        self.assertEqual(sorted(e["name"] for e in self.api.events_db), ["W49_Sat_SS_3x12", "W49_Tue_Z2"])
        r = self.call("push_week", week="2026-W49", replace=False, workouts=[
            {"date": "2026-12-05", "file": indoor, "replaces": "W49_Sat_SS_3x12.zwo"}])
        self.assertIn("replace itself", text(r))

    def test_swap_never_removes_events_the_coach_did_not_create(self):
        f = self.workout("W49_Sat_SS_3x12_outdoor.zwo")
        self.api.events_db.append({"id": 1, "category": "WORKOUT", "start_date_local": "2026-12-05T00:00:00",
                                   "name": "Athlete's own", "external_id": "garmin:W49_Sat_SS_3x12"})
        payload(self.call("push_week", week="2026-W49", replace=False, workouts=[
            {"date": "2026-12-05", "file": f, "replaces": "W49_Sat_SS_3x12"}]))
        self.assertIn("Athlete's own", [e["name"] for e in self.api.events_db])

    def test_push_validation(self):
        f = self.workout()
        bad = [
            ([{"date": "2026-12-08", "file": f}], "not in 2026-W49"),
            ([{"date": "2026-12-01", "file": str(self.root / "athlete.yaml")}], "only"),
            ([{"date": "2026-12-01", "file": f}, {"date": "2026-12-02", "file": f}], "unique"),
        ]
        for workouts, msg in bad:
            r = self.call("push_week", week="2026-W49", workouts=workouts)
            self.assertTrue(r["isError"])
            self.assertIn(msg, text(r))
        outside = pathlib.Path(tempfile.mkdtemp()) / "x.zwo"
        outside.write_text("<workout_file/>")
        r = self.call("push_week", week="2026-W49", workouts=[{"date": "2026-12-01", "file": str(outside)}])
        self.assertIn("must be in", text(r))
        fake = self.root / "workouts" / "2026-W49" / "fake.fit"
        fake.write_bytes(b"not a fit file")
        r = self.call("push_week", week="2026-W49", workouts=[{"date": "2026-12-01", "file": str(fake)}])
        self.assertIn("doesn't look like", text(r))
        self.assertEqual(self.api.upserted, [])

    def test_coach_identity_is_external_id_not_uid(self):
        self.assertTrue(icu.is_coach_event({"external_id": "claude-coach:2026-W49:x", "uid": "random"}))
        self.assertFalse(icu.is_coach_event({"uid": "claude-coach:2026-W49:x"}))
        self.assertFalse(icu.is_coach_event({"external_id": "other-app:1"}))

    def test_real_exported_files_pass_the_content_check(self):
        sys.path.insert(0, str(WORKOUT_EXPORT / "scripts"))
        import workout_export as we
        w = json.loads((WORKOUT_EXPORT / "tests" / "fixtures" / "z2_6x10.json").read_text())
        d = self.root / "workouts" / "2026-W49"
        d.mkdir(parents=True)
        for ext, data in (("zwo", we.to_zwo(w).encode()), ("fit", we.to_fit(w, ftp=300)),
                          ("erg", we.to_erg(w, 300).encode()), ("mrc", we.to_mrc(w).encode())):
            (d / f"z2.{ext}").write_bytes(data)
            icu.check_workout_file(d / f"z2.{ext}", self.root / "workouts")

    def test_remove_refuses_events_not_created_by_coach(self):
        payload(self.call("push_week", week="2026-W49", workouts=[{"date": "2026-12-01", "file": self.workout()}]))
        coach_id = self.api.events_db[0]["id"]
        self.api.events_db.append({"id": 1, "category": "WORKOUT", "start_date_local": "2026-12-02T00:00:00",
                                   "name": "Athlete's own"})
        out = payload(self.call("remove_coach_workouts", event_ids=[1, coach_id]))
        self.assertEqual(len(out["removed"]), 1)
        self.assertEqual(out["refused"][0]["id"], 1)
        self.assertEqual(self.api.deleted, [coach_id])
        out = payload(self.call("remove_coach_workouts", week="2026-W49"))
        self.assertEqual((out["removed"], self.api.deleted), ([], [coach_id]))


# ------------------------------------------------------------------ protocol

class ProtocolTest(unittest.TestCase):
    def exchange(self, *msgs, env=None):
        lines = "\n".join(m if isinstance(m, str) else json.dumps(m) for m in msgs) + "\n"
        e = {k: v for k, v in os.environ.items() if not k.startswith("INTERVALS_ICU")}
        r = subprocess.run([sys.executable, "-I", str(SERVER)], input=lines, capture_output=True, text=True,
                           env={**e, **(env or {})}, timeout=30)
        return [json.loads(l) for l in r.stdout.splitlines()]

    def test_handshake_list_and_call(self):
        out = self.exchange(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "calendar",
                                                                          "arguments": {"oldest": "2026-12-01", "newest": "2026-12-07"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "nope"},
            "{not json",
            {"jsonrpc": "2.0", "id": 5, "method": "ping"})
        self.assertEqual([m.get("id") for m in out], [1, 2, 3, 4, None, 5])  # no reply to the notification
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-03-26")
        self.assertIn("tools", out[0]["result"]["capabilities"])
        tools = {t["name"]: t for t in out[1]["result"]["tools"]}
        self.assertTrue(tools["athlete_settings"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["push_week"]["annotations"]["destructiveHint"])
        self.assertTrue(out[2]["result"]["isError"])  # no API key in the environment
        self.assertIn("/plugin configure", out[2]["result"]["content"][0]["text"])
        self.assertEqual(out[3]["error"]["code"], -32601)
        self.assertEqual(out[4]["error"]["code"], -32700)
        self.assertEqual(out[5]["result"], {})

    def test_unknown_protocol_version_gets_latest(self):
        out = self.exchange({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(out[0]["result"]["protocolVersion"], icu_mcp.PROTOCOLS[0])

    def test_tool_schemas_are_valid_objects(self):
        for t in icu_mcp.TOOLS:
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertLessEqual(len(t["description"]), 400)


class PluginConfigTest(unittest.TestCase):
    def test_mcp_json_points_at_the_server(self):
        cfg = json.loads((ROOT.parents[1] / ".mcp.json").read_text())["mcpServers"]["intervals-icu"]
        self.assertEqual(cfg["command"], "python3")
        self.assertEqual(cfg["args"], ["${CLAUDE_PLUGIN_ROOT}/skills/intervals-icu/scripts/icu_mcp.py"])
        self.assertTrue((ROOT.parents[1] / cfg["args"][0].replace("${CLAUDE_PLUGIN_ROOT}/", "")).exists())
        self.assertEqual(cfg["env"]["INTERVALS_ICU_API_KEY"], "${user_config.intervals_icu_api_key}")
        manifest = json.loads((ROOT.parents[1] / ".claude-plugin" / "plugin.json").read_text())
        self.assertTrue(manifest["userConfig"]["intervals_icu_api_key"]["sensitive"])
        for v in cfg["env"].values():  # only references, never a literal value
            self.assertTrue(v.startswith("${"), v)


if __name__ == "__main__":
    unittest.main()
