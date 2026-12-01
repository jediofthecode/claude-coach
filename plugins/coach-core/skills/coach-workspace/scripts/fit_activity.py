#!/usr/bin/env python3
"""Read the summary of a Garmin .fit activity file (stdlib only).

Decodes the FIT binary format far enough to pull the per-session summary a
device writes at the end of a recording (sport, start, timer time, distance,
HR, power, NP, IF, TSS) plus the file's device identity. The
second-by-second records (power, HR, cadence, speed, distance) give NP when
the device didn't write it (Zwift doesn't) and, with --streams, the streams
session-review compares with the planned workout rep by rep.

Handles: little- and big-endian messages, compressed-timestamp headers,
developer fields, invalid-value sentinels, chained FIT files, .fit.gz.
Multi-sport files give one summary per session.

Usage (importing goes through activity_store.py):
  python3 fit_activity.py FILE.fit                       session summaries
  python3 fit_activity.py FILE.fit --streams [--session N] > streams.json
"""
from __future__ import annotations

import gzip
import json
import struct
import sys
from datetime import datetime, timedelta, timezone

FIT_EPOCH = 631065600  # 1989-12-31T00:00:00Z as Unix time

# global message numbers
FILE_ID, RECORD, SESSION, ACTIVITY = 0, 20, 18, 34
MAX_TZ_OFFSET_S = 14 * 3600  # real UTC offsets are -12h..+14h; anything else is a bad local_timestamp
FILE_TYPE_ACTIVITY = 4

# base type number (low 5 bits) -> (struct code, invalid value)
BASE = {
    0x00: ("B", 0xFF), 0x01: ("b", 0x7F), 0x02: ("B", 0xFF),
    0x03: ("h", 0x7FFF), 0x04: ("H", 0xFFFF), 0x05: ("i", 0x7FFFFFFF),
    0x06: ("I", 0xFFFFFFFF), 0x07: (None, None), 0x08: ("f", None),
    0x09: ("d", None), 0x0A: ("B", 0x00), 0x0B: ("H", 0x0000),
    0x0C: ("I", 0x00000000), 0x0D: ("B", 0xFF), 0x0E: ("q", 0x7FFFFFFFFFFFFFFF),
    0x0F: ("Q", 0xFFFFFFFFFFFFFFFF), 0x10: ("Q", 0x0000000000000000),
}

# FIT profile: sport / sub_sport enums -> intervals.icu activity type
SPORT = {1: "Run", 2: "Ride", 5: "Swim", 11: "Walk", 17: "Hike", 4: "Workout",
         10: "WeightTraining", 15: "Rowing", 12: "NordicSki"}
SUB_SPORT_TYPE = {
    (2, 6): "VirtualRide",      # indoor_cycling
    (2, 58): "VirtualRide",     # virtual_activity
    (2, 8): "MountainBikeRide",
    (2, 46): "GravelRide",
    (2, 12): "TrackRide",       # track_cycling
    (1, 1): "VirtualRun",       # treadmill
    (1, 58): "VirtualRun",
    (1, 3): "TrailRun",
}

# session message fields we keep: number -> (name, scale)
SESSION_FIELDS = {
    2: ("start_time", None), 5: ("sport", None), 6: ("sub_sport", None),
    7: ("total_elapsed_time", 1000), 8: ("total_timer_time", 1000),
    9: ("total_distance", 100), 11: ("total_calories", None),
    16: ("avg_heart_rate", None), 17: ("max_heart_rate", None),
    20: ("avg_power", None), 21: ("max_power", None), 22: ("total_ascent", None),
    34: ("normalized_power", None), 35: ("training_stress_score", 10),
    36: ("intensity_factor", 1000), 45: ("threshold_power", None),
    253: ("timestamp", None),
}
FILE_ID_FIELDS = {0: ("type", None), 1: ("manufacturer", None), 2: ("product", None),
                  3: ("serial_number", None), 4: ("time_created", None)}
ACTIVITY_FIELDS = {253: ("timestamp", None), 5: ("local_timestamp", None)}
RECORD_FIELDS = {253: ("timestamp", None), 7: ("power", None), 3: ("heart_rate", None),
                 4: ("cadence", None), 5: ("distance", 100), 6: ("speed", 1000),
                 73: ("enhanced_speed", 1000)}
WANTED = {FILE_ID: FILE_ID_FIELDS, RECORD: RECORD_FIELDS, SESSION: SESSION_FIELDS,
          ACTIVITY: ACTIVITY_FIELDS}


class FitError(Exception):
    pass


