import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import activity_store as st  # noqa: E402
import coach_data_mcp as cd  # noqa: E402
import coach_workspace as ws  # noqa: E402
import wellness_store as wst  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "intervals_activities_sample.csv"
SERVER = ROOT / "scripts" / "coach_data_mcp.py"
PLAN = """# Plan 2027-W01

## Sessions
```json
[
  {"date": "2027-01-04", "sport": "cycling", "family": "endurance", "priority": "key", "minutes": 90},
  {"date": "2027-01-06", "sport": "cycling", "family": "sweet_spot", "priority": "key", "minutes": 60},
  {"date": "2027-01-07", "sport": "running", "family": "easy", "priority": "supporting", "minutes": 50},
  {"date": "2027-01-08", "sport": "cycling", "family": "recovery", "priority": "optional", "minutes": 45},
  {"date": "2027-01-09", "sport": "cycling", "family": "endurance", "priority": "key", "minutes": 240}
]
```
"""


def payload(r):
    assert not r.get("isError"), r["content"][0]["text"]
    return json.loads(r["content"][0]["text"])


class CoachDataTest(unittest.TestCase):
    def setUp(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.root, self.cache = tmp / "coach", tmp / "cache"
        ws.init(self.root)
        recs, _, _ = st.from_csv(str(FIX))
        st.store_records(self.root, recs, FIX.name)
        ws.new_entry(self.root, "plans", "2027-W01", PLAN)
        days = [{"date": str(date(2027, 1, 12) - timedelta(days=i)), "hrv_rmssd": 50 + (i % 5) - 2,
                 "resting_hr": 50 + (i % 3) - 1, "sleep_h": 7.5} for i in range(70)]
        wst.store_days(self.root, days)
        self.srv = cd.Server(lambda: self.root, self.cache, lambda: date(2027, 1, 12))

    def call(self, name, **args):
        return self.srv.call_tool(name, args)

    def test_overview(self):
        o = payload(self.call("workspace_overview", week="2027-W01"))
        self.assertTrue(o["plan_for_week"].endswith("plans/2027-W01.md"))
        self.assertEqual(o["activities"], {"count": 6, "first": "2027-01-04", "last": "2027-01-12"})
        self.assertEqual(o["wellness"]["days"], 70)

    def test_compliance_uses_latest_revision(self):
        r = payload(self.call("compliance", week="2027-W01"))
        st_ = {x["date"]: x["status"] for x in r["sessions"]}
        self.assertEqual(st_, {"2027-01-04": "done", "2027-01-06": "done", "2027-01-07": "done",
                               "2027-01-08": "missed", "2027-01-09": "done"})
        self.assertEqual(r["summary"]["extra_sessions"], 1)  # the gym session wasn't planned
        ws.new_entry(self.root, "plans", "2027-W01", PLAN.replace('"minutes": 45}', '"minutes": 45},\n'
                     '  {"date": "2027-01-05", "sport": "strength", "family": "gym", "minutes": 50}'))
        r = payload(self.call("compliance", week="2027-W01"))
        self.assertEqual((r["plan"], r["summary"]["extra_sessions"]), ("2027-W01.r2.md", 0))

    def test_training_summary_matches_the_csv_script(self):
        s = payload(self.call("training_summary", weeks=3))
        self.assertEqual(len(s["weeks"]), 3)
        self.assertEqual(s["weeks"][1]["total_load"], 65 + 9 + 72 + 45 + 190)
        self.assertNotIn("activities", s["weeks"][1])
        full = payload(self.call("training_summary", weeks=3, include_activities=True))
        self.assertEqual(len(full["weeks"][1]["activities"]), 5)

    def test_wellness_trends_and_activities(self):
        t = payload(self.call("wellness_trends"))
        self.assertEqual(t["week"], ["2027-01-06", "2027-01-12"])
        self.assertNotEqual(t["hrv"]["status"], "insufficient data")
        acts = payload(self.call("activities", since="2027-01-09", sport="cycling"))
        self.assertEqual([a["start"][:10] for a in acts], ["2027-01-09", "2027-01-12"])
        self.assertNotIn("extra", acts[0])

    def test_errors(self):
        self.assertTrue(self.call("compliance", week="2027-W09")["isError"])
        self.assertTrue(self.call("activities", since="2027-13-01")["isError"])
        srv = cd.Server(lambda: self.root.parent / "none", self.cache)
        self.assertTrue(srv.call_tool("workspace_overview", {})["isError"])

    def test_tools_never_write_the_workspace(self):
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        for name, args in (("workspace_overview", {"week": "2027-W01"}), ("training_summary", {}),
                           ("compliance", {"week": "2027-W01"}), ("wellness_trends", {}),
                           ("activities", {"since": "2027-01-01"})):
            payload(self.call(name, **args))
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.root.rglob("*")}, before)

    def test_every_tool_is_read_only(self):
        for t in cd.TOOLS:
            self.assertTrue(t["annotations"]["readOnlyHint"], t["name"])


