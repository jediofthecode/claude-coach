"""Builds small synthetic FIT activity files for the tests (encoder side of fit_activity.py)."""
import struct
from datetime import datetime, timezone

FIT_EPOCH = 631065600
UINT8, ENUM, UINT16, UINT32, UINT32Z, STRING = 0x02, 0x00, 0x84, 0x86, 0x8C, 0x07
CODE = {UINT8: ("B", 0xFF), ENUM: ("B", 0xFF), UINT16: ("H", 0xFFFF), UINT32: ("I", 0xFFFFFFFF),
        UINT32Z: ("I", 0)}


def crc16(data, crc=0):
    t = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
         0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    for b in data:
        x = t[crc & 0xF]
        crc = ((crc >> 4) & 0x0FFF) ^ x ^ t[b & 0xF]
        x = t[crc & 0xF]
        crc = ((crc >> 4) & 0x0FFF) ^ x ^ t[(b >> 4) & 0xF]
    return crc


def fit_ts(iso_utc):
    return int(datetime.fromisoformat(iso_utc).replace(tzinfo=timezone.utc).timestamp()) - FIT_EPOCH


class Builder:
    def __init__(self, little=True):
        self.little, self.body, self.defs = little, b"", {}

    def define(self, local, gnum, fields, dev_sizes=()):
        """fields: [(field number, base type)]"""
        e = "<" if self.little else ">"
        h = 0x40 | local | (0x20 if dev_sizes else 0)
        out = bytes([h, 0, 0 if self.little else 1]) + struct.pack(e + "H", gnum) + bytes([len(fields)])
        for num, base in fields:
            out += bytes([num, struct.calcsize(CODE[base][0]), base])
        if dev_sizes:
            out += bytes([len(dev_sizes)]) + b"".join(bytes([i, s, 0]) for i, s in enumerate(dev_sizes))
        self.defs[local] = (fields, sum(dev_sizes))
        self.body += out
        return self

    def data(self, local, values, compressed_ts=None):
        e = "<" if self.little else ">"
        fields, dev = self.defs[local]
        h = (0x80 | (local << 5) | (compressed_ts & 0x1F)) if compressed_ts is not None else local
        out = bytes([h])
        for num, base in fields:
            code, invalid = CODE[base]
            v = values.get(num)
            out += struct.pack(e + code, invalid if v is None else int(round(v)))
        self.body += out + b"\xAB" * dev
        return self

    def bytes(self):
        header = struct.pack("<BBHI4s", 14, 0x20, 2132, len(self.body), b".FIT")
        header += struct.pack("<H", crc16(header))
        data = header + self.body
        return data + struct.pack("<H", crc16(data))


SESSION_LAYOUT = [(253, UINT32), (2, UINT32), (5, ENUM), (6, ENUM), (7, UINT32), (8, UINT32),
                  (9, UINT32), (16, UINT8), (20, UINT16), (34, UINT16), (35, UINT16), (36, UINT16),
                  (45, UINT16)]


def activity(start_utc="2027-01-04T11:01:00", sport=2, sub_sport=0, timer_s=5400, distance_m=40000,
             avg_hr=135, avg_power=180, np=200, tss=66.7, intensity=0.667, ftp=300, serial=3412345678,
             tz_offset_s=3600, little=True, file_type=4, sessions=None, with_activity_msg=True,
             local_timestamp=None, record_watts=None, session_ts_at_start=False):
    """A FIT activity: file_id, records (some with compressed timestamps and developer fields),
    one session per entry of `sessions` (default: one from the keyword arguments), activity.
    record_watts: 1 s power samples to write instead of the default 40.
    local_timestamp: raw value for the activity's local_timestamp (Zwift writes 0)."""
    b = Builder(little)
    st = fit_ts(start_utc)
    b.define(0, 0, [(0, ENUM), (1, UINT16), (2, UINT16), (3, UINT32Z), (4, UINT32)])
    b.data(0, {0: file_type, 1: 1, 2: 3121, 3: serial, 4: st})
    # records: one full timestamp, then compressed-timestamp records with a developer field
    b.define(1, 20, [(253, UINT32), (7, UINT16), (3, UINT8)])
    watts = record_watts if record_watts is not None else [180 + i for i in range(40)]
    b.data(1, {253: st, 7: watts[0], 3: 130})
    b.define(2, 20, [(7, UINT16), (3, UINT8)], dev_sizes=(4,))
    for i in range(1, len(watts)):
        b.data(2, {7: watts[i], 3: 130}, compressed_ts=(st + i) & 0x1F)
    sessions = sessions or [dict(start_utc=start_utc, sport=sport, sub_sport=sub_sport, timer_s=timer_s,
                                 distance_m=distance_m, avg_hr=avg_hr, avg_power=avg_power, np=np,
                                 tss=tss, intensity=intensity, ftp=ftp)]
    b.define(3, 18, SESSION_LAYOUT)
    end = st
    for s in sessions:
        sst = fit_ts(s["start_utc"])
        end = sst + s["timer_s"]
        b.data(3, {253: sst if session_ts_at_start else end, 2: sst, 5: s["sport"], 6: s["sub_sport"],
                   7: s["timer_s"] * 1000 + 60000, 8: s["timer_s"] * 1000,
                   9: None if s["distance_m"] is None else s["distance_m"] * 100,
                   16: s["avg_hr"], 20: s["avg_power"], 34: s["np"],
                   35: None if s["tss"] is None else s["tss"] * 10,
                   36: None if s["intensity"] is None else s["intensity"] * 1000, 45: s["ftp"]})
    if with_activity_msg:
        b.define(4, 34, [(253, UINT32), (5, UINT32)])
        b.data(4, {253: end, 5: end + tz_offset_s if local_timestamp is None else local_timestamp})
    return b.bytes()
