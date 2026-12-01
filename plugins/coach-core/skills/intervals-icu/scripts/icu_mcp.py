#!/usr/bin/env python3
"""MCP server (stdio) connecting the coach to intervals.icu. Stdlib only.

Started by Claude Code from the plugin's .mcp.json. Speaks newline-delimited
JSON-RPC 2.0 on stdin/stdout; logs go to stderr only.

Environment:
  INTERVALS_ICU_API_KEY      personal API key (required for every tool)
  INTERVALS_ICU_ATHLETE_ID   default "0" = the key's owner
  CLAUDE_COACH_HOME          coach workspace (same rules as coach_workspace.py)

Tools: athlete_settings, sync_activities, sync_wellness, wellness, calendar, activity_streams,
push_week, remove_coach_workouts. Writes to the calendar only ever touch events the coach
created (external_id prefix "claude-coach:"); see icu_client.coach_events_only.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import activity_store as store  # noqa: E402
import coach_workspace as ws  # noqa: E402
import icu_client as icu  # noqa: E402
import wellness_store as wst  # noqa: E402
from mcp_stdio import PROTOCOLS, StdioServer, ToolError  # noqa: E402,F401

SERVER = {"name": "claude-coach-intervals", "version": "0.8.0"}
INSTRUCTIONS = ("intervals.icu for the claude-coach plugin. Follow the intervals-icu skill: sync "
                "activities into the coach workspace before reviews, compare athlete_settings with "
                "athlete.yaml, and push a week's workouts only after the athlete approved that week.")

DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "YYYY-MM-DD (local)"}
WEEK = {"type": "string", "pattern": r"^\d{4}-W\d{2}$", "description": "ISO week, e.g. 2026-W49"}

STREAM_TYPES = ["time", "watts", "heartrate", "cadence", "velocity_smooth", "distance"]

TOOLS = [
    {"name": "athlete_settings",
     "description": "Thresholds set in intervals.icu per sport (FTP, indoor FTP, LTHR, max HR, threshold "
                    "pace) and weight. Compare with athlete.yaml: a different platform FTP skews IF and load.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
     "annotations": {"title": "intervals.icu settings", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "sync_activities",
     "description": "Import completed activities in a date range from intervals.icu into the coach "
                    "workspace's activity store. Safe to repeat; same records as the CSV import.",
     "inputSchema": {"type": "object", "properties": {"oldest": DATE, "newest": DATE},
                     "required": ["oldest"], "additionalProperties": False},
     "annotations": {"title": "Sync activities", "readOnlyHint": False, "destructiveHint": False,
                     "idempotentHint": True, "openWorldHint": True}},
    {"name": "sync_wellness",
     "description": "Store daily wellness (HRV, resting HR, sleep, readiness, CTL/ATL) from intervals.icu in "
                    "the coach workspace, for trend analysis. Without oldest: from the last stored day (or "
                    "70 days back on first use) to today. Safe to repeat.",
     "inputSchema": {"type": "object", "properties": {"oldest": DATE, "newest": DATE},
                     "additionalProperties": False},
     "annotations": {"title": "Sync wellness", "readOnlyHint": False, "destructiveHint": False,
                     "idempotentHint": True, "openWorldHint": True}},
    {"name": "wellness",
     "description": "Daily wellness from intervals.icu: resting HR, HRV, sleep, readiness, weight, "
                    "fitness (CTL) and fatigue (ATL), subjective scores.",
     "inputSchema": {"type": "object", "properties": {"oldest": DATE, "newest": DATE},
                     "required": ["oldest"], "additionalProperties": False},
     "annotations": {"title": "Wellness", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "calendar",
     "description": "Planned workouts, notes and races on the intervals.icu calendar in a date range. "
                    "coach_created marks events this coach pushed.",
     "inputSchema": {"type": "object", "properties": {
         "oldest": DATE, "newest": DATE,
         "category": {"type": "string", "description": "e.g. WORKOUT, NOTE, RACE_A; omit for all"}},
         "required": ["oldest", "newest"], "additionalProperties": False},
     "annotations": {"title": "Calendar", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "activity_streams",
     "description": "Fetch one completed activity's per-second streams (power, HR, cadence, speed) and save "
                    "them to a local file for session-review. Give activity_id, or date (+ sport) to pick the "
                    "day's activity; several matches are listed to choose from. Returns the file path, not the data.",
     "inputSchema": {"type": "object", "properties": {
         "activity_id": {"type": "string", "description": "intervals.icu activity id (activity store source_id)"},
         "date": DATE,
         "sport": {"type": "string", "enum": ["cycling", "running"]}},
         "additionalProperties": False},
     "annotations": {"title": "Activity streams", "readOnlyHint": False, "destructiveHint": False,
                     "idempotentHint": True, "openWorldHint": True}},
    {"name": "push_week",
     "description": "Put an approved week's workouts on the intervals.icu calendar from exported files "
                    "(.zwo/.fit/.erg/.mrc in workouts/). One event per session, the other version "
                    "(indoor/outdoor) in its notes. Re-pushing updates; replace (default) removes "
                    "coach workouts dropped from the week. Swap a day: push the other version with "
                    "replaces, replace=false. Never touches events the coach didn't create.",
     "inputSchema": {"type": "object", "properties": {
         "week": WEEK,
         "replace": {"type": "boolean", "default": True},
         "workouts": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {
             "date": DATE,
             "file": {"type": "string", "description": "path to the exported workout file"},
             "name": {"type": "string"},
             "type": {"type": "string", "description": "intervals.icu type: Ride, VirtualRide, Run, ..."},
             "indoor": {"type": "boolean"},
             "description": {"type": "string", "description": "coach notes shown with the workout"},
             "other_version": {"type": "string", "description": "the day's other version in one or two "
                               "lines (outdoor version of an indoor ride, or the indoor one of an outdoor "
                               "ride), shown under the coach notes so the athlete can choose on the day"},
             "replaces": {"type": "string", "description": "file name of the coach workout this one swaps "
                          "out in the same week (indoor <-> outdoor swap); that workout is removed"},
             "minutes": {"type": "number"},
             "load": {"type": "number", "description": "planned load"}},
             "required": ["date", "file"], "additionalProperties": False}}},
         "required": ["week", "workouts"], "additionalProperties": False},
     "annotations": {"title": "Push week to calendar", "readOnlyHint": False, "destructiveHint": True,
                     "idempotentHint": True, "openWorldHint": True}},
    {"name": "remove_coach_workouts",
     "description": "Remove workouts the coach pushed, for a week or by event id. Refuses events the "
                    "coach didn't create.",
     "inputSchema": {"type": "object", "properties": {
         "week": WEEK, "event_ids": {"type": "array", "items": {"type": ["integer", "string"]}}},
         "additionalProperties": False},
     "annotations": {"title": "Remove coach workouts", "readOnlyHint": False, "destructiveHint": True,
                     "idempotentHint": True, "openWorldHint": True}},
]


def _date(args, key, required=True):
    v = args.get(key)
    if v in (None, ""):
        if required:
            raise ToolError(f"{key} is required (YYYY-MM-DD)")
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
        raise ToolError(f"{key} must be YYYY-MM-DD, got {v!r}")
    try:
        date.fromisoformat(v)
    except ValueError:
        raise ToolError(f"{key} is not a real date: {v}") from None
    return v


class Server(StdioServer):
    SERVER, INSTRUCTIONS, TOOLS = SERVER, INSTRUCTIONS, TOOLS
    EXPECTED_ERRORS = (icu.IcuError, store.StoreError, ws.WorkspaceError, wst.WellnessError)

    def __init__(self, client_factory=None, workspace=None, cache=None):
        self._client_factory = client_factory or icu.Client.from_env
        self._workspace = workspace or (lambda: ws.resolve()[0])
        self._cache = cache
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    def _workspace_root(self, required: bool):
        root = self._workspace()
        if (root / "plans").is_dir():
            return root
        if required:
            raise ToolError(f"no coach workspace at {root}; run /coach-setup (coach_workspace.py init) first")
        return None

    # ---------------------------------------------------------------- tools

    def athlete_settings(self, args):
        a = self.client.get_athlete() or {}
        sports = a.get("sportSettings")
        if sports is None:
            sports = self.client.sport_settings()
        return icu.settings_summary(a, sports)

    def sync_activities(self, args):
        oldest, newest = _date(args, "oldest"), _date(args, "newest", False)
        root = self._workspace_root(True)
        acts = self.client.activities(oldest, newest) or []
        recs, stubs, strava = [], 0, 0
        for a in acts:
            r = icu.activity_record(a, store.SCHEMA)
            if r is not None:
                recs.append(r)
            elif icu.strava_stub(a):
                strava += 1
            else:
                stubs += 1
        counts = store.store_records(root, recs, "intervals.icu API")
        con = store.open_index(root, self._cache)
        ids = {r["source_id"] for r in recs}
        hidden = [r for r in store.query(con, include_duplicates=True)
                  if r["source"] != "intervals.icu" and r["duplicate_of"]
                  and r["duplicate_of"].split(":", 1)[1] in ids]
        out = {**counts, "range": [oldest, newest or str(date.today())], "activities_seen": len(acts)}
        if strava:
            out["skipped_from_strava"] = strava
            out["strava_note"] = icu.STRAVA_HELP
        if stubs:
            out["skipped_without_data"] = stubs
        if hidden:
            out["now_hiding_duplicates"] = [f"{r['source']}:{r['source_id']} ({r['start'][:16]})" for r in hidden]
        return out

    def sync_wellness(self, args):
        root = self._workspace_root(True)
        newest = _date(args, "newest", False) or str(date.today())
        oldest = _date(args, "oldest", False)
        if not oldest:
            last = wst.last_day(root)
            oldest = last if last else wst.default_window(date.fromisoformat(newest))[0]
        rows = icu.wellness_rows(self.client.wellness(oldest, newest))
        counts = wst.store_days(root, rows)
        counts.pop("skipped", None)
        return {**counts, "range": [oldest, newest], "days_seen": len(rows)}

    def wellness(self, args):
        return icu.wellness_rows(self.client.wellness(_date(args, "oldest"), _date(args, "newest", False)))

    def calendar(self, args):
        evs = self.client.events(_date(args, "oldest"), _date(args, "newest"), args.get("category"))
        return [icu.event_summary(e) for e in evs or []]

    def activity_streams(self, args):
        aid = str(args.get("activity_id") or "").strip()
        info = None
        if not aid:
            day = _date(args, "date")
            acts = [icu.activity_record(a, store.SCHEMA) for a in self.client.activities(day, day) or []]
            acts = [a for a in acts if a and a["start"][:10] == day
                    and (not args.get("sport") or a["sport"] == args["sport"])]
            if not acts:
                raise ToolError(f"no activity on {day} on intervals.icu"
                                + (f" for {args['sport']}" if args.get("sport") else "")
                                + " (activities that came via Strava aren't available over the API)")
            if len(acts) > 1:
                return {"choose": [{"activity_id": a["source_id"], "start": a["start"], "type": a["type"],
                                    "name": a["name"], "minutes": round((a["duration_s"] or 0) / 60)}
                                   for a in acts]}
            info, aid = acts[0], acts[0]["source_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", aid):
            raise ToolError(f"not an intervals.icu activity id: {aid!r}")
        raw = self.client.activity_streams(aid, STREAM_TYPES) or []
        got = {s.get("type"): s.get("data") for s in raw if isinstance(s, dict) and s.get("data")}
        if not got.get("time"):
            raise ToolError("intervals.icu returned no streams for this activity (Strava-sourced, or a "
                            "manual entry without a recording?)")
        out = {"time": got["time"]}
        for src, dst in (("watts", "watts"), ("heartrate", "heartrate"), ("cadence", "cadence"),
                         ("velocity_smooth", "velocity"), ("distance", "distance")):
            if got.get(src):
                out[dst] = got[src]
        if info:
            out.update({"start_local": info["start"], "type": info["type"], "name": info["name"]})
        folder = (self._cache or store.cache_dir()) / "streams"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"intervals-{aid}.json"
        path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
        res = {"file": str(path), "activity_id": aid, "samples": len(out["time"]),
               "channels": [k for k in out if k in ("watts", "heartrate", "cadence", "velocity", "distance")],
               "minutes": round((out["time"][-1] - out["time"][0]) / 60)}
        if info:
            res.update({"start": info["start"], "type": info["type"], "name": info["name"]})
        return res

    def push_week(self, args):
        week = args.get("week")
        root = self._workspace_root(False)
        allowed = root / "workouts" if root else None
        events = icu.workout_events(week, args.get("workouts") or [], allowed)
        if not events:
            raise ToolError("no workouts to push")
        first, last = icu.week_dates(week)
        existing, _ = icu.coach_events_only(self.client.events(str(first), str(last), "WORKOUT") or [])
        by_ext = {e["external_id"]: e for e in existing}
        notes = {e["external_id"]: e.pop("_notes", None) for e in events}
        swaps = {e.pop("_replaces") for e in events if "_replaces" in e}
        updated = [self.client.update_event(by_ext[e["external_id"]]["id"], e)
                   for e in events if e["external_id"] in by_ext]
        new = [e for e in events if e["external_id"] not in by_ext]
        created = (self.client.create_events(new) or []) if new else []
        saved = []
        for e in updated + created:
            note = notes.get(e.get("external_id"))
            if note:  # the file's description replaced ours: put the coach notes back on top
                e = self.client.update_event(e["id"], {"description": icu.with_coach_notes(
                    note, e.get("description"))}) or e
            saved.append(e)
        removed = []
        keep = set(notes)
        replace = args.get("replace", True)
        for e in existing:
            if e["external_id"] in keep or not e["external_id"].startswith(icu.week_prefix(week)):
                continue
            if replace or e["external_id"] in swaps:
                self.client.delete_event(e["id"])
                removed.append(icu.event_summary(e))
        return {"week": week, "created": [icu.event_summary(e) for e in created],
                "updated": [icu.event_summary(e) for e in updated], "removed": removed}

    def remove_coach_workouts(self, args):
        week, ids = args.get("week"), args.get("event_ids") or []
        if not week and not ids:
            raise ToolError("give a week or event_ids")
        targets = []
        if week:
            first, last = icu.week_dates(week)
            targets += self.client.events(str(first), str(last), "WORKOUT") or []
        for i in ids:
            targets.append(self.client.get_event(i) or {"id": i})
        mine, others = icu.coach_events_only(targets)
        removed = []
        for e in mine:
            self.client.delete_event(e["id"])
            removed.append(icu.event_summary(e))
        out = {"removed": removed}
        if ids and others:
            out["refused"] = [{"id": e.get("id"), "name": e.get("name"),
                               "reason": "not created by the coach"} for e in others]
        return out


if __name__ == "__main__":
    Server().serve()
