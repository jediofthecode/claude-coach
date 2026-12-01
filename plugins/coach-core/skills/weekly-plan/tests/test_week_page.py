import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import week_page as wp  # noqa: E402

SCRIPT = ROOT / "scripts" / "week_page.py"

PLAN = """# Plan 2026-W49 (30 Nov – 6 Dec 2026)

Phase: base · Load week 2 of 3 · Planned load ~510
Check-in: feeling 3/5; Tue/Wed 1h30, Sat 3h.
Changes: Wednesday's threshold moved to Thursday.

| Day | Indoor workout (+ file) | Outdoor workout | Coach notes |
|---|---|---|---|
| Mon 30 Nov | **Z2 60'** · `W49_Mon_Z2` | Same workout, no separate outdoor version needed | Easy. |
| Tue 1 Dec | **Sweet spot 2×20'** (85') at 260–274 W · `W49_Tue_SS` | **Outdoor alternative: 5×8' on the climb** <script>x</script> | **Key.** RPE 5–6. |
| Wed 2 Dec | Rest | Rest | |
| Thu 3 Dec | **Threshold 3×10'** (75') | Same | Key. |
| Sat 5 Dec | **Long Z2 3h** | Same workout | Fuel 60–80 g/h. |
| Sun 6 Dec | Rest | Rest | |

Files: `~/.claude-coach/workouts/2026-W49/`
Not medical advice — consult a doctor about any health concern.

## Sessions
```json
[
  {"date": "2026-11-30", "sport": "cycling", "family": "endurance", "priority": "supporting", "minutes": 60},
  {"date": "2026-12-01", "sport": "cycling", "family": "sweet_spot", "priority": "key", "minutes": 85},
  {"date": "2026-12-03", "sport": "cycling", "family": "threshold", "priority": "key", "minutes": 75},
  {"date": "2026-12-05", "sport": "cycling", "family": "endurance", "priority": "supporting", "minutes": 180}
]
```
"""


def act(day, minutes, sport="cycling", **kw):
    return {"start": f"{day}T12:00:00", "sport": sport, "type": "Ride", "duration_s": minutes * 60,
            "name": kw.pop("name", "ride"), "source": "intervals.icu", "source_id": day, **kw}


class ParseTest(unittest.TestCase):
    def test_title_meta_rows_sessions(self):
        p = wp.parse_plan(PLAN)
        self.assertEqual((p["week"], p["monday"], p["draft"]), ("2026-W49", date(2026, 11, 30), False))
        self.assertEqual(list(p["meta"]), ["Phase", "Check-in", "Changes"])
        self.assertEqual([r["date"].day for r in p["rows"]], [30, 1, 2, 3, 5, 6])
        self.assertEqual(p["rows"][1]["notes"], "**Key.** RPE 5–6.")
        self.assertEqual(len(p["sessions"]), 4)
        self.assertEqual(len(p["notes"]), 2)

    def test_draft_and_missing_sessions_block(self):
        text = PLAN.replace("# Plan", "# Draft plan").split("## Sessions")[0]
        text = text.replace("Phase:", "Status: DRAFT — awaiting check-in\nPhase:")
        p = wp.parse_plan(text)
        self.assertTrue(p["draft"])
        self.assertEqual(p["sessions"], [])
        self.assertIn("DRAFT", wp.render(wp.build(p, [], [], date(2026, 11, 29))))

    def test_title_without_week_fails(self):
        with self.assertRaises(wp.PageError):
            wp.parse_plan("# My plan\n")

    def test_inline_markdown_escapes_html(self):
        self.assertEqual(wp.inline("**a** `b` *c* <script>"),
                         "<strong>a</strong> <code>b</code> <em>c</em> &lt;script&gt;")


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.plan = wp.parse_plan(PLAN)

    def model(self, acts, today, events=()):
        return wp.build(self.plan, acts, list(events), today)

    def test_statuses_mid_week(self):
        # Mon done, Tue (key) missed, Wed rest, Thu today, Fri nothing, Sat upcoming
        m = self.model([act("2026-11-30", 62)], date(2026, 12, 3))
        st = {d["date"].day: d["status"] for d in m["days"]}
        self.assertEqual(st, {30: "done", 1: "missed", 2: "rest", 3: "today", 4: "rest", 5: "upcoming", 6: "rest"})
        self.assertEqual((m["planned_min"], m["done_min"], m["planned_to_date_min"]), (400, 62, 145))

    def test_moved_session_and_future_not_missed(self):
        # Tue's sweet spot ridden on Wed: Tue shows moved, nothing later is "missed"
        m = self.model([act("2026-11-30", 60), act("2026-12-02", 85)], date(2026, 12, 2))
        st = {d["date"].day: d["status"] for d in m["days"]}
        self.assertEqual(st[1], "moved")
        self.assertEqual(st[3], "upcoming")
        self.assertEqual(m["days"][2]["done_min"], 85)  # shown on the day it was ridden

    def test_priorities_and_minutes(self):
        m = self.model([], date(2026, 11, 29))
        self.assertEqual([d["priority"] for d in m["days"]],
                         ["supporting", "key", None, "key", None, "supporting", None])
        self.assertEqual(m["days"][5]["planned_min"], 180)
        self.assertTrue(all(d["status"] in ("upcoming", "rest") for d in m["days"]))

    def test_running_and_duplicates(self):
        acts = [act("2026-11-30", 60), act("2026-11-30", 60, duplicate_of="x"), act("2026-11-30", 30, sport="other")]
        m = self.model(acts, date(2026, 12, 1))
        self.assertEqual(m["days"][0]["done_min"], 60)

    def test_events_upcoming_only_sorted(self):
        ev = [{"name": "Gran fondo", "date": "2027-06-12", "priority": "A"},
              {"name": "Old race", "date": "2026-10-01", "priority": "B"},
              {"name": "Camp", "date": "2026-12-19", "priority": "constraint"},
              {"name": "Bad", "date": "soon"}]
        m = self.model([], date(2026, 12, 1), ev)
        self.assertEqual([e["name"] for e in m["events"]], ["Camp", "Gran fondo"])


