#!/usr/bin/env python3
"""Local store of the athlete's completed activities, inside the coach workspace.

Source of truth: one small JSON file per activity, by month, so the store
syncs safely in a cloud folder:
    <workspace>/activities/2026/11/2026-11-30T121049_intervals-21176023373.json
Activities are matched by source and ID, so re-importing an overlapping export
adds only what's new (and updates an activity whose numbers changed upstream).
A .fit import keeps the original file next to its record.

The same activity from two sources (an intervals.icu export and the device's
.fit, or two devices on one ride) is recognised by sport and a start within
2 minutes. Both records stay on disk; queries count it once, preferring the
intervals.icu record (its load uses the athlete's platform settings), then the
.fit with power, then the longer recording.

Fast queries: a SQLite index in a local, non-synced cache folder, rebuilt
automatically whenever the activity files change. Losing it loses nothing.
    macOS   ~/Library/Caches/claude-coach/
    Windows %LOCALAPPDATA%\\claude-coach\\Cache\\
    Linux   $XDG_CACHE_HOME/claude-coach/ (default ~/.cache/claude-coach/)

Workspace location: same rules as coach_workspace.py (CLAUDE_COACH_HOME, ...).

Stdlib only. Uses intervals_csv.py (same folder) for CSV column matching and
fit_activity.py (same folder) to read .fit files.

Commands:
  import-csv FILE            import an intervals.icu activities CSV export
  import-fit PATH... [--ftp W] [--ftp-indoor W]
                             import .fit / .fit.gz activity files (or folders of them).
                             --ftp: the athlete's cycling FTP; --ftp-indoor: for indoor
                             rides if different. Cycling load is computed from them (the
                             device's TSS is kept in extra)
  list [--since D] [--until D] [--sport S] [--all] [--format text|json]
                             --all also shows records hidden as duplicates
  csv  [--since D] [--until D]   write activities as an intervals.icu-style CSV
                                 (input for intervals_csv.py)
  stats                      counts and date range per sport
  reindex                    force a rebuild of the local index
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import pathlib
import platform
import re
import sqlite3
import sys
from datetime import date, datetime

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coach_workspace as ws  # noqa: E402
import fit_activity as fit  # noqa: E402
import intervals_csv as icsv  # noqa: E402

SCHEMA = 1
INDEX_VERSION = 2  # bump when the index layout or duplicate rule changes
DUPLICATE_WINDOW_S = 120
FIELDS = ["start", "type", "sport", "indoor", "name", "duration_s", "distance_m", "avg_hr",
          "avg_power", "norm_power", "intensity_factor", "load", "rpe", "ftp_setting", "weight_kg"]
# columns written by `csv`, matching intervals.icu export headers
CSV_COLUMNS = [("id", "id"), ("Type", "type"), ("Date", "start"), ("Distance", "distance_m"),
               ("Moving Time", "duration_s"), ("Name", "name"), ("Avg HR", "avg_hr"),
               ("Avg Power", "avg_power"), ("Norm Power", "norm_power"), ("Intensity", "intensity_pct"),
               ("Load", "load"), ("RPE", "rpe"), ("FTP", "ftp_setting"), ("Weight", "weight_kg")]


class StoreError(Exception):
    pass


# ------------------------------------------------------------------ locations

def cache_dir(env=None, system=None, home=None) -> pathlib.Path:
    env = os.environ if env is None else env
    system = system or platform.system()
    home = home or pathlib.Path.home()
    if system == "Darwin":
        return home / "Library" / "Caches" / "claude-coach"
    if system == "Windows":
        base = pathlib.Path(env["LOCALAPPDATA"]) if env.get("LOCALAPPDATA") else home / "AppData" / "Local"
        return base / "claude-coach" / "Cache"
    base = pathlib.Path(env["XDG_CACHE_HOME"]) if env.get("XDG_CACHE_HOME") else home / ".cache"
    return base / "claude-coach"


def index_path(root: pathlib.Path, cache: pathlib.Path | None = None) -> pathlib.Path:
    key = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:12]
    return (cache or cache_dir()) / f"activities-{key}.sqlite"


def activities_dir(root: pathlib.Path) -> pathlib.Path:
    d = root / "activities"
    if not (root / "plans").is_dir():
        raise StoreError(f"no coach workspace at {root}; run coach_workspace.py init first")
    d.mkdir(exist_ok=True)
    return d


# ------------------------------------------------------------------ records

def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "", s) or "x"


def record_path(adir: pathlib.Path, rec: dict) -> pathlib.Path:
    st = datetime.fromisoformat(rec["start"])
    name = f"{st.strftime('%Y-%m-%dT%H%M%S')}_{_slug(rec['source'])}-{_slug(rec['source_id'])}.json"
    return adir / f"{st.year:04d}" / f"{st.month:02d}" / name


def from_csv(path: str) -> tuple[list[dict], list[str], int]:
    """Parse an intervals.icu CSV into store records. Returns (records, ignored columns, skipped rows)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        mapping, unmapped = icsv.build_header_map(reader.fieldnames or [])
        if "start" not in mapping or "type" not in mapping:
            raise StoreError(f"CSV needs at least a date and a type column; found: {reader.fieldnames}")
        records, skipped = [], 0
        for i, row in enumerate(reader):
            g = lambda k: row.get(mapping[k]) if k in mapping else None  # noqa: E731
            start = icsv.parse_start(g("start") or "")
            if not start:
                skipped += 1
                continue
            t = (g("type") or "").strip()
            intensity = icsv.num(g("intensity"))
            if intensity is not None and intensity > 3:
                intensity = round(intensity / 100, 6)
            sid = (g("id") or "").strip() or f"row-{start.isoformat()}-{_slug(t)}"
            rec = {
                "schema": SCHEMA,
                "source": "intervals.icu",
                "source_id": sid,
                "start": start.isoformat(timespec="seconds"),
                "type": t,
                "sport": icsv.sport_of(t),
                "indoor": icsv.norm(t) in icsv.INDOOR,
                "name": (g("name") or "").strip(),
                "duration_s": icsv.num(g("moving_time_s")),
                "distance_m": icsv.num(g("distance_m")),
                "avg_hr": icsv.num(g("avg_hr")),
                "avg_power": icsv.num(g("avg_power")),
                "norm_power": icsv.num(g("norm_power")),
                "intensity_factor": intensity,
                "load": icsv.num(g("load")),
                "rpe": icsv.num(g("rpe")),
                "ftp_setting": icsv.num(g("ftp")),
                "weight_kg": icsv.num(g("weight_kg")),
                "extra": {c: row[c] for c in unmapped if row.get(c) not in (None, "")},
            }
            records.append(rec)
    return records, unmapped, skipped