def crc16(data: bytes, crc: int = 0) -> int:
    table = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
             0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    for b in data:
        t = table[crc & 0xF]
        crc = ((crc >> 4) & 0x0FFF) ^ t ^ table[b & 0xF]
        t = table[crc & 0xF]
        crc = ((crc >> 4) & 0x0FFF) ^ t ^ table[(b >> 4) & 0xF]
    return crc


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data


def _value(raw: bytes, base: int, little: bool, scale):
    code, invalid = BASE.get(base & 0x1F, (None, None))
    if code is None:  # string or unknown type
        if base & 0x1F == 0x07:
            s = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
            return s or None
        return None
    size = struct.calcsize(code)
    if len(raw) < size:
        return None
    v = struct.unpack(("<" if little else ">") + code, raw[:size])[0]  # first element of arrays
    if invalid is not None and v == invalid:
        return None
    if isinstance(v, float) and v != v:
        return None
    return v / scale if scale else v


def decode(data: bytes, check_crc: bool = True) -> list[tuple[int, dict]]:
    """Return [(global message number, {field name: value})] for the messages we keep."""
    out, pos = [], 0
    while pos < len(data):  # chained FIT files
        if len(data) - pos < 12:
            break
        hsize = data[pos]
        if hsize not in (12, 14) or data[pos + 8:pos + 12] != b".FIT":
            raise FitError("not a FIT file (bad header)")
        size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
        start, end = pos + hsize, pos + hsize + size
        if end + 2 > len(data):
            raise FitError("FIT file is truncated")
        if check_crc and crc16(data[pos:end]) != struct.unpack("<H", data[end:end + 2])[0]:
            raise FitError("FIT file is corrupt (CRC mismatch)")
        out += _messages(data[start:end])
        pos = end + 2
    return out


def _messages(body: bytes) -> list[tuple[int, dict]]:
    defs, out, p, last_ts = {}, [], 0, None
    while p < len(body):
        h = body[p]
        p += 1
        compressed = h & 0x80
        if compressed:
            local = (h >> 5) & 0x03
        else:
            local = h & 0x0F
        if not compressed and h & 0x40:  # definition message
            arch = body[p + 1]
            little = arch == 0
            gnum = struct.unpack("<H" if little else ">H", body[p + 2:p + 4])[0]
            n = body[p + 4]
            p += 5
            fields = [tuple(body[p + 3 * i:p + 3 * i + 3]) for i in range(n)]
            p += 3 * n
            dev_size = 0
            if h & 0x20:  # developer fields: skip their bytes
                nd = body[p]
                p += 1
                dev_size = sum(body[p + 3 * i + 1] for i in range(nd))
                p += 3 * nd
            defs[local] = (gnum, little, fields, dev_size)
            continue
        if local not in defs:
            raise FitError(f"data message for undefined local type {local}")
        gnum, little, fields, dev_size = defs[local]
        wanted = WANTED.get(gnum)
        msg = {}
        for num, size, base in fields:
            raw = body[p:p + size]
            p += size
            if num == 253 and base & 0x1F == 0x06:
                ts = _value(raw, base, little, None)
                if ts is not None:
                    last_ts = ts
            if wanted and num in wanted:
                name, scale = wanted[num]
                msg[name] = _value(raw, base, little, scale)
        p += dev_size
        if compressed and last_ts is not None:
            offset = h & 0x1F
            ts = (last_ts & ~0x1F) + offset
            if ts < last_ts:
                ts += 0x20
            last_ts = ts
            if wanted and 253 in wanted:
                msg.setdefault("timestamp", ts)
        if wanted and any(v is not None for v in msg.values()):
            out.append((gnum, msg))
    return out


def fit_time(v) -> datetime:
    return datetime.fromtimestamp(v + FIT_EPOCH, tz=timezone.utc)


def normalized_power(samples: list[tuple[int, int]]) -> float | None:
    """Coggan NP from (timestamp, watts) samples: 30 s rolling mean, 4th-power average.

    Only for 1 s recordings (at least 90% of steps are 1 s); returns None otherwise,
    or with less than a minute of data.
    """
    pts = sorted((t, w) for t, w in samples if t is not None and w is not None)
    if len(pts) < 60:
        return None
    steps = [b[0] - a[0] for a, b in zip(pts, pts[1:])]
    if sum(1 for d in steps if d == 1) < 0.9 * len(steps):
        return None
    watts = [w for _, w in pts]
    run, rolled = sum(watts[:30]), []
    rolled.append(run / 30)
    for i in range(30, len(watts)):
        run += watts[i] - watts[i - 30]
        rolled.append(run / 30)
    return round((sum(x ** 4 for x in rolled) / len(rolled)) ** 0.25)


