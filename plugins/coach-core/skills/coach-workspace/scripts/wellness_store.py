#!/usr/bin/env python3
"""Daily wellness history in the coach workspace (stdlib only).

One small JSON file per month, so it syncs safely in a cloud folder:
    <workspace>/wellness/2026/2026-11.json   {"schema": 1, "days": {"2026-11-30": {...}}}
A day's fields come from intervals.icu wellness (via the intervals-icu tools)
using the names in icu_client.WELLNESS_FIELDS: resting_hr, hrv_rmssd, hrv_sdnn,
sleep_h, sleep_score, sleep_quality, readiness, weight_kg, ctl, atl, fatigue,
soreness, stress, mood, motivation, injury, spo2, avg_sleeping_hr, comments.
Storing the same day again replaces its fields with the newer values.

Workspace location: same rules as coach_workspace.py (CLAUDE_COACH_HOME, ...).

Commands:
  list [--since D] [--until D]     days as JSON (input for wellness_trends.py)
  stats                            days stored and date range
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
from datetime import date, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coach_workspace as ws  # noqa: E402

SCHEMA = 1


class WellnessError(Exception):
    pass


def wellness_dir(root: pathlib.Path) -> pathlib.Path:
    if not (root / "plans").is_dir():
        raise WellnessError(f"no coach workspace at {root}; run coach_workspace.py init first")
    d = root / "wellness"
    d.mkdir(exist_ok=True)
    return d


def _month_file(wdir: pathlib.Path, day: str) -> pathlib.Path:
    return wdir / day[:4] / f"{day[:7]}.json"


def _read(path: pathlib.Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("days", {})


def _valid_day(s) -> bool:
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def store_days(root: pathlib.Path, rows: list[dict]) -> dict:
    """Store wellness rows ({"date": ..., field: value}). Returns added/updated/unchanged counts."""
    wdir = wellness_dir(root)
    counts = {"added": 0, "updated": 0, "unchanged": 0, "skipped": 0}
    by_month: dict[pathlib.Path, list[dict]] = {}
    for r in rows:
        if not _valid_day(r.get("date")):
            counts["skipped"] += 1
            continue
        by_month.setdefault(_month_file(wdir, r["date"]), []).append(r)
    for path, month_rows in by_month.items():
        days = _read(path)
        changed = False
        for r in month_rows:
            day = {k: v for k, v in r.items() if k != "date" and v is not None}
            old = days.get(r["date"])
            if old is None:
                counts["added"] += 1
            elif old == day:
                counts["unchanged"] += 1
                continue
            else:
                counts["updated"] += 1
            days[r["date"]] = day
            changed = True
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name("." + path.name + ".tmp")
            data = {"schema": SCHEMA, "days": dict(sorted(days.items()))}
            tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp, path)
    return counts


def load_days(root: pathlib.Path, since: str | None = None, until: str | None = None) -> list[dict]:
    wdir = wellness_dir(root)
    out = []
    for p in sorted(wdir.rglob("*.json")):
        for d, v in _read(p).items():
            if (since and d < since) or (until and d > until):
                continue
            out.append({"date": d, **v})
    return sorted(out, key=lambda r: r["date"])


def last_day(root: pathlib.Path) -> str | None:
    days = load_days(root)
    return days[-1]["date"] if days else None


def default_window(until: date, days: int = 70) -> tuple[str, str]:
    """(since, until) covering a 7-day week plus a 60-day baseline and a little slack."""
    return str(until - timedelta(days=days - 1)), str(until)


def _date_arg(s):
    if not _valid_day(s):
        raise argparse.ArgumentTypeError("dates are YYYY-MM-DD")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--since", type=_date_arg)
    p.add_argument("--until", type=_date_arg)
    sub.add_parser("stats")
    a = ap.parse_args(argv)
    root, _ = ws.resolve()
    try:
        if a.cmd == "list":
            print(json.dumps(load_days(root, a.since, a.until), indent=1, ensure_ascii=False))
        else:
            days = load_days(root)
            print(json.dumps({"days": len(days), "first": days[0]["date"] if days else None,
                              "last": days[-1]["date"] if days else None}, indent=2))
    except (WellnessError, ws.WorkspaceError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()