def _fit_paths(paths: list[str]) -> list[pathlib.Path]:
    out = []
    for p in map(pathlib.Path, paths):
        if not p.exists():
            raise StoreError(f"not found: {p}")
        if p.is_dir():
            out += sorted(q for q in p.iterdir() if q.name.lower().endswith((".fit", ".fit.gz")))
        else:
            out.append(p)
    return out


def from_fit(path: pathlib.Path, ftp: float | None = None,
             ftp_indoor: float | None = None) -> tuple[list[dict], str | None]:
    """Store records for each session of a .fit activity file. Returns (records, reason if skipped).

    ftp / ftp_indoor: the athlete's working cycling FTP (outdoor or general / indoor, which
    defaults to ftp). When given, cycling load is computed from it rather than the device's.
    """
    try:
        info = fit.summaries(fit.read_bytes(str(path)))
    except (fit.FitError, OSError, EOFError, gzip.BadGzipFile) as e:
        return [], str(e)
    if info["file_type"] != fit.FILE_TYPE_ACTIVITY:
        return [], "not an activity file (e.g. a workout, course or settings file)"
    if not info["sessions"]:
        return [], "no session summary in the file (recording not finished?)"
    device = str(info["serial"]) if info["serial"] else f"{info['manufacturer']}-{info['product']}"
    gz = path.name.lower().endswith(".gz")
    records = []
    for s in info["sessions"]:
        sid = hashlib.sha256(f"{s['start_utc']}|{device}".encode()).hexdigest()[:16]
        sport = icsv.sport_of(s["type"])
        indoor = icsv.norm(s["type"]) in icsv.INDOOR
        np_, secs = s.get("normalized_power"), s.get("total_timer_time")
        dev_tss, dev_if, dev_ftp = s.get("training_stress_score"), s.get("intensity_factor"), s.get("threshold_power")
        np_src = "NP from power records" if s.get("np_computed") else "NP"
        # precedence: athlete's working FTP (cycling only) > device TSS > NP with device FTP
        athlete_ftp = ((ftp_indoor or ftp) if indoor else ftp) if sport == "cycling" else None
        which = "athlete indoor FTP" if indoor and ftp_indoor else "athlete FTP"
        load = intensity = basis = used_ftp = None
        if athlete_ftp and np_ and secs:
            used_ftp, load = athlete_ftp, _tss(np_, secs, athlete_ftp)
            intensity, basis = round(np_ / athlete_ftp, 4), f"computed: {np_src}, timer time, {which} {athlete_ftp:g}"
        elif dev_tss is not None:
            used_ftp, load, intensity = dev_ftp, dev_tss, dev_if
            basis = f"device (device FTP {dev_ftp:g})" if dev_ftp else "device"
        elif np_ and dev_ftp and secs:
            used_ftp, load = dev_ftp, _tss(np_, secs, dev_ftp)
            intensity, basis = round(np_ / dev_ftp, 4), f"computed: {np_src}, timer time, device FTP {dev_ftp:g}"
        if intensity is None and np_ and (athlete_ftp or dev_ftp):
            intensity = round(np_ / (athlete_ftp or dev_ftp), 4)
        extra = {"start_utc": s["start_utc"], "device": device,
                 "elapsed_s": s.get("total_elapsed_time"), "ascent_m": s.get("total_ascent"),
                 "calories": s.get("total_calories"), "max_hr": s.get("max_heart_rate"),
                 "max_power": s.get("max_power"), "sub_sport": s.get("sub_sport"),
                 "load_basis": basis, "local_time_guessed": s["local_time_guessed"] or None,
                 "np_computed": s.get("np_computed") or None,
                 "device_tss": dev_tss, "device_if": dev_if, "device_ftp": dev_ftp}
        records.append({
            "schema": SCHEMA,
            "source": "fit",
            "source_id": sid,
            "start": s["start_local"],
            "type": s["type"],
            "sport": sport,
            "indoor": indoor,
            "name": "",
            "duration_s": _round(s.get("total_timer_time")),
            "distance_m": _round(s.get("total_distance"), 1),
            "avg_hr": s.get("avg_heart_rate"),
            "avg_power": s.get("avg_power"),
            "norm_power": s.get("normalized_power"),
            "intensity_factor": intensity,
            "load": load,
            "rpe": None,
            "ftp_setting": used_ftp,
            "weight_kg": None,
            "extra": {k: v for k, v in extra.items() if v is not None},
            "_original": (path, ".fit.gz" if gz else ".fit"),
        })
    return records, None


