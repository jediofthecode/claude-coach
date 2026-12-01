import csv
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import activity_store as st  # noqa: E402
import coach_workspace as ws  # noqa: E402
import intervals_csv as icsv  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intervals_activities_sample.csv"
SCRIPT = ROOT / "scripts" / "activity_store.py"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.root = tmp / "coach"
        self.cache = tmp / "cache"
        ws.init(self.root)

    def import_fixture(self, path=FIX):
        recs, unmapped, skipped = st.from_csv(str(path))
        return st.store_records(self.root, recs, path.name), unmapped, skipped


class ImportTest(Base):
    def test_import_and_layout(self):
        counts, unmapped, skipped = self.import_fixture()
        self.assertEqual(counts, {"added": 6, "updated": 0, "unchanged": 0})
        self.assertEqual((unmapped, skipped), (["Elevation Gain"], 0))
        files = sorted(p.relative_to(self.root / "activities").as_posix()
                       for p in (self.root / "activities").rglob("*.json"))
        self.assertEqual(files[0], "2027/01/2027-01-04T120000_intervalsicu-1001.json")
        rec = json.loads((self.root / "activities" / files[0]).read_text())
        self.assertEqual((rec["sport"], rec["duration_s"], rec["intensity_factor"]), ("cycling", 5400, 0.6666))
        self.assertEqual(rec["extra"], {"Elevation Gain": "420"})

    def test_reimport_is_idempotent(self):
        self.import_fixture()
        counts, _, _ = self.import_fixture()
        self.assertEqual(counts, {"added": 0, "updated": 0, "unchanged": 6})

    def test_overlapping_export_adds_only_new_and_updates_changed(self):
        self.import_fixture()
        rows = list(csv.reader(FIX.open(encoding="utf-8")))
        rows[1][9] = "70"  # load of activity 1001 recomputed upstream
        rows.append(["1007", "Ride", "2027-01-14T12:00:00", "20000", "3600", "New ride",
                     "130", "190", "63.3", "50", "300", "72", "", ""])
        p = self.root / "data" / "newer.csv"
        with p.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        counts, _, _ = self.import_fixture(p)
        self.assertEqual(counts, {"added": 1, "updated": 1, "unchanged": 5})
        rec = json.loads(next((self.root / "activities").rglob("*1001.json")).read_text())
        self.assertEqual(rec["load"], 70)
        self.assertIn("updated_at", rec)

    def test_extra_fields_from_another_export_are_merged_not_flipped(self):
        self.import_fixture()
        recs, _, _ = st.from_csv(str(FIX))
        recs = [{**r, "extra": {"device_name": "ZWIFT"}} if r["source_id"] == "1001" else r for r in recs]
        self.assertEqual(st.store_records(self.root, recs, "api")["updated"], 1)
        rec = json.loads(next((self.root / "activities").rglob("*1001.json")).read_text())
        self.assertEqual(rec["extra"], {"Elevation Gain": "420", "device_name": "ZWIFT"})
        counts, _, _ = self.import_fixture()  # CSV again: nothing to change
        self.assertEqual(counts["unchanged"], 6)

    def test_data_file_status_judges_by_content(self):
        data = self.root / "data"
        shutil.copy(FIX, data / "export.csv")
        (data / "notes.txt").write_text("hi")
        (data / "broken.fit").write_bytes(b"not a fit file")
        s = st.data_file_status(self.root)
        self.assertEqual(s, {"imported": [], "not_imported": ["export.csv"],
                             "unreadable": ["broken.fit"], "other": ["notes.txt"]})
        self.import_fixture()  # same activities, imported from another copy
        self.assertEqual(st.data_file_status(self.root)["imported"], ["export.csv"])
        rows = list(csv.reader(FIX.read_text(encoding="utf-8").splitlines()))
        rows.append(["1007", "Ride", "2027-01-14T12:00:00", "20000", "3600", "New ride",
                     "130", "190", "63.3", "50", "300", "72", "", ""])
        with (data / "export.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        self.assertEqual(st.data_file_status(self.root)["not_imported"], ["export.csv"])

    def test_needs_workspace(self):
        with self.assertRaises(st.StoreError):
            st.activities_dir(self.root.parent / "nope")


class IndexTest(Base):
    def test_query_filters(self):
        self.import_fixture()
        con = st.open_index(self.root, self.cache)
        self.assertEqual(len(st.query(con)), 6)
        self.assertEqual(len(st.query(con, sport="running")), 1)
        self.assertEqual([r["source_id"] for r in st.query(con, since="2027-01-09")], ["1005", "1006"])
        self.assertEqual(len(st.query(con, until="2027-01-04")), 1)  # whole day included

    def test_index_rebuilds_when_files_change(self):
        self.import_fixture()
        con = st.open_index(self.root, self.cache)
        self.assertEqual(len(st.query(con)), 6)
        # another device synced a new activity file in
        d = self.root / "activities" / "2027" / "02"
        d.mkdir(parents=True)
        src = next((self.root / "activities").rglob("*1001.json"))
        rec = json.loads(src.read_text())
        rec.update(source_id="9999", start="2027-02-01T10:00:00")
        (d / "2027-02-01T100000_intervalsicu-9999.json").write_text(json.dumps(rec))
        con = st.open_index(self.root, self.cache)
        self.assertEqual(len(st.query(con)), 7)

    def test_index_lives_outside_workspace(self):
        self.import_fixture()
        st.open_index(self.root, self.cache)
        self.assertEqual(list(self.root.rglob("*.sqlite")), [])
        self.assertTrue(list(self.cache.glob("activities-*.sqlite")))

    def test_stats(self):
        self.import_fixture()
        s = st.stats(st.query(st.open_index(self.root, self.cache)))
        self.assertEqual((s["activities"], s["first"], s["last"]), (6, "2027-01-04", "2027-01-12"))
        self.assertEqual(s["by_sport"]["cycling"]["count"], 4)


class RoundTripTest(Base):
    def summary_from(self, path):
        rows, _, _ = icsv.load_rows(str(path))
        from datetime import date
        return icsv.summarise(rows, 2, date(2027, 1, 12))

    def test_export_feeds_weekly_analysis_identically(self):
        self.import_fixture()
        out = self.root / "export.csv"
        out.write_text(st.to_csv(st.query(st.open_index(self.root, self.cache))), encoding="utf-8")
        direct, via_store = self.summary_from(FIX), self.summary_from(out)
        for a, b in zip(direct["weeks"], via_store["weeks"]):
            self.assertEqual(a["total_load"], b["total_load"])
            self.assertEqual(a["by_sport"], b["by_sport"])
            self.assertEqual([x["intensity_factor"] for x in a["activities"]],
                             [x["intensity_factor"] for x in b["activities"]])


class CacheDirTest(unittest.TestCase):
    home = pathlib.Path("/home/p")

    def test_per_os(self):
        self.assertEqual(st.cache_dir({}, "Darwin", self.home), self.home / "Library/Caches/claude-coach")
        self.assertEqual(st.cache_dir({"LOCALAPPDATA": "C:/L"}, "Windows", self.home),
                         pathlib.Path("C:/L/claude-coach/Cache"))
        self.assertEqual(st.cache_dir({}, "Linux", self.home), self.home / ".cache/claude-coach")
        self.assertEqual(st.cache_dir({"XDG_CACHE_HOME": "/x"}, "Linux", self.home),
                         pathlib.Path("/x/claude-coach"))


class CliTest(unittest.TestCase):
    def test_cli_flow(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        env = {**os.environ, "CLAUDE_COACH_HOME": str(tmp / "coach"), "XDG_CACHE_HOME": str(tmp / "cache"),
               "HOME": str(tmp)}
        ws.init(tmp / "coach")
        run = lambda *a: subprocess.run([sys.executable, "-I", str(SCRIPT), *a],  # noqa: E731
                                        capture_output=True, text=True, env=env)
        r = run("import-csv", str(FIX))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("6 added", r.stdout)
        self.assertIn("4", json.loads(run("stats").stdout)["by_sport"]["cycling"].__repr__())
        lines = run("csv", "--since", "2027-01-06").stdout.splitlines()
        self.assertEqual(len(lines), 1 + 4)
        self.assertTrue(lines[0].startswith("id,Type,Date"))
        self.assertIn("Long", run("list", "--sport", "cycling").stdout)
        self.assertNotEqual(run("list", "--since", "2027-13-01").returncode, 0)


if __name__ == "__main__":
    unittest.main()
