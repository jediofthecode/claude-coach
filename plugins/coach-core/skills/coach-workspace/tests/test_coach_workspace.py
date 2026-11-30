import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import coach_workspace as cw  # noqa: E402

SCRIPT = ROOT / "scripts" / "coach_workspace.py"


class ResolveTest(unittest.TestCase):
    home = pathlib.Path("/home/pat")

    def test_env_override_wins(self):
        p, how = cw.resolve({"CLAUDE_COACH_HOME": "/sync/coach", "APPDATA": "C:/x"}, "Windows", self.home)
        self.assertEqual((p, how), (pathlib.Path("/sync/coach"), "CLAUDE_COACH_HOME"))

    def test_env_override_expands_home(self):
        p, _ = cw.resolve({"CLAUDE_COACH_HOME": "~/iCloud/coach"}, "Darwin", self.home)
        self.assertNotIn("~", str(p))

    def test_macos_and_linux_default(self):
        for system in ("Darwin", "Linux"):
            p, _ = cw.resolve({}, system, self.home)
            self.assertEqual(p, self.home / ".claude-coach")

    def test_windows_default(self):
        p, how = cw.resolve({"APPDATA": "C:/Users/pat/AppData/Roaming"}, "Windows", self.home)
        self.assertEqual(p, pathlib.Path("C:/Users/pat/AppData/Roaming") / "claude-coach")
        self.assertIn("APPDATA", how)
        p, _ = cw.resolve({}, "Windows", self.home)
        self.assertEqual(p, self.home / "AppData" / "Roaming" / "claude-coach")


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp()) / "coach"

    def test_init_is_idempotent(self):
        self.assertTrue(cw.init(self.root))
        self.assertEqual(cw.init(self.root), [])
        for d in cw.DIRS:
            self.assertTrue((self.root / d).is_dir())

    def test_operations_need_init(self):
        with self.assertRaises(cw.WorkspaceError):
            cw.read_profile(self.root)

    def test_profile_first_write_and_change_check(self):
        cw.init(self.root)
        text, fp = cw.read_profile(self.root)
        self.assertEqual((text, fp), (None, "new"))
        fp1 = cw.write_profile(self.root, "name: A\n", "new")
        # writing with a stale fingerprint fails (another session changed it)
        with self.assertRaises(cw.WorkspaceError):
            cw.write_profile(self.root, "name: B\n", "new")
        fp2 = cw.write_profile(self.root, "name: B\n", fp1, now=datetime(2026, 12, 1, 9, 0, 0))
        self.assertNotEqual(fp1, fp2)
        self.assertEqual(cw.read_profile(self.root), ("name: B\n", fp2))
        backups = list((self.root / "history").iterdir())
        self.assertEqual([b.read_text() for b in backups], ["name: A\n"])

    def test_unchanged_profile_makes_no_backup(self):
        cw.init(self.root)
        fp = cw.write_profile(self.root, "x: 1\n", "new")
        self.assertEqual(cw.write_profile(self.root, "x: 1\n", fp), fp)
        self.assertEqual(list((self.root / "history").iterdir()), [])

    def test_backups_never_collide(self):
        cw.init(self.root)
        fp = cw.write_profile(self.root, "v: 1\n", "new")
        t = datetime(2026, 12, 1, 9, 0, 0)
        fp = cw.write_profile(self.root, "v: 2\n", fp, now=t)
        cw.write_profile(self.root, "v: 3\n", fp, now=t)
        self.assertEqual(len(list((self.root / "history").iterdir())), 2)

    def test_entries_never_overwrite_and_sort_by_revision(self):
        cw.init(self.root)
        a = cw.new_entry(self.root, "plans", "2026-W49", "first")
        b = cw.new_entry(self.root, "plans", "2026-W49", "second")
        c = cw.new_entry(self.root, "plans", "2026-W50", "next week")
        self.assertEqual((a.name, b.name, c.name), ("2026-W49.md", "2026-W49.r2.md", "2026-W50.md"))
        self.assertEqual(a.read_text(), "first")
        self.assertEqual(cw.latest(self.root, "plans").name, "2026-W50.md")
        for i in range(3, 12):  # 9 more revisions: r2 .. r10
            cw.new_entry(self.root, "plans", "2026-W50", f"rev {i}")
        self.assertEqual(cw.latest(self.root, "plans").name, "2026-W50.r10.md")  # r10 after r9

    def test_entry_keys_validated(self):
        cw.init(self.root)
        with self.assertRaises(cw.WorkspaceError):
            cw.new_entry(self.root, "plans", "2026-12-01", "x")
        with self.assertRaises(cw.WorkspaceError):
            cw.new_entry(self.root, "adjustments", "2026-W49", "x")
        with self.assertRaises(cw.WorkspaceError):
            cw.new_entry(self.root, "adjustments", "2026-02-30", "x")
        self.assertEqual(cw.new_entry(self.root, "adjustments", "2026-12-02", "ill").name, "2026-12-02.md")

    def test_sync_conflicts_detected(self):
        cw.init(self.root)
        cw.write_profile(self.root, "a: 1\n", "new")
        for name in ["athlete (conflicted copy 2026-12-01).yaml", "athlete 2.yaml",
                     "athlete-MACBOOK.yaml", "athlete (1).yaml", "notes.yaml"]:
            (self.root / name).write_text("x")
        self.assertEqual(len(cw.conflicts(self.root)), 4)
        self.assertNotIn("notes.yaml", cw.conflicts(self.root))
        self.assertEqual(len(cw.status(self.root)["sync_conflicts"]), 4)

    def test_status(self):
        s = cw.status(self.root)
        self.assertFalse(s["exists"])
        cw.init(self.root)
        cw.new_entry(self.root, "reviews", "2026-W48", "r")
        (self.root / "data" / "i12345_activities.csv").write_text("id\n")
        s = cw.status(self.root)
        self.assertEqual(s["reviews"], {"count": 1, "latest": "2026-W48.md"})
        self.assertEqual(s["plans"]["latest"], None)
        self.assertEqual(s["data_files"], ["i12345_activities.csv"])
        self.assertEqual(s["activities"], {"count": 0, "latest": None})
        d = self.root / "activities" / "2026" / "11"
        d.mkdir(parents=True)
        (d / "2026-11-30T121049_intervalsicu-1.json").write_text("{}")
        self.assertEqual(cw.status(self.root)["activities"], {"count": 1, "latest": "2026-11-30"})
        self.assertFalse(s["profile"]["exists"])

    def test_drafts_are_separate_from_plans(self):
        cw.init(self.root)
        cw.new_entry(self.root, "plans", "2026-W48", "agreed")
        cw.new_entry(self.root, "drafts", "2026-W49", "proposed")
        self.assertEqual(cw.latest(self.root, "plans").name, "2026-W48.md")
        self.assertEqual(cw.status(self.root)["drafts"], {"count": 1, "latest": "2026-W49.md"})

    def test_drafts_folder_made_for_older_workspaces(self):
        cw.init(self.root)
        (self.root / "drafts").rmdir()
        self.assertEqual(cw.new_entry(self.root, "drafts", "2026-W49", "x").name, "2026-W49.md")

    def test_weekly_run_on_sunday(self):
        cw.init(self.root)
        r = cw.weekly_run(self.root, date(2026, 11, 29))  # Sunday of 2026-W48
        self.assertEqual((r["review_week"], r["plan_week"]), ("2026-W48", "2026-W49"))
        self.assertEqual((r["days_late"], r["plan_week_started"], r["plan_week_starts"]), (0, False, "2026-11-30"))
        self.assertTrue(r["do_review"] and r["do_draft"])

    def test_weekly_run_late_covers_the_same_weeks(self):
        cw.init(self.root)
        for d in (date(2026, 11, 30), date(2026, 12, 2), date(2026, 12, 5)):
            r = cw.weekly_run(self.root, d)
            self.assertEqual((r["review_week"], r["plan_week"]), ("2026-W48", "2026-W49"), d)
            self.assertTrue(r["plan_week_started"])
        self.assertEqual(cw.weekly_run(self.root, date(2026, 12, 2))["days_late"], 3)
        # across the year end: Sunday 2027-01-03 ends 2026-W53
        r = cw.weekly_run(self.root, date(2027, 1, 3))
        self.assertEqual((r["review_week"], r["plan_week"]), ("2026-W53", "2027-W01"))

    def test_weekly_run_skips_what_is_done(self):
        cw.init(self.root)
        sunday = date(2026, 11, 29)
        cw.new_entry(self.root, "reviews", "2026-W48", "r")
        r = cw.weekly_run(self.root, sunday)
        self.assertEqual((r["do_review"], r["review"], r["do_draft"]), (False, "2026-W48.md", True))
        cw.new_entry(self.root, "drafts", "2026-W49", "d")
        self.assertFalse(cw.weekly_run(self.root, sunday)["do_draft"])
        # an agreed plan (athlete already ran /coach-week) also stops a draft
        other = pathlib.Path(tempfile.mkdtemp()) / "c2"
        cw.init(other)
        cw.new_entry(other, "plans", "2026-W49", "agreed")
        r = cw.weekly_run(other, sunday)
        self.assertEqual((r["do_review"], r["do_draft"], r["plan"]), (True, False, "2026-W49.md"))
        # entries for other weeks don't count
        cw.new_entry(other, "reviews", "2026-W47", "old")
        self.assertTrue(cw.weekly_run(other, sunday)["do_review"])

    def test_iso_week(self):
        self.assertEqual(cw.iso_week(date(2026, 11, 30)), "2026-W49")
        self.assertEqual(cw.iso_week(date(2027, 1, 1)), "2026-W53")