def data_file_status(root: pathlib.Path) -> dict:
    """Which files in data/ still hold activities the store doesn't have, judged by content.

    A file counts as imported when every activity in it has a record in the store, whatever
    its age or how the activities got there (CSV, .fit or the intervals.icu API, which share
    record names for the same activity). Returns {"imported", "not_imported", "unreadable",
    "other"}, each a sorted list of file names; "other" is anything that isn't a CSV or .fit.
    """
    out = {"imported": [], "not_imported": [], "unreadable": [], "other": []}
    data, adir = root / "data", root / "activities"
    if not data.is_dir():
        return out
    for f in sorted(p for p in data.iterdir() if p.is_file() and not p.name.startswith(".")):
        name = f.name.lower()
        try:
            if name.endswith(".csv"):
                recs = from_csv(str(f))[0]
            elif name.endswith((".fit", ".fit.gz")):
                recs, why = from_fit(f)
                if why:
                    out["unreadable"].append(f.name)
                    continue
            else:
                out["other"].append(f.name)
                continue
        except (StoreError, OSError, UnicodeDecodeError, csv.Error, ValueError):
            out["unreadable"].append(f.name)
            continue
        done = all(record_path(adir, r).exists() for r in recs)
        out["imported" if done else "not_imported"].append(f.name)
    return out


