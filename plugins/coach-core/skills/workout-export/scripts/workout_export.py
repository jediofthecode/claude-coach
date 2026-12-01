#!/usr/bin/env python3
"""Render a workout (canonical JSON) to training-platform files.

Formats:
  zwo  Zwift workout (cycling)                      targets as % FTP
  erg  ERG file for trainer apps (cycling)          absolute watts, needs --ftp
  mrc  MRC file for trainer apps (cycling)          % FTP
  fit  Garmin FIT workout (cycling and running)     % FTP power, pace or HR

--outdoor (fit only) writes a file for riding or running outside: efforts stay
timed, everything in between waits for the lap button (see OUTDOOR RULES).

Stdlib only.

Usage:
  python3 workout_export.py workout.json --format zwo [--format fit ...] [--ftp 295] [--out DIR]
  python3 workout_export.py workout.json --format fit --outdoor [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import struct
import sys
import time
from xml.sax.saxutils import escape, quoteattr

STEP_TYPES = {"warmup", "steady", "interval", "recovery", "cooldown", "free", "repeat"}
FORMATS_BY_SPORT = {"cycling": {"zwo", "erg", "mrc", "fit"}, "running": {"fit"}}


class WorkoutError(ValueError):
    pass


# ---------------------------------------------------------------- validation

def validate(w: dict) -> dict:
    if w.get("sport") not in FORMATS_BY_SPORT:
        raise WorkoutError("sport must be 'cycling' or 'running'")
    if not w.get("name"):
        raise WorkoutError("workout needs a name")
    if not w.get("steps"):
        raise WorkoutError("workout needs at least one step")

    def check(steps, depth=0):
        for i, s in enumerate(steps):
            t = s.get("type")
            where = f"step {i + 1} ({t})"
            if t not in STEP_TYPES:
                raise WorkoutError(f"{where}: unknown type; use one of {sorted(STEP_TYPES)}")
            if t == "repeat":
                if depth:
                    raise WorkoutError(f"{where}: nested repeats are not supported")
                if int(s.get("count", 0)) < 1 or not s.get("steps"):
                    raise WorkoutError(f"{where}: needs count >= 1 and steps")
                check(s["steps"], depth + 1)
                continue
            if int(s.get("duration_s", 0)) <= 0:
                raise WorkoutError(f"{where}: needs duration_s > 0")
            tgt = s.get("target")
            if t == "free" or not tgt:
                continue  # open step; formats that need targets reject it at render time
            tt = tgt.get("type")
            if tt == "power_pct":
                if not any(k in tgt for k in ("value", "from", "low")):
                    raise WorkoutError(f"{where}: power_pct needs value, from/to or low/high")
                if w["sport"] != "cycling":
                    raise WorkoutError(f"{where}: power targets are for cycling")
            elif tt == "pace":
                if not ("low_s_per_km" in tgt and "high_s_per_km" in tgt):
                    raise WorkoutError(f"{where}: pace needs low_s_per_km and high_s_per_km")
            elif tt == "hr":
                if not ("low_bpm" in tgt and "high_bpm" in tgt):
                    raise WorkoutError(f"{where}: hr needs low_bpm and high_bpm")
            else:
                raise WorkoutError(f"{where}: target type must be power_pct, pace or hr")

    check(w["steps"])
    return w


def power_range(tgt) -> tuple[float, float]:
    """(start, end) as fraction of FTP. Steady values give start == end."""
    if "value" in tgt:
        return float(tgt["value"]), float(tgt["value"])
    if "from" in tgt:
        return float(tgt["from"]), float(tgt["to"])
    return float(tgt["low"]), float(tgt["high"])


def is_ramp(tgt) -> bool:
    return "from" in tgt


def flatten(steps):
    for s in steps:
        if s["type"] == "repeat":
            for _ in range(int(s["count"])):
                yield from s["steps"]
        else:
            yield s


def total_seconds(w) -> int:
    return sum(int(s["duration_s"]) for s in flatten(w["steps"]))


# ---------------------------------------------------------------- Zwift .zwo

def to_zwo(w: dict) -> str:
    if w["sport"] != "cycling":
        raise WorkoutError("zwo export supports cycling only")

    def p(x):
        return f"{x:.3f}".rstrip("0").rstrip(".")

    def cad(s):
        return f' Cadence="{int(s["cadence"])}"' if s.get("cadence") else ""

    def text(s):
        return f'\n      <textevent timeoffset="0" message={quoteattr(s["note"])}/>' if s.get("note") else ""

    def tag(name, attrs, s):
        body = text(s)
        return f"    <{name} {attrs}{cad(s)}" + (f">{body}\n    </{name}>" if body else "/>")

    def single(s):
        d = int(s["duration_s"])
        t = s["type"]
        if t == "free" or not s.get("target"):
            return tag("FreeRide", f'Duration="{d}" FlatRoad="1"', s)
        tgt = s["target"]
        if tgt["type"] != "power_pct":
            raise WorkoutError("zwo export needs power_pct targets")
        a, b = power_range(tgt)
        if t == "warmup" and is_ramp(tgt):
            return tag("Warmup", f'Duration="{d}" PowerLow="{p(a)}" PowerHigh="{p(b)}"', s)
        if t == "cooldown" and is_ramp(tgt):
            return tag("Cooldown", f'Duration="{d}" PowerLow="{p(a)}" PowerHigh="{p(b)}"', s)
        if is_ramp(tgt):
            return tag("Ramp", f'Duration="{d}" PowerLow="{p(a)}" PowerHigh="{p(b)}"', s)
        return tag("SteadyState", f'Duration="{d}" Power="{p((a + b) / 2)}"', s)

    lines = []
    for s in w["steps"]:
        if s["type"] != "repeat":
            lines.append(single(s))
            continue
        inner = s["steps"]
        two_steady = (len(inner) == 2 and all(
            x["type"] != "free" and x.get("target") and x["target"]["type"] == "power_pct" and not is_ramp(x["target"])
            for x in inner))
        if two_steady:
            on, off = inner
            a1, b1 = power_range(on["target"])
            a2, b2 = power_range(off["target"])
            c = ""
            if on.get("cadence"):
                c += f' Cadence="{int(on["cadence"])}"'
            if off.get("cadence"):
                c += f' CadenceResting="{int(off["cadence"])}"'
            lines.append(
                f'    <IntervalsT Repeat="{int(s["count"])}" OnDuration="{int(on["duration_s"])}" '
                f'OffDuration="{int(off["duration_s"])}" OnPower="{p((a1 + b1) / 2)}" '
                f'OffPower="{p((a2 + b2) / 2)}"{c}/>')
        else:
            for _ in range(int(s["count"])):
                lines.extend(single(x) for x in inner)

    return (
        "<workout_file>\n"
        f"  <author>{escape(w.get('author', 'claude-coach'))}</author>\n"
        f"  <name>{escape(w['name'])}</name>\n"
        f"  <description>{escape(w.get('description', ''))}</description>\n"
        "  <sportType>bike</sportType>\n"
        "  <tags/>\n"
        "  <workout>\n" + "\n".join(lines) + "\n  </workout>\n</workout_file>\n"
    )


# ---------------------------------------------------------------- .erg / .mrc

def _course(w: dict, absolute: bool, ftp: int | None) -> str:
    if w["sport"] != "cycling":
        raise WorkoutError("erg/mrc export supports cycling only")
    if absolute and not ftp:
        raise WorkoutError("erg export needs --ftp (absolute watts)")
    t = 0.0
    rows = []
    for s in flatten(w["steps"]):
        if s["type"] == "free" or not s.get("target") or s["target"]["type"] != "power_pct":
            raise WorkoutError("erg/mrc need a power_pct target on every step (no free steps)")
        a, b = power_range(s["target"])
        if not is_ramp(s["target"]):
            a = b = (a + b) / 2
        mins = int(s["duration_s"]) / 60
        conv = (lambda x: round(x * ftp)) if absolute else (lambda x: round(x * 100, 1))
        rows.append(f"{t:.2f}\t{conv(a)}")
        t += mins
        rows.append(f"{t:.2f}\t{conv(b)}")
    unit = "WATTS" if absolute else "PERCENT"
    header = ["[COURSE HEADER]", "VERSION = 2", "UNITS = ENGLISH",
              f"DESCRIPTION = {w.get('description', '')}".rstrip(),
              f"FILE NAME = {w['name']}"]
    if absolute:
        header.append(f"FTP = {ftp}")
    header += [f"MINUTES {unit}", "[END COURSE HEADER]", "[COURSE DATA]"]
    return "\n".join(header + rows + ["[END COURSE DATA]", ""])


def to_erg(w, ftp):
    return _course(w, True, ftp)


def to_mrc(w, ftp=None):
    return _course(w, False, None)


# ---------------------------------------------------------------- Garmin .fit

FIT_EPOCH = 631065600  # 1989-12-31T00:00:00Z
_CRC = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
        0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]


def fit_crc(data: bytes, crc: int = 0) -> int:
    for byte in data:
        tmp = _CRC[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ _CRC[byte & 0xF]
        tmp = _CRC[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ _CRC[(byte >> 4) & 0xF]
    return crc


ENUM, UINT16, UINT32, STRING = 0x00, 0x84, 0x86, 0x07
SPORT = {"running": 1, "cycling": 2}
INTENSITY = {"warmup": 2, "cooldown": 3, "recovery": 4, "interval": 0, "steady": 0, "free": 0}
DUR_TIME, DUR_OPEN, DUR_REPEAT = 0, 5, 6
TGT_SPEED, TGT_HR, TGT_OPEN, TGT_POWER = 0, 1, 2, 4
NAME_LEN = 32


def _define(local: int, global_num: int, fields) -> bytes:
    out = struct.pack("<BBBHB", 0x40 | local, 0, 0, global_num, len(fields))
    for num, size, base in fields:
        out += struct.pack("<BBB", num, size, base)
    return out


def _string(s: str, size: int) -> bytes:
    b = s.encode("utf-8")[: size - 1]
    return b + b"\x00" * (size - len(b))


# OUTDOOR RULES. Outside, the athlete can't be at the bottom of the climb when a
# warm-up timer runs out, so only the efforts are timed (they are the training
# and must not be cut short); the steps around them wait for the lap button:
#   warmup              open: "Warm up ~15', lap at start"
#   interval / steady   timed (a long endurance ride stays timed too, as guidance)
#   recovery            timed for the planned rest (a guaranteed minimum), then an
#                       open "To start, lap when ready" step for the descent or turn
#   free                open
#   cooldown            open: "Cool down / home, lap to end"
#   end                 if the last step is timed, an open "Ride home, lap to end"
#                       is added, so the device never ends the workout mid-road
DEFAULT_NAMES = {"warmup": "Warm up", "cooldown": "Cool down / home", "free": "Free",
                 "steady": "Steady", "interval": "Interval", "recovery": "Recover"}
TO_START = "To start, lap when ready"
RIDE_HOME = "Ride home, lap to end"


def fit_name(name: str, suffix: str = "") -> str:
    """name + suffix within the device's field; the name is shortened, never the
    suffix (it holds the duration or the lap cue)."""
    room = NAME_LEN - 1 - len(suffix.encode())
    while len(name.encode()) > room:
        name = name[:-1]
    return name.rstrip() + suffix


def fmt_duration(seconds: int) -> str:
    """15' for whole minutes, 1h30' from an hour, else m:ss."""
    m, sec = divmod(int(seconds), 60)
    if sec:
        return f"{m}:{sec:02d}"
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}h{m:02d}'" if m else f"{h}h"
    return f"{m}'"


def fit_steps(w: dict, outdoor: bool = False) -> list[dict]:
    """Flatten into FIT workout_step records (repeats become a repeat step).
    outdoor=True applies the OUTDOOR RULES above."""
    out = []

    def add(s, open_name=None, timed_name=None):
        name = s.get("name") or (DEFAULT_NAMES[s["type"]] if outdoor else s["type"].capitalize())
        rec = {"name": fit_name(*timed_name) if timed_name else fit_name(name),
               "duration_type": DUR_TIME, "duration_value": int(s["duration_s"]) * 1000,
               "target_type": TGT_OPEN, "target_value": 0, "low": 0, "high": 0,
               "intensity": INTENSITY[s["type"]]}
        if open_name:
            rec.update(name=fit_name(name, open_name.format(dur=fmt_duration(s["duration_s"]))),
                       duration_type=DUR_OPEN, duration_value=0)
        tgt = s.get("target")
        if s["type"] != "free" and tgt:
            if tgt["type"] == "power_pct":
                a, b = power_range(tgt)
                lo, hi = sorted((a, b))
                if lo == hi:  # give the device a small band around a single value
                    lo, hi = lo - 0.02, hi + 0.02
                rec.update(target_type=TGT_POWER, low=round(lo * 100), high=round(hi * 100))  # % FTP
            elif tgt["type"] == "pace":
                slow, fast = sorted((tgt["low_s_per_km"], tgt["high_s_per_km"]), reverse=True)
                rec.update(target_type=TGT_SPEED,
                           low=round(1000 / slow * 1000), high=round(1000 / fast * 1000))  # mm/s
            elif tgt["type"] == "hr":
                rec.update(target_type=TGT_HR, low=int(tgt["low_bpm"]) + 100,
                           high=int(tgt["high_bpm"]) + 100)  # +100 = absolute bpm
        out.append(rec)
        return rec

    def add_outdoor(s):
        t = s["type"]
        if t == "warmup":
            add(s, open_name=" ~{dur}, lap at start")
        elif t == "cooldown":
            add(s, open_name=", lap to end")
        elif t == "free":
            add(s, open_name=" ~{dur}, lap")
        elif t == "recovery":
            rest = add(s, timed_name=(s.get("name") or DEFAULT_NAMES["recovery"], f" {fmt_duration(s['duration_s'])}"))
            nxt = dict(rest, name=TO_START, duration_type=DUR_OPEN, duration_value=0)
            out.append(nxt)
        else:
            add(s, timed_name=(s.get("name") or DEFAULT_NAMES[t], f" {fmt_duration(s['duration_s'])}"))

    step = add_outdoor if outdoor else add
    for s in w["steps"]:
        if s["type"] == "repeat":
            first = len(out)
            for x in s["steps"]:
                step(x)
            out.append({"name": f"Repeat x{int(s['count'])}", "duration_type": DUR_REPEAT,
                        "duration_value": first, "target_type": TGT_OPEN,
                        "target_value": int(s["count"]), "low": 0, "high": 0, "intensity": 0})
        else:
            step(s)
    if outdoor and out[-1]["duration_type"] != DUR_OPEN:
        out.append({"name": RIDE_HOME if w["sport"] == "cycling" else "Run home, lap to end",
                    "duration_type": DUR_OPEN, "duration_value": 0, "target_type": TGT_OPEN,
                    "target_value": 0, "low": 0, "high": 0, "intensity": INTENSITY["cooldown"]})
    return out


def to_fit(w: dict, ftp=None, created: int | None = None, outdoor: bool = False) -> bytes:
    steps = fit_steps(w, outdoor)
    created = int(created if created is not None else time.time()) - FIT_EPOCH
    body = b""
    # file_id: type, manufacturer (255 = development), product, time_created
    body += _define(0, 0, [(0, 1, ENUM), (1, 2, UINT16), (2, 2, UINT16), (4, 4, UINT32)])
    body += struct.pack("<BBHHI", 0, 5, 255, 0, created)
    # workout: sport, num_valid_steps, wkt_name
    body += _define(1, 26, [(4, 1, ENUM), (6, 2, UINT16), (8, NAME_LEN, STRING)])
    body += struct.pack("<BBH", 1, SPORT[w["sport"]], len(steps)) + _string(w["name"], NAME_LEN)
    # workout_step
    body += _define(2, 27, [(254, 2, UINT16), (0, NAME_LEN, STRING), (1, 1, ENUM), (2, 4, UINT32),
                            (3, 1, ENUM), (4, 4, UINT32), (5, 4, UINT32), (6, 4, UINT32), (7, 1, ENUM)])
    for i, s in enumerate(steps):
        body += (struct.pack("<BH", 2, i) + _string(s["name"], NAME_LEN)
                 + struct.pack("<BIBIIIB", s["duration_type"], s["duration_value"], s["target_type"],
                               s["target_value"], s["low"], s["high"], s["intensity"]))
    header = struct.pack("<BBHI4s", 14, 0x20, 2132, len(body), b".FIT")
    header += struct.pack("<H", fit_crc(header))
    data = header + body
    return data + struct.pack("<H", fit_crc(data))


# ---------------------------------------------------------------- CLI

RENDERERS = {"zwo": (to_zwo, "w"), "erg": (to_erg, "w"), "mrc": (to_mrc, "w"), "fit": (to_fit, "wb")}


def slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "workout"


def export(w: dict, formats, out_dir: pathlib.Path, ftp=None, outdoor: bool = False) -> list[pathlib.Path]:
    validate(w)
    allowed = FORMATS_BY_SPORT[w["sport"]]
    bad = [f for f in formats if f not in allowed]
    if bad:
        raise WorkoutError(f"{w['sport']} workouts can be exported as {sorted(allowed)}, not {bad}")
    if outdoor and set(formats) != {"fit"}:
        raise WorkoutError("--outdoor is for Garmin .fit only; zwo/erg/mrc are indoor formats")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for f in formats:
        fn, mode = RENDERERS[f]
        content = fn(w) if f in ("zwo",) else fn(w, ftp, outdoor=outdoor) if f == "fit" else fn(w, ftp)
        path = out_dir / f"{slug(w.get('file_name') or w['name'])}.{f}"
        with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
            fh.write(content)
        paths.append(path)
    return paths


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workout", help="workout JSON file (see references/workout-schema.md)")
    ap.add_argument("--format", action="append", required=True, choices=sorted(RENDERERS))
    ap.add_argument("--ftp", type=int, help="FTP in watts (required for erg)")
    ap.add_argument("--out", default=".", help="output directory")
    ap.add_argument("--outdoor", action="store_true",
                    help="fit only: time the efforts, lap button for warm-up, getting to the start and cool-down")
    a = ap.parse_args()
    with open(a.workout, encoding="utf-8") as f:
        w = json.load(f)
    try:
        paths = export(w, a.format, pathlib.Path(a.out), a.ftp, a.outdoor)
    except WorkoutError as e:
        sys.exit(f"error: {e}")
    print(json.dumps({"files": [str(p) for p in paths],
                      "total_minutes": round(total_seconds(w) / 60)}, indent=2))


if __name__ == "__main__":
    main()
