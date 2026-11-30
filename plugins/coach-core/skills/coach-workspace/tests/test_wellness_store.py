import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import coach_workspace as ws  # noqa: E402
import wellness_store as wst  # noqa: E402

ROWS = [{"date": "2026-10-31", "resting_hr": 51, "hrv_rmssd": 44.0},
        {"date": "2026-11-01", "resting_hr": 50, "hrv_rmssd": 46.0, "sleep_h": 7.5},
        {"date": "2026-11-02", "resting_hr": 52}]


class WellnessStoreTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp()) / "coach"
        ws.init(self.root)

    def test_one_file_per_month_and_idempotent(self):
        self.assertEqual(wst.store_days(self.root, ROWS), {"added": 3, "updated": 0, "unchanged": 0, "skipped": 0})
        files = sorted(p.relative_to(self.root).as_posix() for p in (self.root / "wellness").rglob("*.json"))
        self.assertEqual(files, ["wellness/2026/2026-10.json", "wellness/2026/2026-11.json"])
        nov = json.loads((self.root / "wellness/2026/2026-11.json").read_text())
        self.assertEqual(nov["days"]["2026-11-01"], {"resting_hr": 50, "hrv_rmssd": 46.0, "sleep_h": 7.5})
        self.assertEqual(wst.store_days(self.root, ROWS)["unchanged"], 3)

    def test_newer_values_replace_a_day(self):
        wst.store_days(self.root, ROWS)
        c = wst.store_days(self.root, [{"date": "2026-11-02", "resting_hr": 52, "hrv_rmssd": 40.0}])
        self.assertEqual(c["updated"], 1)
        self.assertEqual(wst.load_days(self.root, "2026-11-02")[0]["hrv_rmssd"], 40.0)

    def test_load_window_and_bad_rows(self):
        wst.store_days(self.root, ROWS + [{"date": "2026-13-01"}, {"resting_hr": 50}])
        self.assertEqual([r["date"] for r in wst.load_days(self.root, "2026-11-01", "2026-11-01")], ["2026-11-01"])
        self.assertEqual(wst.last_day(self.root), "2026-11-02")
        self.assertEqual(wst.default_window(date(2026, 11, 30)), ("2026-09-22", "2026-11-30"))

    def test_needs_workspace(self):
        with self.assertRaises(wst.WellnessError):
            wst.wellness_dir(self.root.parent / "none")

    def test_cli(self):
        wst.store_days(self.root, ROWS)
        env = {**os.environ, "CLAUDE_COACH_HOME": str(self.root)}
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "wellness_store.py"), "list",
                            "--since", "2026-11-01"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(json.loads(r.stdout)), 2)


if __name__ == "__main__":
    unittest.main()