class RenderTest(unittest.TestCase):
    def page(self, today=date(2026, 12, 1), acts=(), events=()):
        return wp.render(wp.build(wp.parse_plan(PLAN), list(acts), list(events), today))

    def test_self_contained_and_escaped(self):
        h = self.page()
        self.assertNotRegex(h, r"<script|src=|href=|@import|url\(")
        self.assertIn("&lt;script&gt;", h)
        self.assertIn("<title>Week 49 · 30 Nov – 6 Dec 2026</title>", h)
        self.assertIn("prefers-color-scheme:dark", h)

    def test_today_card_and_outdoor_same(self):
        h = self.page(acts=[act("2026-11-30", 60)])
        self.assertEqual(len(re.findall(r'class="[^"]*is-today', h)), 1)
        self.assertIn("Done · 1h00", h)
        self.assertRegex(h, r'class="opt same"><h4>Outdoor</h4><p>Same workout, no separate')
        self.assertIn("<strong>Outdoor alternative: 5×8&#x27; on the climb</strong>"
                      if "&#x27;" in h else "<strong>Outdoor alternative: 5×8' on the climb</strong>", h)

    def test_countdown_wording(self):
        h = self.page(events=[{"name": "Camp", "date": "2026-12-19", "priority": "constraint"},
                              {"name": "Fondo", "date": "2027-06-12", "priority": "A"}])
        self.assertIn("in 18 days · 19 Dec", h)
        self.assertIn("in 27 weeks · 12 Jun", h)
        self.assertIn('class="race race-a"', h)

    def test_no_events_section_without_events(self):
        self.assertNotIn("Coming up", self.page())

    def test_disclaimer_always_present(self):
        text = PLAN.replace("Not medical advice — consult a doctor about any health concern.\n", "")
        h = wp.render(wp.build(wp.parse_plan(text), [], [], date(2026, 12, 1)))
        self.assertIn("Not medical advice", h)

    def test_week_outside_today_has_no_to_date_stat(self):
        self.assertNotIn("planned up to today", self.page(today=date(2026, 12, 20)))
        self.assertIn("planned up to today", self.page())


class CliTest(unittest.TestCase):
    def test_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "plan.md").write_text(PLAN)
            (d / "acts.json").write_text(json.dumps([act("2026-11-30", 60)]))
            (d / "ev.json").write_text(json.dumps([{"name": "Fondo", "date": "2027-06-12", "priority": "A"}]))
            out = d / "pages" / "2026-W49.html"
            p = subprocess.run([sys.executable, str(SCRIPT), "--plan", str(d / "plan.md"), "--activities",
                                str(d / "acts.json"), "--events", str(d / "ev.json"), "--today", "2026-12-01",
                                "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(re.search(r"Fondo", out.read_text()))

    def test_bad_plan_is_a_clean_error(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "plan.md"
            f.write_text("# nothing\n")
            p = subprocess.run([sys.executable, str(SCRIPT), "--plan", str(f)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)
            self.assertIn("ISO week", p.stderr)


if __name__ == "__main__":
    unittest.main()
