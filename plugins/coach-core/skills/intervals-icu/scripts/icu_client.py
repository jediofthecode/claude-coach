#!/usr/bin/env python3
"""intervals.icu API client and the mapping from its data to the coach's (stdlib only).

Auth: personal API key (HTTP Basic, user "API_KEY"). In the plugin it comes from the
sensitive plugin setting `intervals_icu_api_key` (OS credential store), passed as
INTERVALS_ICU_API_KEY; the shell variable of the same name is the fallback
(INTERVALS_ICU_API_KEY_FALLBACK in .mcp.json). Athlete: INTERVALS_ICU_ATHLETE_ID,
default "0" (the key's owner). Never read the key from athlete.yaml or any workspace file.

Endpoints and fields follow the official OpenAPI spec (https://intervals.icu/api/v1/docs,
checked 2026-11-30). Limits: 5000 requests/day and 2500 per 15 min per key, 10/s per IP;
HTTP 429 carries Retry-After.

Calendar safety: every event the coach writes has an external_id starting with
COACH_PREFIX (and the tag COACH_TAG). `coach_events_only` is the one gate for changing or
deleting events: anything without the prefix was not created by the coach and is never
touched. (intervals.icu replaces a client-chosen `uid` with its own for API-key clients,
and its `upsert` only matches OAuth-created events, so the coach matches on external_id
itself; checked live 2026-11-30.)
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intervals_csv as icsv  # noqa: E402

BASE = "https://intervals.icu/api/v1"
USER_AGENT = "claude-coach/0.4 (intervals.icu client)"
COACH_PREFIX = "claude-coach:"
COACH_TAG = "claude-coach"
MAX_RETRIES = 3
MAX_WAIT_S = 60
WORKOUT_EXTS = {".zwo", ".fit", ".erg", ".mrc"}
MAX_WORKOUT_BYTES = 512 * 1024


class IcuError(Exception):
    pass


NO_KEY_HELP = ("No intervals.icu API key. Create one in intervals.icu (Settings → Developer Settings), "
               "then add it with /plugin configure coach-core (run `claude` in a terminal if your app has "
               "no plugin settings; the key is stored in your system's credential store) and restart "
               "Claude Code or the desktop app. A key exported only in ~/.zshrc or another shell profile "
               "isn't seen by the Claude desktop app or scheduled tasks, which don't read shell profiles.")


# ------------------------------------------------------------------ HTTP

class Client:
    def __init__(self, api_key: str, athlete_id: str = "0", opener=None, sleep=time.sleep, base: str = BASE):
        if not api_key:
            raise IcuError(NO_KEY_HELP)
        self.athlete = str(athlete_id or "0")
        self.base = base.rstrip("/")
        self._auth = "Basic " + base64.b64encode(f"API_KEY:{api_key}".encode()).decode()
        self._open = opener or (lambda req, timeout: urllib.request.urlopen(req, timeout=timeout))
        self._sleep = sleep

    @classmethod
    def from_env(cls, env=None, **kw) -> "Client":
        env = os.environ if env is None else env
        return cls(_setting(env, "INTERVALS_ICU_API_KEY"), _setting(env, "INTERVALS_ICU_ATHLETE_ID") or "0", **kw)

    def request(self, method: str, path: str, params: dict | None = None, body=None):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(MAX_RETRIES + 1):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Authorization": self._auth, "Accept": "application/json", "User-Agent": USER_AGENT,
                **({"Content-Type": "application/json"} if data is not None else {})})
            try:
                with self._open(req, timeout=30) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as e:
                status = e.code
                if status in (429, 502, 503, 504) and attempt < MAX_RETRIES:
                    wait = _retry_after(e.headers.get("Retry-After") if e.headers else None, attempt)
                    self._sleep(min(wait, MAX_WAIT_S))
                    continue
                detail = _body_text(e)
                if status in (401, 403):
                    raise IcuError(f"intervals.icu refused the API key (HTTP {status}). Check "
                                   "INTERVALS_ICU_API_KEY and INTERVALS_ICU_ATHLETE_ID.") from None
                if status == 429:
                    raise IcuError("intervals.icu rate limit reached; try again later.") from None
                raise IcuError(f"intervals.icu HTTP {status} on {method} {path}: {detail}") from None
            except urllib.error.URLError as e:
                if attempt < MAX_RETRIES:
                    self._sleep(2 ** attempt)
                    continue
                raise IcuError(f"cannot reach intervals.icu: {e.reason}") from None
        raise IcuError("intervals.icu request failed")  # pragma: no cover

    def _a(self, rest: str = "") -> str:
        return f"/athlete/{urllib.parse.quote(self.athlete)}{rest}"

    # endpoints (paths and params as in the OpenAPI spec)
    def get_athlete(self):
        return self.request("GET", self._a())

    def sport_settings(self):
        return self.request("GET", self._a("/sport-settings"))

    def activities(self, oldest: str, newest: str | None = None):
        return self.request("GET", self._a("/activities"), {"oldest": oldest, "newest": newest})

    def activity_streams(self, activity_id: str, types: list[str]):
        return self.request("GET", f"/activity/{urllib.parse.quote(str(activity_id))}/streams.json",
                            {"types": ",".join(types)})

    def wellness(self, oldest: str, newest: str | None = None):
        return self.request("GET", self._a("/wellness"), {"oldest": oldest, "newest": newest})

    def events(self, oldest: str, newest: str, category: str | None = None):
        return self.request("GET", self._a("/events"), {"oldest": oldest, "newest": newest,
                                                        "category": category})

    def create_events(self, events: list[dict]):
        return self.request("POST", self._a("/events/bulk"),
                            {"upsertOnUid": "false", "updatePlanApplied": "false"}, events)

    def update_event(self, event_id, body: dict):
        return self.request("PUT", self._a(f"/events/{urllib.parse.quote(str(event_id))}"), None, body)

    def get_event(self, event_id):
        return self.request("GET", self._a(f"/events/{urllib.parse.quote(str(event_id))}"))

    def delete_event(self, event_id):
        return self.request("DELETE", self._a(f"/events/{urllib.parse.quote(str(event_id))}"))


def _setting(env, name: str) -> str:
    """Plugin setting first, then the shell variable. An unset plugin setting can arrive empty
    or as the unexpanded "${user_config...}" text; both count as unset."""
    for key in (name, name + "_FALLBACK"):
        v = (env.get(key) or "").strip()
        if v and not v.startswith("${"):
            return v
    return ""


def _retry_after(v, attempt) -> float:
    try:
        return max(float(v), 1.0)
    except (TypeError, ValueError):
        return 2.0 ** (attempt + 1)


def _body_text(e) -> str:
    try:
        return e.read().decode("utf-8", "replace")[:200]
    except Exception:  # noqa: BLE001
        return ""


# ------------------------------------------------------------------ mapping

def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() else f


def activity_record(a: dict, schema: int = 1) -> dict | None:
    """An intervals.icu activity as an activity-store record (same source and ID as the CSV
    import, so both land on one record). None for stubs without data (e.g. Strava-only)."""
    start = icsv.parse_start((a.get("start_date_local") or "").replace("Z", ""))
    if not start or not a.get("id") or not a.get("type"):
        return None
    t = a["type"]
    intensity = _num(a.get("icu_intensity"))
    if intensity is not None and intensity > 3:
        intensity = round(intensity / 100, 6)
    extra = {"device_name": a.get("device_name"), "source": a.get("source"),
             "external_id": a.get("external_id"), "trainer": a.get("trainer"),
             "sub_type": a.get("sub_type"), "elapsed_s": _num(a.get("elapsed_time")),
             "max_hr": _num(a.get("max_heartrate")), "session_rpe": _num(a.get("session_rpe")),
             "feel": _num(a.get("feel")), "paired_event_id": a.get("paired_event_id")}
    return {
        "schema": schema,
        "source": "intervals.icu",
        "source_id": str(a["id"]),
        "start": start.isoformat(timespec="seconds"),
        "type": t,
        "sport": icsv.sport_of(t),
        "indoor": icsv.norm(t) in icsv.INDOOR or bool(a.get("trainer")),
        "name": (a.get("name") or "").strip(),
        "duration_s": _num(a.get("moving_time")),
        "distance_m": _num(a.get("distance")),
        "avg_hr": _num(a.get("average_heartrate")),
        "avg_power": _num(a.get("icu_average_watts")),
        "norm_power": _num(a.get("icu_weighted_avg_watts")),
        "intensity_factor": intensity,
        "load": _num(a.get("icu_training_load")),
        "rpe": _num(a.get("icu_rpe")) if a.get("icu_rpe") is not None else _num(a.get("perceived_exertion")),
        "ftp_setting": _num(a.get("icu_ftp")),
        "weight_kg": _num(a.get("icu_weight")),
        "extra": {k: v for k, v in extra.items() if v not in (None, "")},
    }


def settings_summary(athlete: dict | None, sport_settings: list | None) -> dict:
    """Thresholds per sport as set in intervals.icu, for comparison with athlete.yaml."""
    out = {"weight_kg": _num((athlete or {}).get("icu_weight") or (athlete or {}).get("weight")),
           "resting_hr": _num((athlete or {}).get("icu_resting_hr")), "sports": []}
    for s in sport_settings or []:
        types = s.get("types") or []
        sports = sorted({icsv.sport_of(t) for t in types})
        entry = {"types": types, "sport": sports[0] if len(sports) == 1 else ",".join(sports),
                 "ftp_w": _num(s.get("ftp")), "indoor_ftp_w": _num(s.get("indoor_ftp")),
                 "lthr": _num(s.get("lthr")), "max_hr": _num(s.get("max_hr")),
                 "w_prime": _num(s.get("w_prime"))}
        tp = _num(s.get("threshold_pace"))  # the API stores pace as speed in m/s, whatever pace_units shows
        if tp:
            entry["threshold_speed_m_s"] = tp
            if entry["sport"] == "running":
                entry["threshold_pace_min_km"] = _min_sec(1000 / tp)
            elif "Swim" in types:
                entry["threshold_pace_per_100m"] = _min_sec(100 / tp)
        out["sports"].append({k: v for k, v in entry.items() if v not in (None, [], "")})
    return out


def _min_sec(seconds: float) -> str:
    m, s = divmod(int(round(seconds)), 60)
    return f"{m}:{s:02d}"


def strava_stub(a: dict) -> bool:
    """intervals.icu returns only a stub for activities it received from Strava."""
    return str(a.get("source") or "").upper() == "STRAVA" and not a.get("type")


STRAVA_HELP = ("intervals.icu doesn't share activities it received from Strava over its API (Strava's "
               "terms). To sync them, connect the sources directly in intervals.icu (Settings: Garmin, "
               "Zwift, Wahoo, ...) or upload .fit files there; otherwise keep using the intervals.icu "
               "CSV export or .fit files with the activity store.")


WELLNESS_FIELDS = {"restingHR": "resting_hr", "hrv": "hrv_rmssd", "hrvSDNN": "hrv_sdnn",
                   "sleepSecs": "sleep_h", "sleepScore": "sleep_score", "sleepQuality": "sleep_quality",
                   "readiness": "readiness", "weight": "weight_kg", "ctl": "ctl", "atl": "atl",
                   "fatigue": "fatigue", "soreness": "soreness", "stress": "stress", "mood": "mood",
                   "motivation": "motivation", "injury": "injury", "spO2": "spo2",
                   "avgSleepingHR": "avg_sleeping_hr", "comments": "comments"}


def wellness_rows(rows: list | None) -> list[dict]:
    out = []
    for r in rows or []:
        d = {"date": r.get("id")}
        for k, name in WELLNESS_FIELDS.items():
            v = r.get(k)
            if v in (None, ""):
                continue
            if k == "sleepSecs":
                v = round(v / 3600, 2)
            elif k in ("ctl", "atl") and isinstance(v, float):
                v = round(v, 1)
            d[name] = v
        out.append(d)
    return sorted(out, key=lambda x: x["date"] or "")


def event_summary(e: dict) -> dict:
    out = {"id": e.get("id"), "date": (e.get("start_date_local") or "")[:10], "category": e.get("category"),
           "type": e.get("type"), "name": e.get("name"),
           "minutes": round(e["moving_time"] / 60) if e.get("moving_time") else None,
           "load": e.get("icu_training_load"), "indoor": e.get("indoor"),
           "external_id": e.get("external_id"), "coach_created": is_coach_event(e)}
    return {k: v for k, v in out.items() if v is not None}


# ------------------------------------------------------------------ calendar writes

def is_coach_event(e: dict) -> bool:
    return str(e.get("external_id") or "").startswith(COACH_PREFIX)


def week_prefix(week: str) -> str:
    return f"{COACH_PREFIX}{week}:"


def other_version_note(indoor, text: str | None) -> str | None:
    """The day's other version (outdoor for an indoor workout, indoor for an outdoor one), so
    the athlete can choose on the day from the calendar itself."""
    if not text or not str(text).strip():
        return None
    label = {True: "Outdoor version", False: "Indoor version"}.get(indoor, "Other version")
    return (f"{label}: {str(text).strip()}\n"
            "Riding the other version? Tell the coach and it swaps this workout on your calendar.")


def ext_id_for(week: str, file_name: str) -> str:
    """external_id of the coach workout pushed from this file (name or stem) in this week."""
    stem = pathlib.PurePath(str(file_name)).name
    for ext in WORKOUT_EXTS:
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    return week_prefix(week) + _slug(stem)


def with_coach_notes(notes: str | None, description: str | None) -> str | None:
    """Coach notes above the workout text intervals.icu derived from the file (the steps are
    still parsed from the text below; checked live)."""
    if not notes:
        return None
    return f"{notes.strip()}\n\n{description or ''}".rstrip() + "\n"


def coach_events_only(events: list[dict]) -> tuple[list[dict], list[dict]]:
    """(events the coach created, events it must not touch)."""
    mine = [e for e in events if is_coach_event(e)]
    return mine, [e for e in events if not is_coach_event(e)]


def week_dates(week: str) -> tuple[date, date]:
    m = re.fullmatch(r"(\d{4})-W(\d{2})", week or "")
    if not m:
        raise IcuError(f"week must look like 2026-W49, got {week!r}")
    y, w = int(m.group(1)), int(m.group(2))
    try:
        start = datetime.strptime(f"{y}-W{w:02d}-1", "%G-W%V-%u").date()
    except ValueError:
        raise IcuError(f"no such week: {week}") from None
    end = datetime.strptime(f"{y}-W{w:02d}-7", "%G-W%V-%u").date()
    return start, end


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", s).strip("-")[:80] or "workout"


def check_workout_file(path: pathlib.Path, allowed_root: pathlib.Path | None) -> bytes:
    """Only workout files go to intervals.icu: right extension, small, recognisable content,
    and inside the workspace's workouts/ folder when there is a workspace."""
    path = path.expanduser()
    if path.suffix.lower() not in WORKOUT_EXTS:
        raise IcuError(f"{path.name}: only {', '.join(sorted(WORKOUT_EXTS))} workout files can be pushed")
    if allowed_root is not None:
        try:
            path.resolve().relative_to(allowed_root.resolve())
        except ValueError:
            raise IcuError(f"{path}: workout files must be in {allowed_root}") from None
    if not path.is_file():
        raise IcuError(f"{path}: file not found")
    data = path.read_bytes()
    if len(data) > MAX_WORKOUT_BYTES:
        raise IcuError(f"{path.name}: too large for a workout file")
    ext = path.suffix.lower()
    ok = (data[8:12] == b".FIT" if ext == ".fit"
          else b"<workout_file" in data[:2000] if ext == ".zwo"
          else b"[COURSE HEADER]" in data[:2000].upper())
    if not ok:
        raise IcuError(f"{path.name}: doesn't look like a {ext} workout file")
    return data


