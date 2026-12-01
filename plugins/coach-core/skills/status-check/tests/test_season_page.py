import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import season_page as sp  # noqa: E402

SCRIPT = ROOT / "scripts" / "season_page.py"

SEASON = {
    "events": [
        {"name": "Spring classic", "date": "2027-04-10", "priority": "B", "target": "top half"},
        {"name": "Gran fondo <Alps>", "date": "2027-06-13", "priority": "A"},
        {"name": "Holiday", "date": "2026-12-20", "end": "2027-01-03", "priority": "constraint"},
        {"name": "Last year's race", "date": "2026-09-01", "priority": "A"},
    ],
    "phases": [
        {"name": "base", "start": "2026-11-02", "end": "2027-01-31", "block_pattern": "3+1",
         "targets": ["4h Z2 ride"], "notes": "steady"},
        {"name": "build", "start": "2027-02-01", "end": "2027-05-02", "block_pattern": "3+1"},
        {"name": "peak", "start": "2027-05-03", "end": "2027-05-30"},
        {"name": "taper", "start": "2027-05-31", "end": "2027-06-13"},
    ],
}
SUMMARY = {
    "block": {"last_recovery_week": "2026-11-23", "recovery_due": False},
    "load_trend": {"change_pct": 6},
    "weeks": [
        {"week_start": "2026-11-09", "total_load": 400, "endurance_hours": 8.5, "kind": "load", "complete": True},
        {"week_start": "2026-11-16", "total_load": 460, "endurance_hours": 9.5, "kind": "load", "spike": True,
         "complete": True},
        {"week_start": "2026-11-23", "total_load": 250, "endurance_hours": 5.0, "kind": "recovery",
         "complete": True},
        {"week_start": "2026-11-30", "total_load": 90, "endurance_hours": 1.5, "kind": "in_progress",
         "complete": False},
    ],
}
TODAY = date(2026, 12, 1)


class ModelTest(unittest.TestCase):
    def test_where_and_countdowns(self):
        m = sp.build(SEASON, SUMMARY, TODAY)
        self.assertEqual(m["where"]["phase"]["kind"], "base")
        self.assertEqual((m["where"]["week"], m["where"]["weeks"]), (5, 13))
        self.assertEqual(m["next_a"]["name"], "Gran fondo <Alps>")
        self.assertEqual([e["name"] for e in m["upcoming"]],
                         ["Holiday", "Spring classic", "Gran fondo <Alps>"])  # past race left out
        self.assertEqual(m["phases_left_to_a"], 4)
        self.assertEqual(m["targets"], [{"metric": "4h Z2 ride"}])  # current phase's own targets

    def test_season_spans_phases_not_old_events(self):
        m = sp.build(SEASON, None, TODAY)
        self.assertEqual((m["first"], m["last"]), (date(2026, 11, 2), date(2027, 6, 13)))
        self.assertNotIn("Last year's race", [e["name"] for e in m["events"]])
        self.assertEqual(m["weeks"], [])

    def test_between_phases_and_explicit_targets(self):
        season = dict(SEASON, phases=SEASON["phases"][1:], targets=[{"metric": "FTP", "current": 280}])
        m = sp.build(season, None, TODAY)
        self.assertIsNone(m["where"])
        self.assertEqual(m["next_phase"]["kind"], "build")
        self.assertEqual(m["targets"], [{"metric": "FTP", "current": 280}])

    def test_goal_without_events(self):
        season = {"goal": {"type": "general", "description": "Stay fit through winter", "date": "2027-02-28"},
                  "phases": [{"name": "maintenance", "start": "2026-11-30", "end": "2027-02-28",
                              "block_pattern": "2+1"}]}
        m = sp.build(season, None, TODAY)
        self.assertIsNone(m["next_a"])
        p = sp.render(m)
        self.assertIn("<b>Stay fit through winter</b><span>by 28 Feb 2027</span>", p)
        self.assertIn('class="ph ph-maintenance"', p)
        self.assertIn("No events ahead.", p)

    def test_needs_dates(self):
        with self.assertRaises(sp.PageError):
            sp.build({"phases": [{"name": "base"}], "events": [{"name": "x"}]}, None, TODAY)


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.page = sp.render(sp.build(dict(SEASON, flags=["Retest FTP"], headline="Base, week 5."),
                                       SUMMARY, TODAY))

    def test_self_contained(self):
        for bad in ("<script", "http://", "https://", "@import", "url("):
            self.assertNotIn(bad, self.page)
        self.assertIn("prefers-color-scheme:dark", self.page)
        self.assertIn('name="viewport"', self.page)

    def test_content(self):
        p = self.page
        self.assertIn("<title>Season 2026–27</title>", p)
        self.assertIn("week 5 of 13 · 3+1", p)
        self.assertIn("Gran fondo &lt;Alps&gt;", p)  # escaped
        self.assertNotIn("<Alps>", p)
        self.assertIn("in 27 weeks 5 d", p)
        self.assertIn('class="b spike"', p)
        self.assertIn('class="b recovery"', p)
        self.assertIn('class="b progress"', p)
        self.assertIn("Last load week +6% vs the one before; last recovery week 23 Nov", p)
        self.assertIn('<line class="now"', p)
        self.assertIn('class="constraint"', p)
        self.assertIn("<li>Retest FTP</li>", p)
        self.assertIn("4h Z2 ride", p)
        self.assertIn("Not medical advice", p)

    def test_without_data(self):
        p = sp.render(sp.build(SEASON, None, TODAY))
        self.assertIn("No training data yet", p)
        self.assertNotIn("<h2>Flags</h2>", p)


class CliTest(unittest.TestCase):
    def test_writes_page(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / "season.json").write_text(json.dumps(SEASON))
        (tmp / "weeks.json").write_text(json.dumps(SUMMARY))
        out = tmp / "pages" / "season.html"
        r = subprocess.run([sys.executable, str(SCRIPT), "--season", str(tmp / "season.json"),
                            "--weeks", str(tmp / "weeks.json"), "--today", "2026-12-01", "--out", str(out)],
                           capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.strip(), str(out))
        self.assertIn("Season 2026–27", out.read_text())

    def test_bad_input(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / "season.json").write_text("[]")
        r = subprocess.run([sys.executable, str(SCRIPT), "--season", str(tmp / "season.json")],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("expected a JSON object", r.stderr)


if __name__ == "__main__":
    unittest.main()
