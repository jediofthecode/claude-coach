#!/usr/bin/env python3
"""Thresholds from standard field tests.

Cycling FTP:
  ramp      75% of best 1-minute power (ramp test, as used by Zwift / TrainerRoad)
  20min     95% of 20-minute average power (Allen & Coggan)
  8min      90% of the average of two 8-minute efforts (Carmichael / CTS)
Heart rate:
  lthr      average HR of the last 20 minutes of a 30-minute solo time trial (Friel)
Running:
  30min     threshold pace = average pace of a 30-minute solo time trial (Friel)
  race      estimated threshold pace = pace for a ~60-minute race predicted from a
            recent race with Riegel's formula (T2 = T1 * (D2/D1)^1.06). Estimate only.

Stdlib only.

Usage:
  python3 thresholds.py ramp --best-1min 390
  python3 thresholds.py 20min --avg 305
  python3 thresholds.py 8min --avg 322 --avg 318
  python3 thresholds.py lthr --avg-last-20 168
  python3 thresholds.py 30min --distance-km 6.4
  python3 thresholds.py race --distance-km 10 --time 48:30
"""
from __future__ import annotations

import argparse
import json

RIEGEL = 1.06


def ftp_ramp(best_1min_w: float) -> int:
    return round(best_1min_w * 0.75)


def ftp_20min(avg_w: float) -> int:
    return round(avg_w * 0.95)


def ftp_8min(avgs: list[float]) -> int:
    if len(avgs) != 2:
        raise ValueError("8-minute test needs two efforts")
    return round(sum(avgs) / 2 * 0.90)


def parse_time(t: str) -> int:
    parts = [int(p) for p in t.split(":")]
    if not 2 <= len(parts) <= 3 or any(p < 0 for p in parts):
        raise ValueError(f"time must be mm:ss or h:mm:ss, got {t!r}")
    s = 0
    for p in parts:
        s = s * 60 + p
    if s <= 0:
        raise ValueError("time must be positive")
    return s


def pace_str(sec_per_km: float) -> str:
    s = round(sec_per_km)
    return f"{s // 60}:{s % 60:02d}"


def run_30min(distance_km: float) -> float:
    if distance_km <= 0:
        raise ValueError("distance must be positive")
    return 1800 / distance_km


def run_from_race(distance_km: float, time_s: int, target_min: float = 60) -> float:
    """Pace (s/km) for the distance that Riegel predicts would take ~target_min."""
    if distance_km <= 0:
        raise ValueError("distance must be positive")
    # T = time_s * (D/distance)^1.06 = target  ->  D = distance * (target/time_s)^(1/1.06)
    d = distance_km * (target_min * 60 / time_s) ** (1 / RIEGEL)
    return target_min * 60 / d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="test", required=True)
    sub.add_parser("ramp").add_argument("--best-1min", type=float, required=True)
    sub.add_parser("20min").add_argument("--avg", type=float, required=True)
    sub.add_parser("8min").add_argument("--avg", type=float, action="append", required=True)
    sub.add_parser("lthr").add_argument("--avg-last-20", type=float, required=True)
    sub.add_parser("30min").add_argument("--distance-km", type=float, required=True)
    r = sub.add_parser("race")
    r.add_argument("--distance-km", type=float, required=True)
    r.add_argument("--time", required=True, help="mm:ss or h:mm:ss")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    a = ap.parse_args()

    if a.test == "ramp":
        out = {"ftp_w": ftp_ramp(a.best_1min), "method": "ramp: 75% of best 1-min power"}
    elif a.test == "20min":
        out = {"ftp_w": ftp_20min(a.avg), "method": "20-min test: 95% of average power"}
    elif a.test == "8min":
        out = {"ftp_w": ftp_8min(a.avg), "method": "2x8-min test: 90% of the average"}
    elif a.test == "lthr":
        out = {"lthr": round(a.avg_last_20), "method": "30-min TT: average HR of the last 20 min"}
    elif a.test == "30min":
        p = run_30min(a.distance_km)
        out = {"threshold_pace_min_km": pace_str(p), "method": "30-min TT: average pace", "estimate": False}
    else:
        p = run_from_race(a.distance_km, parse_time(a.time))
        out = {"threshold_pace_min_km": pace_str(p),
               "method": "race result -> ~60-min race pace (Riegel)", "estimate": True}
    print(json.dumps(out, indent=2) if a.format == "json" else
          "  ".join(f"{k}: {v}" for k, v in out.items()))


if __name__ == "__main__":
    main()
