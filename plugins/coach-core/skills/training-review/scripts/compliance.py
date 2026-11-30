#!/usr/bin/env python3
"""Planned vs done for one training week (stdlib only).

Inputs:
  - the week's plan: the JSON list in the plan's "## Sessions" block
    (coach-workspace references/entry-formats.md), or a JSON file with that list;
  - the activities done that week: activity-store rows
    (`activity_store.py list --since <monday> --until <sunday> --format json`).

Each planned session is matched to an activity of the same sport:
  done   - on the planned day
  moved  - another day of the same week
  missed - no activity left to match
Pairs are chosen best-first across the whole week: same day, then nearest day, then
key sessions before others, then closest duration. Activities left over are "extra".
Strength/other sessions match activities whose sport is "other".

Usage:
  python3 compliance.py --plan plans/2026-W49.md --activities week.json [--format markdown|json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta

SPORTS = {"cycling", "running"}


class ComplianceError(Exception):
    pass


def sessions_from_plan(text: str) -> list[dict]:
    """The JSON list in the plan's Sessions block (or the whole text if it is that list)."""
    s = text.strip()
    if s.startswith("["):
        return json.loads(s)
    m = re.search(r"^##\s+Sessions\s*$.*?```(?:json)?\s*\n(.*?)```", text, re.S | re.M)
    if not m:
        raise ComplianceError("no '## Sessions' JSON block in the plan")
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise ComplianceError(f"Sessions block is not valid JSON: {e}") from None
    if not isinstance(data, list):
        raise ComplianceError("Sessions block must be a JSON list")
    return data


def _sport(s) -> str:
    s = (s or "").lower()
    return s if s in SPORTS else "other"


def _day(v) -> date:
    return datetime.fromisoformat(str(v)[:10]).date()


def compare(sessions: list[dict], activities: list[dict]) -> dict:
    planned = [{**s, "_day": _day(s["date"]), "_sport": _sport(s.get("sport"))} for s in sessions if s.get("date")]
    pool = [{**a, "_day": _day(a["start"]), "_sport": _sport(a.get("sport")),
             "_min": round((a.get("duration_s") or 0) / 60)} for a in activities if a.get("start")]
    pairs = sorted(
        ((abs((a["_day"] - s["_day"]).days), s.get("priority") != "key", abs(a["_min"] - (s.get("minutes") or 0)),
          i, j) for i, s in enumerate(planned) for j, a in enumerate(pool) if a["_sport"] == s["_sport"]))
    match, used = {}, set()
    for _, _, _, i, j in pairs:
        if i not in match and j not in used:
            match[i] = j
            used.add(j)
    rows = []
    for i, s in enumerate(planned):
        want = s.get("minutes") or 0
        pick = pool[match[i]] if i in match else None
        status = "missed" if pick is None else "done" if pick["_day"] == s["_day"] else "moved"
        row = {"date": str(s["_day"]), "sport": s["_sport"], "family": s.get("family"),
               "priority": s.get("priority"), "planned_min": want or None,
               "planned_load": s.get("load"), "main_set": s.get("main_set"), "status": status}
        if pick:
            row.update(done_date=str(pick["_day"]), actual_min=pick["_min"], actual_load=pick.get("load"),
                       activity=pick.get("name") or pick.get("type"),
                       activity_id=f"{pick.get('source')}:{pick.get('source_id')}")
            if want:
                row["duration_pct"] = round(100 * pick["_min"] / want)
        rows.append(row)
    pool = [a for j, a in enumerate(pool) if j not in used]
    rows.sort(key=lambda r: (r["date"], r["sport"]))
    extra = [{"date": str(a["_day"]), "sport": a["_sport"], "minutes": a["_min"], "load": a.get("load"),
              "activity": a.get("name") or a.get("type")} for a in sorted(pool, key=lambda a: a["_day"])]
    planned_min = sum(r["planned_min"] or 0 for r in rows)
    done_min = sum(r.get("actual_min") or 0 for r in rows)
    key = [r for r in rows if r["priority"] == "key"]
    summary = {
        "planned_sessions": len(rows),
        "done": sum(r["status"] == "done" for r in rows),
        "moved": sum(r["status"] == "moved" for r in rows),
        "missed": sum(r["status"] == "missed" for r in rows),
        "key_sessions": len(key),
        "key_missed": sum(r["status"] == "missed" for r in key),
        "planned_min": planned_min,
        "done_min_of_planned": done_min,
        "time_compliance_pct": round(100 * done_min / planned_min) if planned_min else None,
        "extra_sessions": len(extra),
        "extra_min": sum(e["minutes"] for e in extra),
        "actual_load": sum((r.get("actual_load") or 0) for r in rows) + sum((e["load"] or 0) for e in extra),
    }
    return {"summary": summary, "sessions": rows, "extra": extra}


def week_bounds(week: str) -> tuple[str, str]:
    m = re.fullmatch(r"(\d{4})-W(\d{2})", week)
    if not m:
        raise ComplianceError(f"week must look like 2026-W49, got {week!r}")
    first = datetime.strptime(f"{week}-1", "%G-W%V-%u").date()
    return str(first), str(first + timedelta(days=6))


def to_markdown(r: dict) -> str:
    s = r["summary"]
    out = [f"Compliance: {s['done']} done, {s['moved']} moved, {s['missed']} missed of {s['planned_sessions']} "
           f"planned (key missed: {s['key_missed']}/{s['key_sessions']}); time "
           f"{s['time_compliance_pct'] if s['time_compliance_pct'] is not None else '-'}% of plan; "
           f"{s['extra_sessions']} extra ({s['extra_min']}').", "",
           "| Planned | Sport | Session | Plan | Done | Status |", "|---|---|---|---|---|---|"]
    for x in r["sessions"]:
        done = f"{x['done_date']} {x['actual_min']}' load {x.get('actual_load') or '-'}" if x.get("done_date") else "—"
        out.append(f"| {x['date']} | {x['sport']} | {x.get('family') or ''} {('(' + x['priority'] + ')') if x.get('priority') else ''} "
                   f"| {x['planned_min'] or '-'}' | {done} | {x['status']} |")
    for e in r["extra"]:
        out.append(f"| — | {e['sport']} | extra: {e['activity'] or ''} | — | {e['date']} {e['minutes']}' load {e['load'] or '-'} | extra |")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--activities", required=True)
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a = ap.parse_args(argv)
    try:
        with open(a.plan, encoding="utf-8") as f:
            sessions = sessions_from_plan(f.read())
        with open(a.activities, encoding="utf-8") as f:
            acts = json.load(f)
        r = compare(sessions, acts)
    except (ComplianceError, OSError, ValueError, KeyError) as e:
        sys.exit(f"error: {e}")
    print(json.dumps(r, indent=1, ensure_ascii=False) if a.format == "json" else to_markdown(r))


if __name__ == "__main__":
    main()