def _tss(np_, secs, ftp):
    """Coggan TSS = hours x IF^2 x 100, with IF = NP / FTP."""
    return round(secs / 3600 * (np_ / ftp) ** 2 * 100, 1)


def ftp_mismatches(records: list[dict], ftp=None, ftp_indoor=None, tolerance=0.02) -> list[tuple]:
    """(record, device FTP, athlete FTP) for cycling records whose device FTP differs from the
    athlete's (indoor or outdoor, as for load) by more than `tolerance`."""
    out = []
    for r in records:
        mine = (ftp_indoor or ftp) if r["indoor"] else ftp
        dev = r["extra"].get("device_ftp")
        if r["sport"] == "cycling" and mine and dev and abs(dev - mine) / mine > tolerance:
            out.append((r, dev, mine))
    return out


def _round(v, nd=0):
    if v is None:
        return None
    v = round(v, nd)
    return int(v) if float(v).is_integer() else v


def _same(a: dict, b: dict) -> bool:
    keys = set(FIELDS) | {"extra", "source", "source_id", "original"}
    return all(a.get(k) == b.get(k) for k in keys)


def store_records(root: pathlib.Path, records: list[dict], origin: str) -> dict:
    adir = activities_dir(root)
    counts = {"added": 0, "updated": 0, "unchanged": 0}
    now = datetime.now().isoformat(timespec="seconds")
    originals = {}
    for rec in records:
        path = record_path(adir, rec)
        rec = {**rec, "imported_from": origin}
        src = rec.pop("_original", None)
        if src:  # keep the original file next to its first record; multi-sport sessions share it
            orig = originals.setdefault(str(src[0]), path.with_name(path.stem + src[1]))
            if not orig.exists():
                orig.parent.mkdir(parents=True, exist_ok=True)
                tmp = orig.with_name("." + orig.name + ".tmp")
                tmp.write_bytes(pathlib.Path(src[0]).read_bytes())
                os.replace(tmp, orig)
            rec["original"] = orig.relative_to(adir).as_posix()
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            # different exports of one source carry different extra columns (CSV vs API): keep both
            rec["extra"] = {**old.get("extra", {}), **rec.get("extra", {})}
            if _same(old, rec):
                counts["unchanged"] += 1
                continue
            rec["imported_at"] = old.get("imported_at", now)
            rec["updated_at"] = now
            counts["updated"] += 1
        else:
            rec["imported_at"] = now
            counts["added"] += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name("." + path.name + ".tmp")
        tmp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    return counts


# ------------------------------------------------------------------ index

def _signature(adir: pathlib.Path) -> str:
    h = hashlib.sha256(f"index-v{INDEX_VERSION}\n".encode())
    for p in sorted(adir.rglob("*.json")):
        st = p.stat()
        h.update(f"{p.relative_to(adir)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def open_index(root: pathlib.Path, cache: pathlib.Path | None = None, force=False) -> sqlite3.Connection:
    adir = activities_dir(root)
    ipath = index_path(root, cache)
    ipath.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ipath)
    con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
    sig = _signature(adir)
    row = con.execute("SELECT v FROM meta WHERE k='signature'").fetchone()
    if force or not row or row[0] != sig:
        con.execute("DROP TABLE IF EXISTS activities")
        cols = ", ".join(f"{f} {'TEXT' if f in ('start', 'type', 'sport', 'name') else 'REAL'}" for f in FIELDS)
        con.execute(f"CREATE TABLE activities (source TEXT, source_id TEXT, {cols}, path TEXT, "
                    "duplicate_of TEXT, PRIMARY KEY (source, source_id))")
        recs = []
        for p in adir.rglob("*.json"):
            r = json.loads(p.read_text(encoding="utf-8"))
            r["_path"] = p.relative_to(adir).as_posix()
            recs.append(r)
        dups = find_duplicates(recs)
        rows = [[r.get("source"), r.get("source_id")] + [r.get(f) for f in FIELDS]
                + [r["_path"], dups.get((r.get("source"), r.get("source_id")))] for r in recs]
        con.executemany(f"INSERT OR REPLACE INTO activities VALUES ({','.join('?' * (len(FIELDS) + 4))})", rows)
        con.execute("CREATE INDEX IF NOT EXISTS by_start ON activities(start)")
        con.execute("INSERT OR REPLACE INTO meta VALUES ('signature', ?)", (sig,))
        con.commit()
    con.row_factory = sqlite3.Row
    return con


