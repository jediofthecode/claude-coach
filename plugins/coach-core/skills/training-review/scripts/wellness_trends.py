#!/usr/bin/env python3
"""Wellness trends for the training week vs the athlete's own baseline (stdlib only).

Method (labelled so the coach can say where it comes from):
  - HRV: 7-day rolling mean of ln(rMSSD) compared with the mean of the 60 days
    before the week; the "normal range" is that mean +/- 0.5 x SD of the daily
    baseline values (smallest worthwhile change), as in Plews et al. on HRV-guided
    training. The week's coefficient of variation of ln(rMSSD) is reported too: a
    rising CV points to disturbance (Plews et al., 2012).
  - Resting HR: same comparison in bpm; flagged only when the 7-day mean is above
    the normal range AND at least 2 bpm above baseline (general practice).
  - Sleep: 7-day mean hours and nights under 6 h, against the baseline mean.
  - Single bad days are not flagged; a run of 3+ days outside the 1-SD band is.
These are context for the coach's judgement about load, never a diagnosis.

Input: wellness rows as written by wellness_store.py (`list --since ... --until ...`):
  [{"date": "2026-11-30", "hrv_rmssd": 46, "resting_hr": 50, "sleep_h": 7.3, ...}, ...]

Usage:
  python3 wellness_trends.py wellness.json [--until YYYY-MM-DD] [--format markdown|json]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from datetime import date, timedelta

WEEK_DAYS, BASELINE_DAYS = 7, 60
MIN_WEEK, MIN_BASELINE = 4, 14
SWC_FACTOR = 0.5
RHR_MIN_DELTA = 2.0


def _series(rows, key, first: date, last: date, transform=None) -> list[tuple[str, float]]:
    out = []
    for r in rows:
        v = r.get(key)
        if v is None or isinstance(v, bool) or not (str(first) <= r["date"] <= str(last)):
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if transform:
            if v <= 0:
                continue
            v = transform(v)
        out.append((r["date"], v))
    return sorted(out)


def _longest_run(days: list[str]) -> int:
    best = run = 0
    prev = None
    for d in sorted(days):
        cur = date.fromisoformat(d)
        run = run + 1 if prev and (cur - prev).days == 1 else 1
        best, prev = max(best, run), cur
    return best


def _compare(rows, key, until: date, higher_is_worse: bool, transform=None, min_delta=0.0):
    week_first = until - timedelta(days=WEEK_DAYS - 1)
    base_last = week_first - timedelta(days=1)
    base_first = base_last - timedelta(days=BASELINE_DAYS - 1)
    week = _series(rows, key, week_first, until, transform)
    base = _series(rows, key, base_first, base_last, transform)
    res = {"days_in_week": len(week), "days_in_baseline": len(base)}
    if len(week) < MIN_WEEK or len(base) < MIN_BASELINE:
        res["status"] = "insufficient data"
        return res
    bvals, wvals = [v for _, v in base], [v for _, v in week]
    mean, sd = st.mean(bvals), st.stdev(bvals)
    wmean = st.mean(wvals)
    swc = SWC_FACTOR * sd
    res.update(baseline_mean=mean, baseline_sd=sd, week_mean=wmean, normal_low=mean - swc, normal_high=mean + swc)
    worse = (wmean > mean + swc and wmean - mean >= min_delta) if higher_is_worse else wmean < mean - swc
    better = wmean < mean - swc if higher_is_worse else wmean > mean + swc
    res["status"] = "worse than normal" if worse else "better than normal" if better else "normal"
    off = [d for d, v in week if (v > mean + sd if higher_is_worse else v < mean - sd)]
    res["days_outside_1sd"] = len(off)
    res["longest_run_outside_1sd"] = _longest_run(off)
    if len(wvals) >= 3 and wmean:
        res["week_cv_pct"] = st.stdev(wvals) / abs(wmean) * 100
    return res


def trends(rows: list[dict], until: date) -> dict:
    hrv = _compare(rows, "hrv_rmssd", until, higher_is_worse=False, transform=math.log)
    for k in ("baseline_mean", "week_mean", "normal_low", "normal_high"):
        if k in hrv:
            hrv[k + "_ms"] = round(math.exp(hrv[k]), 1)
    rhr = _compare(rows, "resting_hr", until, higher_is_worse=True, min_delta=RHR_MIN_DELTA)
    week_first = until - timedelta(days=WEEK_DAYS - 1)
    base_first = week_first - timedelta(days=BASELINE_DAYS)
    sleep_w = [v for _, v in _series(rows, "sleep_h", week_first, until)]
    sleep_b = [v for _, v in _series(rows, "sleep_h", base_first, week_first - timedelta(days=1))]
    sleep = {"days_in_week": len(sleep_w)}
    if sleep_w:
        sleep.update(week_mean_h=round(st.mean(sleep_w), 2), nights_under_6h=sum(v < 6 for v in sleep_w))
    if sleep_b:
        sleep["baseline_mean_h"] = round(st.mean(sleep_b), 2)

    flags = []
    if hrv["status"] == "worse than normal":
        flags.append("HRV 7-day average below the athlete's normal range")
    if rhr["status"] == "worse than normal":
        flags.append("resting HR 7-day average above the athlete's normal range")
    for name, r in (("HRV", hrv), ("resting HR", rhr)):
        if r.get("longest_run_outside_1sd", 0) >= 3:
            flags.append(f"{name} outside its usual band {r['longest_run_outside_1sd']} days in a row")
    if sleep.get("nights_under_6h", 0) >= 3:
        flags.append(f"{sleep['nights_under_6h']} nights under 6 h sleep this week")
    if hrv["status"] == "worse than normal" and rhr["status"] == "worse than normal":
        flags.append("HRV down and resting HR up together: ask how the athlete feels (illness, stress, "
                     "sleep) before loading; follow coaching-safety for any symptoms")

    def rnd(d):
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}

    return {"week": [str(week_first), str(until)], "baseline_days": BASELINE_DAYS,
            "hrv": rnd(hrv), "resting_hr": rnd(rhr), "sleep": sleep, "flags": flags,
            "method": "7-day mean vs 60-day baseline, normal range = mean ± 0.5 SD (Plews et al.); "
                      "context for load decisions, not a diagnosis"}


def to_markdown(t: dict) -> str:
    def line(name, r, unit, key_sfx=""):
        if r["status"] == "insufficient data":
            return f"- {name}: not enough data ({r['days_in_week']} days this week, {r['days_in_baseline']} in baseline)"
        g = lambda k: r.get(k + key_sfx)  # noqa: E731
        return (f"- {name}: week {g('week_mean'):.1f}{unit} vs baseline {g('baseline_mean'):.1f}{unit} "
                f"(normal {g('normal_low'):.1f}–{g('normal_high'):.1f}) → {r['status']}")
    out = [f"Wellness {t['week'][0]} to {t['week'][1]} (vs previous {t['baseline_days']} days)",
           line("HRV (rMSSD)", t["hrv"], " ms", "_ms"), line("Resting HR", t["resting_hr"], " bpm")]
    s = t["sleep"]
    if s.get("week_mean_h") is not None:
        out.append(f"- Sleep: {s['week_mean_h']} h/night (baseline {s.get('baseline_mean_h', '-')}), "
                   f"{s['nights_under_6h']} nights under 6 h")
    out.append("Flags: " + ("; ".join(t["flags"]) if t["flags"] else "none"))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--until", type=date.fromisoformat, default=date.today())
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a = ap.parse_args(argv)
    try:
        with open(a.file, encoding="utf-8") as f:
            rows = json.load(f)
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")
    t = trends(rows, a.until)
    print(json.dumps(t, indent=1) if a.format == "json" else to_markdown(t))


if __name__ == "__main__":
    main()