class CliTest(unittest.TestCase):
    def run_cli(self, *args, ok=True):
        env = {**os.environ, "CLAUDE_COACH_HOME": self.root}
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, env=env)
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def setUp(self):
        self.root = str(pathlib.Path(tempfile.mkdtemp()) / "synced" / "coach")

    def test_round_trip(self):
        self.assertIn("CLAUDE_COACH_HOME", self.run_cli("path").stdout)
        self.run_cli("init")
        r = self.run_cli("read-profile")
        self.assertIn("fingerprint: new", r.stderr)
        f = pathlib.Path(self.root) / "draft.yaml"
        f.write_text("name: P\n")
        self.assertIn("saved", self.run_cli("write-profile", str(f), "--expect", "new").stdout)
        bad = self.run_cli("write-profile", str(f), "--expect", "new", ok=False)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("changed since it was read", bad.stderr)
        plan = pathlib.Path(self.root) / "plan.md"
        plan.write_text("| Day |")
        out = self.run_cli("new-entry", "plans", str(plan), "--week", "2026-W49").stdout
        self.assertTrue(out.strip().endswith("2026-W49.md"))
        self.assertEqual(self.run_cli("latest", "plans").stdout, "| Day |")
        st = json.loads(self.run_cli("status").stdout)
        self.assertTrue(st["profile"]["exists"])
        self.assertEqual(self.run_cli("week", "--date", "2026-11-30", "--next").stdout.strip(), "2026-W50")

    def test_weekly_run_cli(self):
        self.run_cli("init")
        r = json.loads(self.run_cli("weekly-run", "--date", "2026-11-29").stdout)
        self.assertEqual(r["plan_week"], "2026-W49")
        self.assertIn("YYYY-MM-DD", self.run_cli("weekly-run", "--date", "2026-W49", ok=False).stderr)

    def test_latest_when_empty(self):
        self.run_cli("init")
        r = self.run_cli("latest", "reviews", ok=False)
        self.assertIn("no reviews yet", r.stderr)


if __name__ == "__main__":
    unittest.main()
