#!/usr/bin/env python3
"""Cycling training zones from FTP (power), LTHR or max HR (heart rate).

Stdlib only.

Usage:
  python3 zones.py --ftp 295 [--lthr 168] [--max-hr 185] [--weight 78] [--format markdown|json]
"""
from __future__ import annotations

import argparse
import json
import sys

# Coggan power levels, fractions of FTP (upper bound inclusive; None = no cap)
POWER_ZONES = [
    ("Z1", "Active recovery", None, 0.55),
    ("Z2", "Endurance", 0.56, 0.75),
    ("Z3", "Tempo", 0.76, 0.90),
    ("Z4", "Threshold", 0.91, 1.05),
    ("Z5", "VO2max", 1.06, 1.20),
    ("Z6", "Anaerobic capacity", 1.21, 1.50),
    ("Z7", "Neuromuscular", 1.51, None),
]
SWEET_SPOT = (0.84, 0.97)  # Hunter Allen / FasCat definition

# Friel cycling HR zones, fractions of LTHR
LTHR_ZONES = [
    ("Z1", "Recovery", None, 0.81),
    ("Z2", "Aerobic", 0.81, 0.89),
    ("Z3", "Tempo", 0.90, 0.93),
    ("Z4", "Sub-threshold", 0.94, 0.99),
    ("Z5a", "Super-threshold", 1.00, 1.02),
    ("Z5b", "Aerobic capacity", 1.03, 1.06),
    ("Z5c", "Anaerobic capacity", 1.06, None),
]

# Fallback when only max HR is known: approximate, fractions of max HR
MAXHR_ZONES = [
    ("Z1", "Recovery", 0.50, 0.60),
    ("Z2", "Endurance", 0.60, 0.70),
    ("Z3", "Tempo", 0.70, 0.80),
    ("Z4", "Threshold", 0.80, 0.90),
    ("Z5", "VO2max+", 0.90, 1.00),
]

RPE = {"Z1": "1–2", "Z2": "2–3", "Z3": "4–5", "Sweet spot": "5–6", "Z4": "6–7",
       "Z5": "8–9", "Z6": "9–10", "Z7": "10"}


def _band(base, lo, hi):
    return (round(base * lo) if lo is not None else None, round(base * hi) if hi is not None else None)


def _contiguous(base, table):
    """Zones without gaps or overlaps: each zone starts 1 unit above the previous top."""
    out, prev_hi = [], None
    for z, name, lo, hi in table:
        b_lo = prev_hi + 1 if prev_hi is not None else (round(base * lo) if lo is not None else None)
        b_hi = round(base * hi) if hi is not None else None
        out.append((z, name, lo, hi, b_lo, b_hi))
        prev_hi = b_hi
    return out


def power_zones(ftp: int):
    if ftp <= 0:
        raise ValueError("FTP must be positive")
    out = []
    for z, name, lo, hi, w_lo, w_hi in _contiguous(ftp, POWER_ZONES):
        out.append({"zone": z, "name": name, "pct_low": lo, "pct_high": hi,
                    "watts_low": w_lo, "watts_high": w_hi, "rpe": RPE[z]})
    ss_lo, ss_hi = _band(ftp, *SWEET_SPOT)
    out.insert(3, {  # list sweet spot between tempo and threshold
        "zone": "SS", "name": "Sweet spot", "pct_low": SWEET_SPOT[0], "pct_high": SWEET_SPOT[1],
                   "watts_low": ss_lo, "watts_high": ss_hi, "rpe": RPE["Sweet spot"]})
    return out


def hr_zones(lthr: int | None = None, max_hr: int | None = None):
    if lthr:
        table, base, basis = LTHR_ZONES, lthr, "lthr"
    elif max_hr:
        table, base, basis = MAXHR_ZONES, max_hr, "max_hr_approximate"
    else:
        return None
    zones = []
    for z, name, lo, hi, b_lo, b_hi in _contiguous(base, table):
        zones.append({"zone": z, "name": name, "bpm_low": b_lo, "bpm_high": b_hi})
    return {"basis": basis, "zones": zones}


def summary(ftp=None, lthr=None, max_hr=None, weight=None):
    out = {"ftp_w": ftp, "lthr": lthr, "max_hr": max_hr, "weight_kg": weight}
    if ftp:
        out["power"] = power_zones(ftp)
        if weight:
            out["w_per_kg"] = round(ftp / weight, 2)
    out["heart_rate"] = hr_zones(lthr, max_hr)
    return out


def _rng(lo, hi, unit):
    if lo is None:
        return f"< {hi + 1} {unit}"
    if hi is None:
        return f"> {lo - 1} {unit}"
    return f"{lo}–{hi} {unit}"


def to_markdown(s) -> str:
    L = []
    if s.get("power"):
        head = f"### Power zones — FTP {s['ftp_w']} W"
        if s.get("w_per_kg"):
            head += f" ({s['w_per_kg']} W/kg)"
        L += [head, "", "| Zone | Name | % FTP | Watts | RPE |", "|---|---|---|---|---|"]
        for z in s["power"]:
            pct = _rng(round(z["pct_low"] * 100) if z["pct_low"] is not None else None,
                       round(z["pct_high"] * 100) if z["pct_high"] is not None else None, "%")
            L.append(f"| {z['zone']} | {z['name']} | {pct} | {_rng(z['watts_low'], z['watts_high'], 'W')} | {z['rpe']} |")
    hr = s.get("heart_rate")
    if hr:
        basis = f"LTHR {s['lthr']} bpm" if hr["basis"] == "lthr" else f"max HR {s['max_hr']} bpm (approximate)"
        L += ["", f"### Heart-rate zones — {basis}", "", "| Zone | Name | bpm |", "|---|---|---|"]
        for z in hr["zones"]:
            L.append(f"| {z['zone']} | {z['name']} | {_rng(z['bpm_low'], z['bpm_high'], 'bpm')} |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ftp", type=int)
    ap.add_argument("--lthr", type=int, help="lactate threshold heart rate")
    ap.add_argument("--max-hr", type=int)
    ap.add_argument("--weight", type=float, help="kg, for W/kg")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a = ap.parse_args()
    if not (a.ftp or a.lthr or a.max_hr):
        sys.exit("Give at least one of --ftp, --lthr, --max-hr")
    s = summary(a.ftp, a.lthr, a.max_hr, a.weight)
    print(json.dumps(s, indent=2) if a.format == "json" else to_markdown(s))


if __name__ == "__main__":
    main()