def summaries(data: bytes) -> dict:
    """Device identity and one summary per session.

    Returns {"file_type", "manufacturer", "product", "serial", "sessions": [...]}; each
    session has start_utc and start_local (naive, the athlete's local time), type, and the
    session totals. Local time comes from the activity message's local_timestamp; without
    a plausible one, the computer's time zone is used (`local_time_guessed`). Missing NP is
    worked out from the power records (`np_computed`).
    """
    msgs = decode(data)
    fid = next((m for g, m in msgs if g == FILE_ID), {})
    acts = [m for g, m in msgs if g == ACTIVITY]
    offset = None
    for a in acts:
        if a.get("timestamp") is not None and a.get("local_timestamp") is not None:
            d = a["local_timestamp"] - a["timestamp"]
            if abs(d) <= MAX_TZ_OFFSET_S:
                offset = d
                break
    sessions = []
    for g, m in msgs:
        if g != SESSION or m.get("start_time") is None:
            continue
        start = fit_time(m["start_time"])
        if offset is not None:
            local = (start + timedelta(seconds=offset)).replace(tzinfo=None)
        else:
            local = start.astimezone().replace(tzinfo=None)
        np_computed = False
        if m.get("normalized_power") is None:
            # some Garmin exports set the session timestamp to its start, so also allow elapsed time
            end = max(m.get("timestamp") or 0, m["start_time"] + int(m.get("total_elapsed_time") or 0))
            np_ = normalized_power([(r.get("timestamp"), r.get("power")) for g2, r in msgs
                                    if g2 == RECORD and r.get("timestamp") is not None
                                    and m["start_time"] <= r["timestamp"] <= end])
            if np_ is not None:
                m = {**m, "normalized_power": np_}
                np_computed = True
        sport, sub = m.get("sport"), m.get("sub_sport")
        t = SUB_SPORT_TYPE.get((sport, sub)) or SPORT.get(sport, "Workout")
        sessions.append({**m, "type": t, "start_utc": start.isoformat(timespec="seconds"),
                         "start_local": local.isoformat(timespec="seconds"),
                         "local_time_guessed": offset is None, "np_computed": np_computed})
    return {"file_type": fid.get("type"), "manufacturer": fid.get("manufacturer"),
            "product": fid.get("product"), "serial": fid.get("serial_number"),
            "time_created": fid.get("time_created"), "sessions": sessions}


def streams(data: bytes, session: int = 0) -> dict:
    """Second-by-second streams of one session, for analysing a workout rep by rep.

    Returns {"start_utc", "start_local", "sport", "type", "time": [s from start], "watts",
    "heartrate", "cadence", "velocity" (m/s), "distance" (m)}; a channel the file doesn't
    record is left out. Samples keep their recorded time, so pauses show as gaps.
    """
    info = summaries(data)
    sess = info["sessions"]
    if not sess:
        raise FitError("no session in this FIT file (not an activity?)")
    if not 0 <= session < len(sess):
        raise FitError(f"session {session} not in file ({len(sess)} sessions)")
    s = sess[session]
    t0 = s["start_time"]
    end = max(s.get("timestamp") or 0, t0 + int(s.get("total_elapsed_time") or 0))
    names = {"watts": "power", "heartrate": "heart_rate", "cadence": "cadence",
             "distance": "distance"}
    rows = {}
    for g, r in decode(data):
        ts = r.get("timestamp")
        if g != RECORD or ts is None or not t0 <= ts <= end:
            continue
        row = rows.setdefault(ts - t0, {})
        for k, f in names.items():
            if r.get(f) is not None:
                row[k] = r[f]
        v = r.get("enhanced_speed", r.get("speed"))
        if v is not None:
            row["velocity"] = v
    times = sorted(rows)
    out = {"start_utc": s["start_utc"], "start_local": s["start_local"],
           "sport": SPORT.get(s.get("sport"), "Workout"), "type": s["type"], "time": times}
    for k in ("watts", "heartrate", "cadence", "velocity", "distance"):
        if any(k in rows[t] for t in times):
            out[k] = [rows[t].get(k) for t in times]
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    try:
        data = read_bytes(args[0])
        if "--streams" in args:
            n = int(args[args.index("--session") + 1]) if "--session" in args else 0
            print(json.dumps(streams(data, n), separators=(",", ":")))
        else:
            print(json.dumps(summaries(data), indent=1))
    except (FitError, OSError, ValueError, IndexError) as e:
        sys.exit(f"error: {e}")
