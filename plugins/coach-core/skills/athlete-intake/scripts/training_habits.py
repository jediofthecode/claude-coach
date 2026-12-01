#!/usr/bin/env python3
"""Suggest profile answers from the athlete's recent training history.

Used by athlete-intake's fast start: instead of asking how many hours a week
and on which days the athlete trains, read it from what they actually did,
then ask them to confirm. Everything here is a suggestion for the athlete to
confirm, never a value to write unasked.

Input (one of):
  --csv FILE     an intervals.icu activities CSV export (works without a workspace)
  --json FILE    activity records as written by `activity_store.py list --format json`
                 ("-" reads stdin), i.e. the coach workspace's activity store

Options:
  --weeks N      complete Mon-Sun weeks to look at (default 8)
  --until DATE   last day to consider (default today); a week only counts once
                 it is complete, so the window ends on the Sunday on or before it
  --format text|json   (default text)

Output: per-sport hours and sessions per week, per-weekday habits, and
suggestions for `availability`, equipment and platforms, the FTP intervals.icu
scored the rides with (to compare with the athlete's tested FTP), with how confident
they are (few weeks of data = low). Hours per week are suggested from load
weeks (recovery weeks and weeks off left out); a day's cap from its upper
quartile, to the nearest 15 minutes, so one unusually long ride doesn't set it.

Stdlib only. Uses intervals_csv.py (same folder) for CSV column matching.
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import statistics
import sys
from datetime import date, datetime, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intervals_csv as icsv  # noqa: E402

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SPORTS = ("cycling", "running")
REGULAR_DAY_SHARE = 0.5   # trained on this weekday in at least half the weeks -> suggest it
INDOOR_ONLY_MIN = 3       # sessions on a weekday, all indoors, before suggesting indoor_only
MIN_WEEKS_CONFIDENT = 4   # weeks with any training before the suggestions count as reliable
RECOVERY_RATIO = 0.8      # a week below 80% of the median week is a recovery week (as training-review)


def records_from_csv(path: str) -> list[dict]:
    """Minimal activity records (start, type, sport, indoor, name, duration, power, HR) from a CSV."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        mapping, _ = icsv.build_header_map(reader.fieldnames or [])
        if "start" not in mapping or "type" not in mapping:
            raise SystemExit(f"error: CSV needs a date and a type column; found: {reader.fieldnames}")
        out = []
        for row in reader:
            g = lambda k: row.get(mapping[k]) if k in mapping else None  # noqa: E731
            start = icsv.parse_start(g("start") or "")
            if not start:
                continue
            t = (g("type") or "").strip()
            out.append({"start": start.isoformat(timespec="seconds"), "type": t,
                        "sport": icsv.sport_of(t), "indoor": icsv.norm(t) in icsv.INDOOR,
                        "name": (g("name") or "").strip(),
                        "duration_s": icsv.num(g("moving_time_s")),
                        "avg_power": icsv.num(g("avg_power")), "norm_power": icsv.num(g("norm_power")),
                        "avg_hr": icsv.num(g("avg_hr")), "ftp_setting": icsv.num(g("ftp"))})
    return out


def records_from_json(path: str) -> list[dict]:
    text = sys.stdin.read() if path == "-" else pathlib.Path(path).read_text(encoding="utf-8")
    data = json.loads(text or "[]")
    if not isinstance(data, list):
        raise SystemExit("error: expected a JSON list of activity records")
    return [r for r in data if not r.get("duplicate_of")]


def window(until: date, weeks: int) -> tuple[date, date]:
    """First Monday and last Sunday of the `weeks` complete weeks ending on or before `until`."""
    last_sunday = until - timedelta(days=(until.weekday() + 1) % 7)
    return last_sunday - timedelta(days=7 * weeks - 1), last_sunday


def _near15(minutes: float) -> int:
    return max(15, int(round(minutes / 15)) * 15)


def _p75(values: list[float]) -> float:
    """Upper-typical value: one unusually long day doesn't set the cap, a regular long day does."""
    return statistics.quantiles(values, n=4)[2] if len(values) > 1 else values[0]


