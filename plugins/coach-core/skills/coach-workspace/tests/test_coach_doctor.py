import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import coach_doctor as doc  # noqa: E402
import coach_workspace as ws  # noqa: E402

SCRIPT = ROOT / "scripts" / "coach_doctor.py"
TODAY = date(2026, 12, 2)  # Wednesday of 2026-W49
PROFILE = """health:
  cleared_by_doctor: true
goal:
  type: general
sports:
  cycling: {experience: intermediate}
availability:
  hours_per_week: 6
"""


def by_name(results):
    return {r["check"]: r for r in results}


class Base(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp())
        self.root = self.home / ".claude-coach"

    def run_checks(self, env=None):
        return by_name(doc.run_checks(env=env or {}, home=self.home, today=TODAY, system="Darwin"))

    def workspace(self, profile=PROFILE):
        ws.init(self.root)
        if profile is not None:
            (self.root / "athlete.yaml").write_text(profile)

    def activity(self, day: str):
        d = self.root / "activities" / day[:4] / day[5:7]
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{day}T090000_intervalsicu-1.json").write_text("{}")


class WorkspaceTest(Base):
    def test_no_workspace_fails_with_setup_fix(self):
        r = self.run_checks()
        self.assertEqual(r["workspace"]["status"], "fail")
        self.assertIn("/coach-setup", r["workspace"]["fix"])
        self.assertNotIn("profile", r)

    def test_healthy_workspace(self):
        self.workspace()
        self.activity("2026-11-30")
        ws.new_entry(self.root, "plans", "2026-W49", "plan")
        r = self.run_checks()
        for name in ("python", "workspace", "profile", "activities", "weekly"):
            self.assertEqual(r[name]["status"], "ok", name)
        self.assertNotIn("fix", r["profile"])
        self.assertNotIn("sync_conflicts", r)

    def test_missing_profile_and_sections(self):
        self.workspace(profile=None)
        self.assertEqual(self.run_checks()["profile"]["status"], "fail")
        (self.root / "athlete.yaml").write_text("health:\n  cleared_by_doctor: true\n")
        r = self.run_checks()["profile"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("goal, sports, availability", r["message"])

    def test_not_cleared(self):
        self.workspace(PROFILE.replace("true", "false"))
        r = self.run_checks()["profile"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("clearance", r["message"])

    def test_sync_conflict_fails(self):
        self.workspace()
        (self.root / "athlete 2.yaml").write_text(PROFILE)
        r = self.run_checks()["sync_conflicts"]
        self.assertEqual(r["status"], "fail")
        self.assertIn("athlete 2.yaml", r["message"])

    def test_stale_and_missing_activities(self):
        self.workspace()
        self.assertEqual(self.run_checks()["activities"]["status"], "warn")
        self.activity("2026-11-20")
        r = self.run_checks()["activities"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("12 days old", r["message"])

    def test_weekly_states(self):
        self.workspace()
        r = self.run_checks()["weekly"]
        self.assertEqual(r["status"], "info")
        self.assertIn("/coach-week", r["fix"])
        ws.new_entry(self.root, "drafts", "2026-W49", "draft")
        self.assertIn("drafted", self.run_checks()["weekly"]["message"])


class EnvTest(Base):
    def test_key_in_zshrc_warns_without_printing_it(self):
        self.workspace()
        (self.home / ".zshrc").write_text('export PATH=/x\nexport INTERVALS_ICU_API_KEY="s3cr3t-value"\n')
        results = doc.run_checks(env={}, home=self.home, today=TODAY, system="Darwin")
        r = by_name(results)["intervals_key_env"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("~/.zshrc", r["message"])
        self.assertIn("/plugin configure coach-core", r["fix"])
        self.assertNotIn("s3cr3t", json.dumps(results) + doc.to_text(results))

    def test_commented_or_empty_key_ignored(self):
        (self.home / ".zshrc").write_text('# export INTERVALS_ICU_API_KEY=old\nexport INTERVALS_ICU_API_KEY=\n')
        self.assertNotIn("intervals_key_env", self.run_checks())

    def test_key_in_settings_json_warns(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "settings.json").write_text(
            json.dumps({"env": {"INTERVALS_ICU_API_KEY": "abc"}}))
        r = self.run_checks()["intervals_key_settings"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("credential store", r["fix"])

    def test_workspace_home_only_in_shell(self):
        (self.home / ".zshrc").write_text('export CLAUDE_COACH_HOME="$HOME/Sync/coach"\n')
        r = self.run_checks()["workspace_env"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("settings.json", r["fix"])

    def test_workspace_home_matching_and_differing(self):
        (self.home / ".zshrc").write_text('export CLAUDE_COACH_HOME="$HOME/Sync/coach"\n')
        (self.home / ".claude").mkdir()
        sj = self.home / ".claude" / "settings.json"
        sj.write_text(json.dumps({"env": {"CLAUDE_COACH_HOME": str(self.home / "Sync" / "coach")}}))
        self.assertEqual(self.run_checks()["workspace_env"]["status"], "ok")
        sj.write_text(json.dumps({"env": {"CLAUDE_COACH_HOME": "/elsewhere"}}))
        r = self.run_checks()["workspace_env"]
        self.assertEqual(r["status"], "warn")
        self.assertIn("differs", r["message"])

    def test_fish_and_bash_profiles(self):
        (self.home / ".config" / "fish").mkdir(parents=True)
        (self.home / ".config" / "fish" / "config.fish").write_text("set -gx INTERVALS_ICU_API_KEY k\n")
        (self.home / ".bash_profile").write_text("INTERVALS_ICU_API_KEY=k\n")
        msg = self.run_checks()["intervals_key_env"]["message"]
        self.assertIn("~/.config/fish/config.fish", msg)
        self.assertIn("~/.bash_profile", msg)

    def test_unreadable_settings_ignored(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "settings.json").write_text("{not json")
        self.assertNotIn("intervals_key_settings", self.run_checks())


class PythonTest(unittest.TestCase):
    def test_old_python_fails(self):
        r = doc.check_python((3, 8, 10))
        self.assertEqual(r["status"], "fail")
        self.assertIn("3.9", r["fix"])
        self.assertEqual(doc.check_python((3, 12, 1))["status"], "ok")


class CliTest(Base):
    def test_exit_code_and_json(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "--format", "json", "--date", "2026-12-02"],
                           capture_output=True, text=True,
                           env={"HOME": str(self.home), "CLAUDE_COACH_HOME": str(self.root)})
        self.assertEqual(p.returncode, 1)  # no workspace yet
        self.assertEqual(by_name(json.loads(p.stdout))["workspace"]["status"], "fail")
        self.workspace()
        p = subprocess.run([sys.executable, str(SCRIPT), "--date", "2026-12-02"],
                           capture_output=True, text=True,
                           env={"HOME": str(self.home), "CLAUDE_COACH_HOME": str(self.root)})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("0 to fix", p.stdout)


if __name__ == "__main__":
    unittest.main()
