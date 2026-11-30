#!/usr/bin/env python3
"""Summarise an intervals.icu activities CSV export into weekly training blocks.

Stdlib only. Columns are matched by header name (case/spacing-insensitive),
so exports with extra, missing or reordered columns still work.

Usage:
  python3 intervals_csv.py activities.csv [--weeks 4] [--until YYYY-MM-DD]
                           [--block-pattern 3+1] [--format markdown|json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta

# canonical key -> accepted header spellings (normalised: lowercase, alnum only)
ALIASES = {
    "id": ["id"],
    "type": ["type", "activitytype", "sport"],
    "start": ["date", "startdatelocal", "startdate", "start"],
    "distance_m": ["distance", "distancem"],
    "moving_time_s": ["movingtime", "movingtimes", "time"],
    "elapsed_time_s": ["elapsedtime"],
    "name": ["name", "title"],
    "avg_hr": ["avghr", "averagehr", "averageheartrate", "hr"],
    "max_hr": ["maxhr"],
    "avg_power": ["avgpower", "averagepower", "avgwatts"],
    "norm_power": ["normpower", "np", "normalizedpower", "weightedavgpower"],
    "intensity": ["intensity", "if", "intensityfactor"],
    "load": ["load", "trainingload", "tss", "icutrainingload"],
    "ftp": ["ftp"],
    "weight_kg": ["weight"],
    "w_prime": ["w", "wprime"],
    "rpe": ["rpe", "perceivedexertion"],
}

CYCLING = {"ride", "virtualride", "gravelride", "mountainbikeride", "ebikeride", "emountainbikeride",
           "trackride", "cyclocross"}
RUNNING = {"run", "virtualrun", "trailrun", "treadmill"}
INDOOR = {"virtualride", "virtualrun", "treadmill"}


def norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", h.lower())


def build_header_map(headers: list[str]) -> tuple[dict[str, str], list[str]]:
    lookup = {norm(h): h for h in headers}
    mapping, used = {}, set()
    for key, names in ALIASES.items():
        for n in names:
            if n in lookup and lookup[n] not in used:
                mapping[key] = lookup[n]
                used.add(lookup[n])
                break
    return mapping, [h for h in headers if h not in used]


def num(v):
    if v is None or str(v).strip() == "":
        return None
    try:
        f = float(v)
    except ValueError:
        return None
    return int(f) if f.is_integer() else f


def parse_start(v: str) -> datetime | None:
    v = (v or "").strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            pass
    return None


def sport_of(t: str) -> str:
    k = norm(t or "")
    if k in CYCLING:
        return "cycling"
    if k in RUNNING:
        return "running"
    return "other"


def load_rows(path: str):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        mapping, unmapped = build_header_map(reader.fieldnames or [])
        if "start" not in mapping or "type" not in mapping:
            sys.exit(f"CSV needs at least a date and a type column; found: {reader.fieldnames}")
        rows = []
        for r in reader:
            start = parse_start(r.get(mapping["start"], ""))
            if not start:
                continue
            g = lambda k: r.get(mapping[k]) if k in mapping else None
            intensity = num(g("intensity"))
            if intensity is not None and intensity > 3:  # exported as percent
                intensity = round(intensity / 100, 3)
            dist = num(g("distance_m"))
            mt = num(g("moving_time_s"))
            t = (g("type") or "").strip()
            rows.append({
                "date": start.date().isoformat(),
                "start": start.isoformat(timespec="minutes"),
                "type": t,
                "sport": sport_of(t),
                "indoor": norm(t) in INDOOR,
                "name": (g("name") or "").strip(),
                "duration_min": round(mt / 60) if mt else None,
                "distance_km": round(dist / 1000, 1) if dist else None,
                "avg_hr": num(g("avg_hr")),
                "avg_power": num(g("avg_power")),
                "norm_power": num(g("norm_power")),
                "intensity_factor": intensity,
                "load": num(g("load")),
                "rpe": num(g("rpe")),
                "ftp_setting": num(g("ftp")),
                "weight_kg": num(g("weight_kg")),
            })
    rows.sort(key=lambda x: x["start"])
    return rows, mapping, unmapped


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


RECOVERY_RATIO = 0.8  # a complete week below 80% of the median complete week is a recovery week
SPIKE_PCT = 10        # load week more than 10% above the previous load week (coaching-safety limit)


def classify_weeks(weeks) -> None:
    """Tag each week as load / recovery / in_progress and compare load weeks."""
    complete = [w["total_load"] for w in weeks if w["complete"]]
    median = sorted(complete)[len(complete) // 2] if len(complete) >= 3 else None
    prev_load = None
    for w in weeks:
        w["vs_previous_load_week_pct"] = None
        w["spike"] = False
        if not w["complete"]:
            w["kind"] = "in_progress"
            continue
        if median is None:
            w["kind"] = None  # too few weeks to tell
            continue
        w["kind"] = "recovery" if w["total_load"] < RECOVERY_RATIO * median else "load"
        if w["kind"] == "load":
            if prev_load:
                w["vs_previous_load_week_pct"] = round((w["total_load"] / prev_load - 1) * 100)
                w["spike"] = w["vs_previous_load_week_pct"] > SPIKE_PCT
            prev_load = w["total_load"]


def running_ramp(weeks, limit_pct: float) -> list[str]:
    """Running time vs the previous comparable week (recovery weeks skipped). Returns spike weeks."""
    prev = None
    spikes = []
    for w in weeks:
        mins = w["by_sport"].get("running", {}).get("minutes", 0)
        w["running_minutes"] = mins
        w["running_vs_previous_pct"] = None
        w["running_spike"] = False
        if not w["complete"] or w["kind"] == "recovery" or mins == 0:
            continue
        if prev:
            pct = round((mins / prev - 1) * 100)
            w["running_vs_previous_pct"] = pct
            if pct > limit_pct:
                w["running_spike"] = True
                spikes.append(w["week_start"])
        prev = mins
    return spikes


def block_position(weeks, pattern: str):
    try:
        load_n, rec_n = (int(x) for x in pattern.split("+"))
    except ValueError:
        sys.exit(f"--block-pattern must look like 3+1, got {pattern!r}")
    done = [w for w in weeks if w["kind"] in ("load", "recovery")]
    if not done:
        return None
    last_rec = next((w["week_start"] for w in reversed(done) if w["kind"] == "recovery"), None)
    since = 0
    for w in reversed(done):
        if w["kind"] == "recovery":
            break
        since += 1
    return {
        "pattern": pattern,
        "last_recovery_week": last_rec,
        "load_weeks_since_recovery": since,
        "recovery_due": since >= load_n,
        "note": None if last_rec else "No recovery week found in this window; widen --weeks.",
    }


def summarise(rows, weeks: int, until: date, block_pattern: str = "3+1", running_limit_pct: float = 10):
    first = monday(until) - timedelta(weeks=weeks - 1)
    out_weeks = []
    for i in range(weeks):
        ws = first + timedelta(weeks=i)
        we = ws + timedelta(days=6)
        acts = [r for r in rows if ws.isoformat() <= r["date"] <= min(we, until).isoformat()]
        by_sport = defaultdict(lambda: {"sessions": 0, "minutes": 0, "distance_km": 0.0, "load": 0})
        for a in acts:
            s = by_sport[a["sport"]]
            s["sessions"] += 1
            s["minutes"] += a["duration_min"] or 0
            s["distance_km"] = round(s["distance_km"] + (a["distance_km"] or 0), 1)
            s["load"] += a["load"] or 0
        out_weeks.append({
            "week_start": ws.isoformat(),
            "complete": we <= until,
            "total_load": sum(a["load"] or 0 for a in acts),
            "endurance_hours": round(sum(by_sport[s]["minutes"] for s in ("cycling", "running") if s in by_sport) / 60, 1),
            "by_sport": dict(by_sport),
            "activities": acts,
        })
    classify_weeks(out_weeks)
    block = block_position(out_weeks, block_pattern)
    run_spikes = running_ramp(out_weeks, running_limit_pct)
    load_weeks = [w for w in out_weeks if w["kind"] == "load"]
    trend = None
    if len(load_weeks) >= 2:
        trend = {
            "last_load_week": load_weeks[-1]["week_start"],
            "last_load_week_load": load_weeks[-1]["total_load"],
            "previous_load_week_load": load_weeks[-2]["total_load"],
            "change_pct": load_weeks[-1]["vs_previous_load_week_pct"],
            "note": "Load weeks compared with load weeks; recovery weeks excluded. Not intervals.icu CTL/ATL.",
        }
    latest = next((r for r in reversed(rows) if r["ftp_setting"]), None)
    return {
        "range": {"from": first.isoformat(), "until": until.isoformat()},
        "platform_ftp_setting": latest["ftp_setting"] if latest else None,
        "latest_weight_kg": next((r["weight_kg"] for r in reversed(rows) if r["weight_kg"]), None),
        "load_trend": trend,
        "block": block,
        "load_spikes": [w["week_start"] for w in out_weeks if w.get("spike")],
        "running_limit_pct": running_limit_pct,
        "running_spikes": run_spikes,
        "weeks": out_weeks,
    }


def fmt(v, suffix=""):
    return "–" if v in (None, "") else f"{v}{suffix}"


def to_markdown(s, mapping, unmapped) -> str:
    L = [f"## Training summary {s['range']['from']} → {s['range']['until']}", ""]
    if s["platform_ftp_setting"]:
        L.append(f"- FTP set on platform: {s['platform_ftp_setting']} W (setting, not necessarily a recent test)")
    if s["latest_weight_kg"]:
        L.append(f"- Latest weight: {s['latest_weight_kg']} kg")
    t = s["load_trend"]
    if t:
        L.append(f"- Last load week ({t['last_load_week']}): load {t['last_load_week_load']}, {t['change_pct']:+d}% vs previous load week")
    b = s["block"]
    if b:
        if b["last_recovery_week"]:
            due = " — **recovery week due**" if b["recovery_due"] else ""
            L.append(f"- Block ({b['pattern']}): last recovery week {b['last_recovery_week']}, {b['load_weeks_since_recovery']} load week(s) since{due}")
        else:
            L.append(f"- Block ({b['pattern']}): {b['note']}")
    if s["load_spikes"]:
        L.append(f"- Load spikes (>{SPIKE_PCT}% vs previous load week): {', '.join(s['load_spikes'])}")
    if s["running_spikes"]:
        L.append(f"- Running time up more than {s['running_limit_pct']:g}% vs previous week: "
                 f"{', '.join(s['running_spikes'])}")
    L.append("")
    L += ["| Week of | Type | Load | vs prev. load wk | Endurance h | Cycling | Running | Other |", "|---|---|---|---|---|---|---|---|"]
    for w in s["weeks"]:
        b = w["by_sport"]
        cell = lambda k: f"{b[k]['sessions']}× / {round(b[k]['minutes']/60,1)} h / load {b[k]['load']}" if k in b else "–"
        kind = {"load": "load", "recovery": "recovery", "in_progress": "in progress"}.get(w["kind"], "–")
        pct = f"{w['vs_previous_load_week_pct']:+d}%" if w["vs_previous_load_week_pct"] is not None else "–"
        if w.get("spike"):
            pct += " ⚠️"
        L.append(f"| {w['week_start']}{'' if w['complete'] else ' (partial)'} | {kind} | {w['total_load']} | {pct} | {w['endurance_hours']} | {cell('cycling')} | {cell('running')} | {cell('other')} |")
    for w in s["weeks"]:
        L += ["", f"### Week of {w['week_start']}", "",
              "| Date | Sport | Session | Min | NP | IF | Load | Avg HR |", "|---|---|---|---|---|---|---|---|"]
        for a in w["activities"]:
            sp = a["sport"] + (" (indoor)" if a["indoor"] else "") if a["sport"] != "other" else a["type"]
            L.append(f"| {a['date']} | {sp} | {a['name']} | {fmt(a['duration_min'])} | {fmt(a['norm_power'])} | {fmt(a['intensity_factor'])} | {fmt(a['load'])} | {fmt(a['avg_hr'])} |")
    L += ["", f"_Columns used: {', '.join(f'{k}←{v}' for k, v in mapping.items())}._"]
    if unmapped:
        L.append(f"_Ignored columns: {', '.join(unmapped)}._")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--weeks", type=int, default=4)
    ap.add_argument("--until", help="last day to include (YYYY-MM-DD); default: latest activity")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--block-pattern", default="3+1", help="load+recovery weeks, e.g. 3+1 (from adaptation.block_pattern)")
    ap.add_argument("--running-limit", type=float, default=10,
                    help="max weekly running time increase in %% (adaptation.running_ramp_limit_pct)")
    a = ap.parse_args()
    rows, mapping, unmapped = load_rows(a.csv)
    if not rows:
        sys.exit("No activities with a readable date.")
    until = date.fromisoformat(a.until) if a.until else date.fromisoformat(rows[-1]["date"])
    s = summarise(rows, a.weeks, until, a.block_pattern, a.running_limit)
    if a.format == "json":
        s["columns"] = {"used": mapping, "ignored": unmapped}
        print(json.dumps(s, indent=2, ensure_ascii=False))
    else:
        print(to_markdown(s, mapping, unmapped))


if __name__ == "__main__":
    main()
