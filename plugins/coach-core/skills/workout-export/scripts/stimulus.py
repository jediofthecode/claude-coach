#!/usr/bin/env python3
"""Do two versions of a cycling session give the same training stimulus?

Used for the outdoor alternative of an indoor session (or the reverse): the
athlete must not lose out by riding one version instead of the other.

    python3 stimulus.py <indoor.json> <outdoor.json> [--format json|text]

Both files are canonical workout JSON (references/workout-schema.md) with
power targets as a fraction of FTP. Each version is measured against its own
FTP (indoor vs outdoor), so % FTP is the right unit to compare.

Measured per version:
- minutes in three intensity bands: endurance (< 76% FTP), tempo to
  threshold (76-105%: tempo, sweet spot, threshold) and above threshold
  (> 105%: VO2max and up);
- the time-weighted average intensity of the work (>= 76%);
- planned load: sum over steps of hours x IF^2 x 100 (step IF = the middle of
  its target range); a TSS-style estimate, not NP-based.

Same stimulus when, against the reference (first) version:
- minutes in each work band are within 10% (or 1 minute),
- the average work intensity is within 3% FTP,
- load is no more than 10% lower; for an endurance ride (no work above
  76%), load is within 10% either way, since the endurance is the session.
In an interval session the endurance riding around the work may be longer
outdoors (riding to a climb, descents as recovery): extra load from it is a
note to check against the day's time, not a different stimulus. Open steps
(no target) count as endurance.

Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import workout_export as wx  # noqa: E402

BANDS = (("endurance", 0.0, 0.76), ("tempo_to_threshold", 0.76, 1.05), ("above_threshold", 1.05, 99.0))
WORK = ("tempo_to_threshold", "above_threshold")
BAND_TOL, BAND_MIN_TOL_MIN, INTENSITY_TOL, LOAD_TOL = 0.10, 1.0, 0.03, 0.10


class StimulusError(Exception):
    pass


def _intensity(step) -> float:
    t = step.get("target")
    if not t:
        return 0.5  # open step: easy riding
    if t.get("type") != "power_pct":
        raise StimulusError("only cycling workouts with power targets (power_pct) can be compared")
    a, b = wx.power_range(t)
    return (a + b) / 2


def profile(w: dict) -> dict:
    wx.validate(w)
    if w["sport"] != "cycling":
        raise StimulusError("stimulus comparison is for cycling workouts")
    bands = {name: 0.0 for name, _, _ in BANDS}
    load = work_s = work_weighted = 0.0
    for s in wx.flatten(w["steps"]):
        sec = float(s["duration_s"])
        x = _intensity(s)
        load += sec / 3600 * x * x * 100
        for name, lo, hi in BANDS:
            if lo <= x < hi:
                bands[name] += sec
        if x >= 0.76:
            work_s += sec
            work_weighted += sec * x
    return {"minutes": round(sum(bands.values()) / 60, 1),
            "bands_min": {k: round(v / 60, 1) for k, v in bands.items()},
            "work_intensity": round(work_weighted / work_s, 3) if work_s else None,
            "load": round(load, 1)}


def _close(ref: float, other: float, rel: float, abs_tol: float = 0.0) -> bool:
    return abs(other - ref) <= max(abs(ref) * rel, abs_tol)


def compare(reference: dict, alternative: dict) -> dict:
    a, b = profile(reference), profile(alternative)
    issues = []
    for band in WORK:
        x, y = a["bands_min"][band], b["bands_min"][band]
        if not _close(x, y, BAND_TOL, BAND_MIN_TOL_MIN):
            issues.append(f"{band.replace('_', ' ')}: {y} min vs {x} min ({_pct(x, y)})")
    ia, ib = a["work_intensity"], b["work_intensity"]
    if (ia is None) != (ib is None):
        issues.append("one version has work above 76% FTP and the other has none")
    elif ia is not None and abs(ia - ib) > INTENSITY_TOL + 1e-9:
        issues.append(f"work intensity: {ib:.0%} vs {ia:.0%} FTP")
    notes = []
    load = f"load: {b['load']} vs {a['load']} ({_pct(a['load'], b['load'])})"
    if b["load"] < a["load"] * (1 - LOAD_TOL):
        issues.append(load)
    elif b["load"] > a["load"] * (1 + LOAD_TOL):
        if ia is None:
            issues.append(load)
        else:
            notes.append(load + f", from extra endurance riding ({b['minutes']} vs {a['minutes']} min)")
    return {"same_stimulus": not issues, "issues": issues, "notes": notes, "reference": a, "alternative": b}


def _pct(ref: float, other: float) -> str:
    return f"{(other - ref) / ref:+.0%}" if ref else "new"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference", help="the session as planned (usually indoor)")
    ap.add_argument("alternative", help="the other version (usually outdoor)")
    ap.add_argument("--format", choices=("json", "text"), default="text")
    a = ap.parse_args(argv)
    try:
        ws = [json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in (a.reference, a.alternative)]
        r = compare(*ws)
    except (StimulusError, wx.WorkoutError, json.JSONDecodeError, OSError) as e:
        sys.exit(f"error: {e}")
    if a.format == "json":
        print(json.dumps(r, indent=2))
        return
    print("same stimulus" if r["same_stimulus"] else "NOT the same stimulus:")
    for i in r["issues"]:
        print(f"- {i}")
    for n in r["notes"]:
        print(f"note: {n}")
    for k in ("reference", "alternative"):
        p = r[k]
        print(f"{k}: {p['minutes']} min, work {p['bands_min']['tempo_to_threshold']}' tempo-threshold + "
              f"{p['bands_min']['above_threshold']}' above, avg {p['work_intensity'] or 0:.0%} FTP, load {p['load']}")


if __name__ == "__main__":
    main()