def _rank(r: dict):
    """Lower sorts first: the record that counts when several describe one activity."""
    return (r.get("source") != "intervals.icu", r.get("avg_power") is None,
            -(r.get("duration_s") or 0), str(r.get("source")), str(r.get("source_id")))


def find_duplicates(recs: list[dict]) -> dict:
    """{(source, source_id): "source:source_id" of the record that counts} for hidden duplicates.

    Records are the same activity when they share a sport and start within
    DUPLICATE_WINDOW_S of each other (chained). intervals.icu IDs are trusted, so two
    intervals.icu records are never merged with each other.
    """
    def ts(r):
        try:
            return datetime.fromisoformat(r["start"]).timestamp()
        except (KeyError, TypeError, ValueError):
            return None

    out, groups = {}, []
    rows = sorted((r for r in recs if ts(r) is not None), key=lambda r: (str(r.get("sport")), ts(r)))
    for r in rows:
        g = groups[-1] if groups else None
        if g and g[-1].get("sport") == r.get("sport") and ts(r) - ts(g[-1]) <= DUPLICATE_WINDOW_S:
            g.append(r)
        else:
            groups.append([r])
    for g in groups:
        if len(g) < 2:
            continue
        keep = sorted(g, key=_rank)[0]
        for r in g:
            if r is keep or (r.get("source") == "intervals.icu" and keep.get("source") == "intervals.icu"):
                continue
            out[(r.get("source"), r.get("source_id"))] = f"{keep['source']}:{keep['source_id']}"
    return out


def query(con, since=None, until=None, sport=None, include_duplicates=False) -> list[dict]:
    sql, args = "SELECT * FROM activities WHERE 1=1", []
    if not include_duplicates:
        sql += " AND duplicate_of IS NULL"
    if since:
        sql += " AND start >= ?"
        args.append(since)
    if until:
        sql += " AND start < ?"
        args.append(until + "T99")  # include the whole 'until' day
    if sport:
        sql += " AND sport = ?"
        args.append(sport)
    out = []
    for r in con.execute(sql + " ORDER BY start", args):
        d = dict(r)
        d["indoor"] = bool(d["indoor"])
        for k in ("duration_s", "distance_m", "avg_hr", "avg_power", "norm_power", "load",
                  "rpe", "ftp_setting", "weight_kg"):
            if isinstance(d.get(k), float) and d[k].is_integer():
                d[k] = int(d[k])
        out.append(d)
    return out


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    w.writerow([h for h, _ in CSV_COLUMNS])
    for r in rows:
        vals = []
        for _, key in CSV_COLUMNS:
            if key == "id":
                v = r["source_id"]
            elif key == "intensity_pct":
                v = round(r["intensity_factor"] * 100, 4) if r.get("intensity_factor") is not None else ""
            else:
                v = r.get(key)
            vals.append("" if v is None else v)
        w.writerow(vals)
    return buf.getvalue()


def stats(rows: list[dict]) -> dict:
    out = {"activities": len(rows), "first": rows[0]["start"][:10] if rows else None,
           "last": rows[-1]["start"][:10] if rows else None, "by_sport": {}}
    for r in rows:
        s = out["by_sport"].setdefault(r["sport"], {"count": 0, "hours": 0.0})
        s["count"] += 1
        s["hours"] = round(s["hours"] + (r["duration_s"] or 0) / 3600, 1)
    return out


# ------------------------------------------------------------------ CLI