def _half(hours: float) -> float:
    return round(hours * 2) / 2


def is_zwift(r: dict) -> bool:
    """Zwift from the activity's source or device (intervals.icu API: `source` ZWIFT,
    `device_name` Zwift), else from its name (CSV exports carry neither)."""
    e = r.get("extra") or {}
    return any("zwift" in str(v or "").lower()
               for v in (e.get("source"), e.get("device_name"), r.get("name")))


def ftp_on_rides(rides: list[tuple[date, dict]]) -> dict | None:
    """The FTP intervals.icu scored recent rides with: the latest value and every distinct one."""
    seen = sorted((d, r["ftp_setting"]) for d, r in rides if r.get("ftp_setting"))
    if not seen:
        return None
    return {"latest_w": round(seen[-1][1]), "latest_on": str(seen[-1][0]),
            "values_w": sorted({round(v) for _, v in seen})}


def habits(records: list[dict], until: date, weeks: int = 8) -> dict:
    first, last = window(until, weeks)
    rows = []
    for r in records:
        try:
            d = datetime.fromisoformat(str(r["start"])[:19]).date()
        except (KeyError, ValueError):
            continue
        if first <= d <= last and r.get("sport") in SPORTS:
            rows.append((d, r))

    week_of = lambda d: (d - first).days // 7  # noqa: E731
    active_weeks = sorted({week_of(d) for d, _ in rows})
    out: dict = {"window": {"from": str(first), "to": str(last), "weeks": weeks},
                 "weeks_with_training": len(active_weeks), "sessions": len(rows)}

    # hours per week: median over all weeks in the window (a week off counts as 0)
    per_week = [0.0] * weeks
    sport_week = {s: [0.0] * weeks for s in SPORTS}
    sport_count = {s: 0 for s in SPORTS}
    for d, r in rows:
        h = (r.get("duration_s") or 0) / 3600
        per_week[week_of(d)] += h
        sport_week[r["sport"]][week_of(d)] += h
        sport_count[r["sport"]] += 1
    med = statistics.median(per_week)
    load_weeks = [h for h in per_week if h >= RECOVERY_RATIO * med and h > 0] or [0.0]
    out["hours_per_week"] = {"median": round(med, 1), "load_weeks": round(statistics.median(load_weeks), 1),
                             "max": round(max(per_week), 1)}
    out["sports"] = {s: {"sessions_per_week": round(sport_count[s] / weeks, 1),
                         "hours_per_week": round(statistics.median(sport_week[s]), 1)}
                     for s in SPORTS if sport_count[s]}
    total = sum(per_week)
    if len(out["sports"]) == 2 and total:
        c = round(100 * sum(sport_week["cycling"]) / total / 5) * 5
        out["sport_split"] = {"cycling": c, "running": 100 - c}

    # per weekday: in how many weeks trained, typical and longest day total, indoor share
    day_minutes = {}  # (week, weekday) -> minutes that day
    day_sessions = {i: [] for i in range(7)}
    for d, r in rows:
        key = (week_of(d), d.weekday())
        day_minutes[key] = day_minutes.get(key, 0) + (r.get("duration_s") or 0) / 60
        day_sessions[d.weekday()].append(r)
    days = {}
    for i, name in enumerate(DAYS):
        mins = [m for (w, wd), m in day_minutes.items() if wd == i]
        if not mins:
            continue
        sess = day_sessions[i]
        days[name] = {"weeks_trained": len(mins), "share": round(len(mins) / weeks, 2),
                      "typical_min": round(statistics.median(mins)), "upper_min": round(_p75(mins)),
                      "longest_min": round(max(mins)),
                      "indoor_sessions": sum(1 for r in sess if r.get("indoor")),
                      "sessions": len(sess)}
    out["days"] = days

    # suggested availability, in athlete.yaml shape
    avail_days = {}
    for name, d in days.items():
        if d["share"] >= REGULAR_DAY_SHARE:
            entry = {"max_minutes": _near15(d["upper_min"])}
            if d["sessions"] >= INDOOR_ONLY_MIN and d["indoor_sessions"] == d["sessions"]:
                entry["indoor_only"] = True
            avail_days[name] = entry
    out["suggested_availability"] = {"hours_per_week": _half(statistics.median(load_weeks)),
                                     "days": avail_days}

    # equipment and platform hints from what the files contain
    cyc = [r for _, r in rows if r["sport"] == "cycling"]
    run = [r for _, r in rows if r["sport"] == "running"]
    hints: dict = {}
    if cyc:
        eq = []
        if any(r.get("avg_power") or r.get("norm_power") for r in cyc if not r.get("indoor")):
            eq.append("power_meter")
        if any(r.get("indoor") for r in cyc):
            eq.append("smart_trainer")
        if any(r.get("avg_hr") for r in cyc):
            eq.append("hr_strap")
        plat = ["zwift"] if any(is_zwift(r) for r in cyc) else []
        hints["cycling"] = {"equipment": eq, "platforms": plat}
    if run:
        hints["running"] = {"equipment": ["gps_watch"] if any(not r.get("indoor") for r in run) else [],
                            "platforms": []}
    out["suggested_equipment"] = hints
    ftp = ftp_on_rides([(d, r) for d, r in rows if r["sport"] == "cycling"])
    if ftp:
        out["ftp_on_rides"] = ftp

    n = len(active_weeks)
    out["confidence"] = "good" if n >= MIN_WEEKS_CONFIDENT else ("low" if n else "none")
    return out


