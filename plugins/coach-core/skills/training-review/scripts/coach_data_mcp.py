#!/usr/bin/env python3
"""Read-only MCP server (stdio) over the coach workspace. Stdlib only.

The coach's own analysis tools: the training-analyst agent uses them instead of a
shell, so it can read and compute but never write. Every tool here only reads the
workspace (the activity store's local index cache is the one thing it may refresh).

Environment: CLAUDE_COACH_HOME (same rules as coach_workspace.py).

Tools: workspace_overview, training_summary, compliance, wellness_trends, activities.
"""
from __future__ import annotations

import os
import pathlib
import re
import sys
import tempfile
from datetime import date, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import activity_store as store  # noqa: E402
import coach_workspace as ws  # noqa: E402
import compliance as cp  # noqa: E402
import intervals_csv as icsv  # noqa: E402
import wellness_store as wst  # noqa: E402
import wellness_trends as wt  # noqa: E402
from mcp_stdio import StdioServer, ToolError  # noqa: E402

DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "YYYY-MM-DD"}
WEEK = {"type": "string", "pattern": r"^\d{4}-W\d{2}$", "description": "ISO week, e.g. 2026-W49"}
RO = {"readOnlyHint": True, "openWorldHint": False}

TOOLS = [
    {"name": "workspace_overview",
     "description": "Paths and status of the coach workspace: profile, latest plans/reviews/adjustments, "
                    "activity and wellness coverage. Start here, then Read the files you need.",
     "inputSchema": {"type": "object", "properties": {"week": WEEK}, "additionalProperties": False},
     "annotations": {"title": "Workspace overview", **RO}},
    {"name": "training_summary",
     "description": "Weekly training blocks from the activity store (intervals_csv.py): load and time per "
                    "sport, load / recovery weeks, spikes over 10%, running ramp, block position. Per-week "
                    "activity lists only with include_activities (use the activities tool for detail).",
     "inputSchema": {"type": "object", "properties": {
         "until": DATE, "weeks": {"type": "integer", "minimum": 3, "maximum": 26, "default": 8},
         "block_pattern": {"type": "string", "pattern": r"^\d\+\d$", "default": "3+1"},
         "running_limit_pct": {"type": "number", "default": 10},
         "include_activities": {"type": "boolean", "default": False}}, "additionalProperties": False},
     "annotations": {"title": "Training summary", **RO}},
    {"name": "compliance",
     "description": "Planned vs done for a week: the latest plan revision's Sessions block against the "
                    "activity store (done / moved / missed / extra, minutes and load).",
     "inputSchema": {"type": "object", "properties": {"week": WEEK}, "required": ["week"],
                     "additionalProperties": False},
     "annotations": {"title": "Compliance", **RO}},
    {"name": "wellness_trends",
     "description": "HRV, resting HR and sleep for the 7 days to `until` against the athlete's 60-day "
                    "baseline (normal range = mean ± 0.5 SD, Plews et al.), with flags.",
     "inputSchema": {"type": "object", "properties": {"until": DATE}, "additionalProperties": False},
     "annotations": {"title": "Wellness trends", **RO}},
    {"name": "activities",
     "description": "Stored activities in a date range (counted once across sources), for progression "
                    "and threshold evidence: name, type, minutes, NP, IF, load, HR.",
     "inputSchema": {"type": "object", "properties": {
         "since": DATE, "until": DATE, "sport": {"type": "string", "enum": ["cycling", "running", "other"]}},
         "required": ["since"], "additionalProperties": False},
     "annotations": {"title": "Activities", **RO}},
]


