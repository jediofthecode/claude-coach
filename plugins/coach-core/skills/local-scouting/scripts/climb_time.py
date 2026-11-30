#!/usr/bin/env python3
"""Estimate how long a climb takes at a given power (steady-state physics model).

An estimate only: wind, surface, gradient changes and pacing all matter. Times
the athlete has actually ridden always take precedence.

Stdlib only.

Usage:
  python3 climb_time.py --length-km 3.2 --gradient 5.5 --rider-kg 78 --power 270 [--bike-kg 9]
  python3 climb_time.py ... --power 270 --power 300   # several powers at once
"""
from __future__ import annotations

import argparse
import json
import math

G = 9.81
DEFAULTS = {"bike_kg": 9.0, "crr": 0.005, "cda": 0.32, "rho": 1.2, "drivetrain_loss": 0.03}


def speed_ms(power_w: float, gradient_pct: float, total_kg: float, crr=DEFAULTS["crr"],
             cda=DEFAULTS["cda"], rho=DEFAULTS["rho"], loss=DEFAULTS["drivetrain_loss"]) -> float:
    """Solve wheel power = gravity + rolling + aero for speed (bisection)."""
    theta = math.atan(gradient_pct / 100)
    p_wheel = power_w * (1 - loss)

    def need(v):
        return total_kg * G * v * (math.sin(theta) + crr * math.cos(theta)) + 0.5 * rho * cda * v ** 3

    lo, hi = 0.0, 30.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if need(mid) < p_wheel:
            lo = mid
        else:
            hi = mid
    return lo


def climb_minutes(length_km: float, gradient_pct: float, rider_kg: float, power_w: float,
                  bike_kg: float = DEFAULTS["bike_kg"]) -> float:
    if min(length_km, rider_kg, power_w) <= 0:
        raise ValueError("length, rider mass and power must be positive")
    v = speed_ms(power_w, gradient_pct, rider_kg + bike_kg)
    return round(length_km * 1000 / v / 60, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--length-km", type=float, required=True)
    ap.add_argument("--gradient", type=float, required=True, help="average gradient in %%")
    ap.add_argument("--rider-kg", type=float, required=True)
    ap.add_argument("--bike-kg", type=float, default=DEFAULTS["bike_kg"])
    ap.add_argument("--power", type=float, action="append", required=True)
    ap.add_argument("--format", choices=["text", "json"], default="text")
    a = ap.parse_args()
    rows = [{"power_w": p, "minutes": climb_minutes(a.length_km, a.gradient, a.rider_kg, p, a.bike_kg)}
            for p in a.power]
    if a.format == "json":
        print(json.dumps({"length_km": a.length_km, "gradient_pct": a.gradient, "estimates": rows,
                          "note": "Physics estimate; replace with ridden times when known."}, indent=2))
    else:
        for r in rows:
            print(f"{r['power_w']:.0f} W: ~{r['minutes']}' (estimate)")


if __name__ == "__main__":
    main()
