#!/usr/bin/env python3
"""Reshape an interval main set to fit a terrain segment, keeping time in zone.
Works for cycling and running families.

Example: 3x12' sweet spot on a climb that takes 8.5' at sweet spot power
-> 4x8.5' (34' in zone, -6%), recovering on the descent.

Stdlib only.

Usage:
  python3 fit_reps.py --family sweet_spot --reps 3 --rep-min 12 --rest-min 5 \
                      --segment-min 8.5 [--return-min 6] [--budget-min 75] [--format json]
"""
from __future__ import annotations

import argparse
import json
import math

# Shortest rep that still trains the family's purpose (coaching heuristic, general practice)
MIN_REP_MIN = {
    # cycling
    "tempo": 10, "sweet_spot": 8, "threshold": 8, "vo2max": 3,
    "low_cadence": 5, "over_unders": 9, "endurance": 20,
    # running
    "run_hill_repeats": 0.5, "run_intervals": 2, "run_threshold": 5, "run_tempo": 10,
}
TIZ_TOLERANCE = 0.10  # accept up to 10% less time in zone than planned
def step_s(minutes: float) -> int:
    """Rounding step for rep lengths: 30 s for reps of 3' or more, 5 s for shorter reps."""
    return 30 if minutes >= 3 else 5


def floor_to_step(minutes: float) -> float:
    st = step_s(minutes)
    return math.floor(minutes * 60 / st) * st / 60


def ceil_to_step(minutes: float) -> float:
    st = step_s(minutes)
    return math.ceil(minutes * 60 / st) * st / 60


def fit(family: str, reps: int, rep_min: float, rest_min: float, segment_min: float,
        return_min: float = 0.0, budget_min: float | None = None) -> dict:
    if family not in MIN_REP_MIN:
        raise ValueError(f"unknown family {family!r}; one of {sorted(MIN_REP_MIN)}")
    if min(reps, rep_min, segment_min) <= 0:
        raise ValueError("reps, rep length and segment length must be positive")
    planned = reps * rep_min
    rest = max(rest_min, return_min)
    base = {"family": family, "planned": {"reps": reps, "rep_min": rep_min, "rest_min": rest_min,
                                          "time_in_zone_min": planned}}

    def result(n, length, status, note):
        tiz = round(n * length, 2)
        return {**base, "status": status, "reps": n, "rep_min": length, "rest_min": rest,
                "time_in_zone_min": tiz, "time_in_zone_change_pct": round((tiz / planned - 1) * 100),
                "main_set_min": round(n * length + (n - 1) * rest, 2), "note": note}

    if rep_min <= segment_min:
        r = result(reps, rep_min, "unchanged", "Planned reps fit the segment.")
    else:
        min_rep = MIN_REP_MIN[family]
        if segment_min < min_rep:
            return {**base, "status": "not_feasible", "segment_min": segment_min,
                    "note": f"Segment ({segment_min}') is shorter than the minimum useful "
                            f"{family} rep ({min_rep}'). Ride this session indoors or use other terrain."}
        # Use the segment fully: as many reps as needed to stay close to planned time in zone
        n = max(1, round(planned / segment_min))
        length = floor_to_step(segment_min)
        if n * length < planned * (1 - TIZ_TOLERANCE):
            n += 1
            length = min(length, ceil_to_step(planned / n))
        if n * length > planned:  # adapting to terrain must never add load
            if n > 1 and (n - 1) * length >= planned * (1 - TIZ_TOLERANCE):
                n -= 1  # one rep fewer is close enough
            else:
                length = floor_to_step(planned / n)
        r = result(n, length, "adapted",
                   f"Reps shortened to fit the segment; recover on the way back ({fmt_min(rest)}).")

    if budget_min and r["main_set_min"] > budget_min:
        n = r["reps"]
        while n > 1 and n * r["rep_min"] + (n - 1) * rest > budget_min:
            n -= 1
        r = result(n, r["rep_min"], "shortened",
                   f"Main set cut to {n} reps to fit {budget_min}'; time in zone below plan.")
    return r


def fmt_min(m: float) -> str:
    sec = round(m * 60)
    return f"{sec // 60}'{sec % 60:02d}" if sec % 60 else f"{sec // 60}'"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--family", required=True, choices=sorted(MIN_REP_MIN))
    ap.add_argument("--reps", type=int, required=True)
    ap.add_argument("--rep-min", type=float, required=True)
    ap.add_argument("--rest-min", type=float, default=5)
    ap.add_argument("--segment-min", type=float, required=True,
                    help="minutes the segment takes at the target power")
    ap.add_argument("--return-min", type=float, default=0, help="minutes to get back to the start (descent)")
    ap.add_argument("--budget-min", type=float, help="max minutes for the main set incl. recoveries")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    a = ap.parse_args()
    r = fit(a.family, a.reps, a.rep_min, a.rest_min, a.segment_min, a.return_min, a.budget_min)
    if a.format == "json":
        print(json.dumps(r, indent=2))
    elif r["status"] == "not_feasible":
        print(r["note"])
    else:
        p = r["planned"]
        print(f"{p['reps']}x{fmt_min(p['rep_min'])} -> {r['reps']}x{fmt_min(r['rep_min'])} "
              f"(rest {fmt_min(r['rest_min'])}), time in zone {fmt_min(r['time_in_zone_min'])} "
              f"({r['time_in_zone_change_pct']:+d}%), main set {fmt_min(r['main_set_min'])}. {r['note']}")


if __name__ == "__main__":
    main()