def workout_events(week: str, workouts: list[dict], allowed_root: pathlib.Path | None) -> list[dict]:
    """EventEx bodies for a week's planned workouts (category WORKOUT, external_id per file).
    Coach notes (with the day's other version) are returned under the private key "_notes"
    (applied after upload, because intervals.icu replaces the description with the file's own);
    "_replaces" names the coach workout this one swaps out (indoor <-> outdoor)."""
    first, last = week_dates(week)
    events, ids = [], set()
    for w in workouts:
        try:
            d = date.fromisoformat(str(w.get("date")))
        except ValueError:
            raise IcuError(f"bad date {w.get('date')!r}; use YYYY-MM-DD") from None
        if not first <= d <= last:
            raise IcuError(f"{d} is not in {week} ({first} to {last})")
        path = pathlib.Path(str(w.get("file") or ""))
        data = check_workout_file(path, allowed_root)
        ext_id = week_prefix(week) + _slug(path.stem)
        if ext_id in ids:
            raise IcuError(f"two workouts use the file name {path.stem}; names must be unique in a week")
        ids.add(ext_id)
        t = w.get("type") or ("VirtualRide" if w.get("indoor") else "Ride")
        ev = {"category": "WORKOUT", "start_date_local": f"{d.isoformat()}T00:00:00", "type": t,
              "name": w.get("name") or path.stem, "external_id": ext_id, "tags": [COACH_TAG],
              "filename": path.name, "file_contents_base64": base64.b64encode(data).decode()}
        if w.get("indoor") is not None:
            ev["indoor"] = bool(w["indoor"])
        notes = "\n\n".join(x for x in (str(w.get("description") or "").strip(),
                                        other_version_note(w.get("indoor"), w.get("other_version"))) if x)
        if notes:
            ev["_notes"] = notes
        if w.get("replaces"):
            old = ext_id_for(week, w["replaces"])
            if old == ext_id:
                raise IcuError(f"{path.name} can't replace itself")
            ev["_replaces"] = old
        if w.get("minutes"):
            ev["moving_time"] = int(round(float(w["minutes"]) * 60))
        if w.get("load"):
            ev["icu_training_load"] = int(round(float(w["load"])))
        events.append(ev)
    return events