def _date(args, key, default=None):
    v = args.get(key)
    if v in (None, ""):
        return default
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
        raise ToolError(f"{key} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise ToolError(f"{key} is not a real date: {v}") from None


def latest_plan(root: pathlib.Path, week: str) -> pathlib.Path | None:
    plans = [p for p in ws.entries(root, "plans") if p.name.split(".")[0] == week]
    return plans[-1] if plans else None


class Server(StdioServer):
    SERVER = {"name": "claude-coach-data", "version": "0.7.4"}
    INSTRUCTIONS = ("Read-only analysis of the claude-coach workspace (activities, wellness, plans), "
                    "used by the coach's training-analyst agent.")
    TOOLS = TOOLS
    EXPECTED_ERRORS = (store.StoreError, ws.WorkspaceError, wst.WellnessError, cp.ComplianceError)

    def __init__(self, workspace=None, cache=None, today=None):
        self._workspace = workspace or (lambda: ws.resolve()[0])
        self._cache = cache
        self._today = today or date.today

    def _root(self) -> pathlib.Path:
        root = self._workspace()
        if not (root / "plans").is_dir():
            raise ToolError(f"no coach workspace at {root}")
        return root

    def _rows(self, root, since=None, until=None, sport=None):
        return store.query(store.open_index(root, self._cache), since, until, sport)

    def workspace_overview(self, args):
        root = self._root()
        st = ws.status(root)
        out = {"workspace": str(root), "profile": str(root / ws.PROFILE) if st["profile"]["exists"] else None,
               "current_week": st["current_week"], "sync_conflicts": st["sync_conflicts"],
               "data_files_not_imported_yet": store.data_file_status(root)["not_imported"]}
        for kind in ("plans", "reviews", "adjustments"):
            e = ws.entries(root, kind)
            out[kind] = [str(p) for p in e[-4:]]
        week = args.get("week")
        if week:
            p = latest_plan(root, week)
            out["plan_for_week"] = str(p) if p else None
            first, last = cp.week_bounds(week)
            out["adjustments_in_week"] = [str(p) for p in ws.entries(root, "adjustments")
                                          if first <= p.name[:10] <= last]
        rows = self._rows(root)
        out["activities"] = {"count": len(rows), "first": rows[0]["start"][:10] if rows else None,
                             "last": rows[-1]["start"][:10] if rows else None}
        days = wst.load_days(root)
        out["wellness"] = {"days": len(days), "first": days[0]["date"] if days else None,
                           "last": days[-1]["date"] if days else None}
        return out

    def training_summary(self, args):
        root = self._root()
        until = _date(args, "until", self._today())
        weeks = int(args.get("weeks") or 8)
        since = until - timedelta(weeks=weeks + 1)
        text = store.to_csv(self._rows(root, str(since), str(until)))
        fd, tmp = tempfile.mkstemp(suffix=".csv")  # system temp, never the workspace
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            rows, _, _ = icsv.load_rows(tmp)
        finally:
            os.unlink(tmp)
        s = icsv.summarise(rows, weeks, until, args.get("block_pattern") or "3+1",
                           float(args.get("running_limit_pct") or 10))
        if not args.get("include_activities"):
            for w in s["weeks"]:
                w.pop("activities", None)
        return s

    def compliance(self, args):
        root = self._root()
        week = args.get("week") or ""
        first, last = cp.week_bounds(week)
        plan = latest_plan(root, week)
        if plan is None:
            raise ToolError(f"no plan saved for {week}")
        r = cp.compare(cp.sessions_from_plan(plan.read_text(encoding="utf-8")), self._rows(root, first, last))
        return {"week": week, "plan": plan.name, **r}

    def wellness_trends(self, args):
        root = self._root()
        until = _date(args, "until", self._today())
        since, _ = wst.default_window(until)
        return wt.trends(wst.load_days(root, since, str(until)), until)

    def activities(self, args):
        root = self._root()
        since = _date(args, "since")
        until = _date(args, "until", self._today())
        keep = ("start", "type", "sport", "indoor", "name", "duration_s", "distance_m", "avg_hr", "avg_power",
                "norm_power", "intensity_factor", "load", "rpe", "ftp_setting", "source")
        return [{k: r.get(k) for k in keep if r.get(k) not in (None, "")}
                for r in self._rows(root, str(since), str(until), args.get("sport"))]


if __name__ == "__main__":
    Server().serve()