def to_text(h: dict) -> str:
    w = h["window"]
    lines = [f"{w['from']} to {w['to']} ({w['weeks']} weeks): {h['sessions']} cycling/running sessions "
             f"in {h['weeks_with_training']} weeks; confidence {h['confidence']}"]
    if not h["sessions"]:
        return lines[0] + "\nNo cycling or running in this window: ask the athlete instead."
    hw = h["hours_per_week"]
    lines.append(f"Hours per week: median {hw['median']}, load weeks {hw['load_weeks']}, most {hw['max']}")
    for s, v in h["sports"].items():
        lines.append(f"  {s}: {v['sessions_per_week']} sessions/week, {v['hours_per_week']} h/week")
    if "sport_split" in h:
        lines.append(f"  split: cycling {h['sport_split']['cycling']} / running {h['sport_split']['running']}")
    lines.append("Days (weeks trained / typical / upper quartile / longest / indoor):")
    for name in DAYS:
        d = h["days"].get(name)
        if d:
            lines.append(f"  {name}: {d['weeks_trained']}/{w['weeks']}  {d['typical_min']}'  "
                         f"{d['upper_min']}'  {d['longest_min']}'  {d['indoor_sessions']}/{d['sessions']} indoor")
    sa = h["suggested_availability"]
    lines.append(f"Suggested availability: {sa['hours_per_week']} h/week; " + ", ".join(
        f"{k} {v['max_minutes']}'" + (" indoor" if v.get("indoor_only") else "")
        for k, v in sa["days"].items()))
    for s, v in h["suggested_equipment"].items():
        lines.append(f"Suggested {s} equipment: {', '.join(v['equipment']) or '-'}; "
                     f"platforms: {', '.join(v['platforms']) or '-'}")
    if "ftp_on_rides" in h:
        f = h["ftp_on_rides"]
        lines.append(f"FTP the rides were scored with: {f['latest_w']} W (latest, {f['latest_on']}); "
                     f"seen: {', '.join(map(str, f['values_w']))} W")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv")
    src.add_argument("--json")
    ap.add_argument("--weeks", type=int, default=8)
    ap.add_argument("--until", type=date.fromisoformat, default=date.today())
    ap.add_argument("--format", choices=["text", "json"], default="text")
    a = ap.parse_args(argv)
    if a.weeks < 1:
        ap.error("--weeks must be at least 1")
    recs = records_from_csv(a.csv) if a.csv else records_from_json(a.json)
    h = habits(recs, a.until, a.weeks)
    print(json.dumps(h, indent=2) if a.format == "json" else to_text(h))


if __name__ == "__main__":
    main()
