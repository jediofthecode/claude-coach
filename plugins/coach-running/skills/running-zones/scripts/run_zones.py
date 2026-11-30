#!/usr/bin/env python3
"""Running training zones (Joe Friel): pace from threshold pace, HR from LTHR.

Pace zones are % of threshold pace *time* (higher % = slower).
Shown in min/km (metric) or min/mile (imperial).
Zones are made contiguous: each zone starts 1 s/km (or 1 s/mile) faster than the
previous zone's fast end. Friel's published Z4 (99-105%) and Z5a (97-100%) overlap;
here Z4 stops just slower than threshold pace, which is the slow end of Z5a.

Stdlib only.

Usage:
  python3 run_zones.py --threshold-pace 4:50 [--units metric|imperial] [--lthr 172] [--format json]
"""
from __future__ import annotations

import argparse
import json

KM_PER_MILE = 1.609344

# (zone, name, slow bound, fast bound) as multiples of threshold pace time; None = open
PACE_ZONES = [
    ("Z1", "Recovery", None, 1.29),
    ("Z2", "Aerobic / easy", 1.29, 1.14),
    ("Z3", "Tempo", 1.13, 1.06),
    ("Z4", "Sub-threshold", 1.05, 0.99),
    ("Z5a", "Threshold", 1.00, 0.97),
    ("Z5b", "Aerobic capacity", 0.96, 0.90),
    ("Z5c", "Anaerobic capacity", 0.90, None),
]

# Friel run HR zones, fractions of LTHR (low, high)
HR_ZONES = [
    ("Z1", "Recovery", None, 0.84),
    ("Z2", "Aerobic", 0.85, 0.89),
    ("Z3", "Tempo", 0.90, 0.94),
    ("Z4", "Sub-threshold", 0.95, 0.99),
    ("Z5a", "Threshold", 1.00, 1.02),
    ("Z5b", "Aerobic capacity", 1.03, 1.06),
    ("Z5c", "Anaerobic capacity", 1.07, None),
]


def parse_pace(p: str) -> int:
    try:
        m, s = p.split(":")
        sec = int(m) * 60 + int(s)
    except ValueError:
        raise ValueError(f"pace must be m:ss, got {p!r}")
    if sec <= 0 or not 0 <= int(s) < 60:
        raise ValueError(f"pace must be m:ss with seconds < 60, got {p!r}")
    return sec


def fmt(sec: float | None) -> str | None:
    if sec is None:
        return None
    s = round(sec)
    return f"{s // 60}:{s % 60:02d}"


def per_unit(sec_per_km: float, units: str) -> float:
    return sec_per_km * KM_PER_MILE if units == "imperial" else sec_per_km


def pace_zones(threshold_s_per_km: int, units: str = "metric"):
    """List of zones with slow/fast pace (s per km or per mile), contiguous."""
    if threshold_s_per_km <= 0:
        raise ValueError("threshold pace must be positive")
    t = per_unit(threshold_s_per_km, units)
    out, prev_fast = [], None
    for z, name, slow, fast in PACE_ZONES:
        s = (prev_fast - 1) if prev_fast is not None else (round(t * slow) if slow else None)
        f = round(t * fast) if fast is not None else None
        if z == "Z4":
            f = round(t) + 1  # threshold pace itself is the slow end of Z5a
        if f is not None and s is not None and f > s:
            f = s  # keep zones non-overlapping
        out.append({"zone": z, "name": name, "slow_s": s, "fast_s": f,
                    "slow": fmt(s), "fast": fmt(f)})
        prev_fast = f
    return out


def hr_zones(lthr: int):
    out, prev = [], None
    for z, name, lo, hi in HR_ZONES:
        b_lo = prev + 1 if prev is not None else None
        b_hi = round(lthr * hi) if hi is not None else None
        out.append({"zone": z, "name": name, "bpm_low": b_lo, "bpm_high": b_hi})
        prev = b_hi
    return out


def to_markdown(threshold, units, pz, hz=None, lthr=None) -> str:
    u = "min/mile" if units == "imperial" else "min/km"
    L = [f"### Running pace zones — threshold {fmt(per_unit(threshold, units))} {u}", "",
         f"| Zone | Name | Pace ({u}) |", "|---|---|---|"]
    for z in pz:
        if z["slow"] is None:
            rng = f"slower than {z['fast']}"
        elif z["fast"] is None:
            rng = f"faster than {z['slow']}"
        else:
            rng = f"{z['slow']}–{z['fast']}"
        L.append(f"| {z['zone']} | {z['name']} | {rng} |")
    if hz:
        L += ["", f"### Running heart-rate zones — LTHR {lthr} bpm", "", "| Zone | Name | bpm |", "|---|---|---|"]
        for z in hz:
            if z["bpm_low"] is None:
                rng = f"< {z['bpm_high'] + 1}"
            elif z["bpm_high"] is None:
                rng = f"> {z['bpm_low'] - 1}"
            else:
                rng = f"{z['bpm_low']}–{z['bpm_high']}"
            L.append(f"| {z['zone']} | {z['name']} | {rng} |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--threshold-pace", required=True, help="threshold pace per km, m:ss")
    ap.add_argument("--units", choices=["metric", "imperial"], default="metric")
    ap.add_argument("--lthr", type=int)
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a = ap.parse_args()
    t = parse_pace(a.threshold_pace)
    pz = pace_zones(t, a.units)
    hz = hr_zones(a.lthr) if a.lthr else None
    if a.format == "json":
        print(json.dumps({"units": a.units, "threshold_s_per_km": t, "pace": pz, "heart_rate": hz}, indent=2))
    else:
        print(to_markdown(t, a.units, pz, hz, a.lthr))


if __name__ == "__main__":
    main()