def _date_arg(s):
    if s and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise argparse.ArgumentTypeError("dates are YYYY-MM-DD")
    if s:
        date.fromisoformat(s)
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("import-csv").add_argument("file")
    p = sub.add_parser("import-fit")
    p.add_argument("paths", nargs="+")
    p.add_argument("--ftp", type=float)
    p.add_argument("--ftp-indoor", type=float)
    for name in ("list", "csv"):
        p = sub.add_parser(name)
        p.add_argument("--since", type=_date_arg)
        p.add_argument("--until", type=_date_arg)
        if name == "list":
            p.add_argument("--sport", choices=["cycling", "running", "other"])
            p.add_argument("--format", choices=["text", "json"], default="text")
            p.add_argument("--all", action="store_true", help="include records hidden as duplicates")
    sub.add_parser("stats")
    sub.add_parser("reindex")
    a = ap.parse_args(argv)
    root, _ = ws.resolve()
    try:
        if a.cmd == "import-csv":
            recs, unmapped, skipped = from_csv(a.file)
            counts = store_records(root, recs, pathlib.Path(a.file).name)
            msg = (f"{counts['added']} added, {counts['updated']} updated, "
                   f"{counts['unchanged']} already stored")
            if skipped:
                msg += f", {skipped} rows without a readable date skipped"
            print(msg)
            if unmapped:
                print(f"kept as extra fields: {', '.join(unmapped)}")
        elif a.cmd == "import-fit":
            total = {"added": 0, "updated": 0, "unchanged": 0}
            files = _fit_paths(a.paths)
            if not files:
                raise StoreError("no .fit files found")
            new = []
            for p in files:
                recs, why = from_fit(p, a.ftp, a.ftp_indoor)
                if why:
                    print(f"skipped {p.name}: {why}")
                    continue
                for k, v in store_records(root, recs, p.name).items():
                    total[k] += v
                new += recs
            print(f"{total['added']} added, {total['updated']} updated, {total['unchanged']} already stored")
            con = open_index(root)
            dup = {(r["source"], r["source_id"]): r["duplicate_of"]
                   for r in query(con, include_duplicates=True) if r["duplicate_of"]}
            hidden = [(r, dup[("fit", r["source_id"])]) for r in new if ("fit", r["source_id"]) in dup]
            if hidden:
                print(f"{len(hidden)} match an activity already stored and won't be counted twice:")
                for r, other in hidden:
                    print(f"  {r['start'][:16]} {r['sport']} = {other}")
            for r, dev, mine in ftp_mismatches(new, a.ftp, a.ftp_indoor):
                where = "indoor " if r["indoor"] else ""
                print(f"device FTP {dev:g} on {r['start'][:10]} differs from the athlete's {where}FTP "
                      f"{mine:g}: load uses {mine:g}; the device setting may need updating")
            guessed = sum(1 for r in new if r["extra"].get("local_time_guessed"))
            if guessed:
                print(f"{guessed} without a local time in the file: start converted with this computer's time zone")
        elif a.cmd == "reindex":
            con = open_index(root, force=True)
            n = con.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
            print(f"index rebuilt: {n} activities ({index_path(root)})")
        else:
            con = open_index(root)
            if a.cmd == "stats":
                print(json.dumps(stats(query(con)), indent=2))
            else:
                rows = query(con, a.since, a.until, getattr(a, "sport", None), getattr(a, "all", False))
                if a.cmd == "csv":
                    sys.stdout.write(to_csv(rows))
                elif a.format == "json":
                    print(json.dumps(rows, indent=1, ensure_ascii=False))
                else:
                    for r in rows:
                        mins = round((r["duration_s"] or 0) / 60)
                        line = (f"{r['start'][:16]}  {r['sport']:<8} {mins:>4}'  "
                                f"load {r['load'] if r['load'] is not None else '-':>4}  "
                                f"{r['name'] or r['type'] + ' (' + r['source'] + ')'}")
                        if r.get("duplicate_of"):
                            line += f"  [duplicate of {r['duplicate_of']}]"
                        print(line)
    except (StoreError, ws.WorkspaceError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