class ProtocolTest(unittest.TestCase):
    def test_handshake_and_list(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        ws.init(tmp / "coach")
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "workspace_overview"}}]
        env = {**os.environ, "CLAUDE_COACH_HOME": str(tmp / "coach"), "XDG_CACHE_HOME": str(tmp / "cache"),
               "HOME": str(tmp)}
        r = subprocess.run([sys.executable, "-I", str(SERVER)], input="\n".join(map(json.dumps, msgs)) + "\n",
                           capture_output=True, text=True, env=env, timeout=30)
        out = [json.loads(l) for l in r.stdout.splitlines()]
        self.assertEqual([m["id"] for m in out], [1, 2, 3], r.stderr)
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "claude-coach-data")
        self.assertEqual(len(out[1]["result"]["tools"]), 5)
        self.assertFalse(out[2]["result"].get("isError"), out[2])


if __name__ == "__main__":
    unittest.main()


class AnalystAgentTest(unittest.TestCase):
    """The training-analyst agent must stay read-only: only read tools allowed, every write tool denied."""

    def setUp(self):
        text = (ROOT.parents[1] / "agents" / "training-analyst.md").read_text()
        _, fm, self.body = text.split("---", 2)
        self.meta = {}
        for line in fm.strip().splitlines():
            k, _, v = line.partition(":")
            self.meta[k.strip()] = v.strip()
        self.allowed = [t.strip() for t in self.meta["tools"].split(",")]
        self.denied = [t.strip() for t in self.meta["disallowedTools"].split(",")]
        sys.path.insert(0, str(ROOT.parent / "intervals-icu" / "scripts"))
        import icu_mcp
        self.servers = {"coach-data": cd.TOOLS, "intervals-icu": icu_mcp.TOOLS}

    def tool(self, full):
        _, rest = full.split("mcp__plugin_coach-core_", 1)
        server, name = rest.split("__", 1)
        return next(t for t in self.servers[server] if t["name"] == name)

    def test_frontmatter(self):
        self.assertEqual(self.meta["name"], "training-analyst")
        self.assertEqual(self.meta["model"], "sonnet")
        self.assertLessEqual(len(self.meta["description"]), 250)

    def test_only_read_tools_allowed(self):
        builtin_write = {"Write", "Edit", "NotebookEdit", "Bash"}
        for t in self.allowed:
            self.assertNotIn(t, builtin_write)
            if t.startswith("mcp__"):
                self.assertTrue(self.tool(t)["annotations"]["readOnlyHint"], t)

    def test_every_write_tool_denied(self):
        for server, tools in self.servers.items():
            for t in tools:
                full = f"mcp__plugin_coach-core_{server}__{t['name']}"
                if not t["annotations"]["readOnlyHint"]:
                    self.assertIn(full, self.denied)
                    self.assertNotIn(full, self.allowed)
        for t in ("Write", "Edit", "Bash"):
            self.assertIn(t, self.denied)

    def test_never_addresses_the_athlete(self):
        self.assertIn("to the coach only", self.body)
        self.assertIn("never address", self.body.lower())
