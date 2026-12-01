#!/usr/bin/env python3
"""The coach workspace: where the athlete's profile, plans, reviews and
adjustments live between conversations.

Location (first match wins):
  1. $CLAUDE_COACH_HOME              e.g. a synced folder (iCloud, OneDrive, Dropbox)
  2. Windows: %APPDATA%\\claude-coach
  3. macOS / Linux: ~/.claude-coach

Layout:
  athlete.yaml                 the profile (the only file edited in place)
  plans/2026-W49.md            weekly plans (dated files, never overwritten:
  plans/2026-W49.r2.md          a revision gets a new file)
  drafts/2026-W49.md           proposed plans from the scheduled weekly run,
                                awaiting the athlete's check-in and approval
                                (never read as the agreed plan)
  reviews/2026-W49.md          weekly reviews
  adjustments/2026-12-02.md    mid-week changes
  sessions/2026-12-02.md       a day's session reviewed against its plan (session-review;
                                a second session that day gets .r2)
  workouts/2026-W49/           exported workout files
  data/                        drop data exports here (intervals.icu CSV, .fit)
  activities/2026/11/*.json    imported activities, one file each (activity_store.py)
  wellness/2026/2026-11.json   daily wellness (HRV, resting HR, sleep), one file per month
  history/                     timestamped copies of every previous athlete.yaml
  pages/2026-W49.html          the week as a page to look at (weekly-plan's week_page.py),
                                re-rendered from the plan and activities; safe to delete

Built for synced folders: entries are new files (no edit conflicts), and the
profile is only written if it hasn't changed since it was read (--expect).

Stdlib only.

Commands:
  path                                     print the workspace path and how it was chosen
  init                                     create the layout (safe to re-run)
  status                                   JSON: profile, latest entries, sync conflicts
  read-profile                             print the profile; its fingerprint goes to stderr
  write-profile FILE --expect FINGERPRINT  replace the profile from FILE ("new" if none yet)
  new-entry KIND [--week 2026-W49 | --date 2026-12-02] FILE
                                           store FILE as a new entry (plans|reviews|adjustments|drafts|sessions)
  latest KIND                              print the newest entry of KIND
  week [--date YYYY-MM-DD] [--next]        print an ISO week id
  weekly-run [--date YYYY-MM-DD]           JSON: which week the weekly run reviews and drafts,
                                           and which of those steps are still to do
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import sys
from datetime import date, datetime, timedelta

KINDS = {"plans": "week", "reviews": "week", "adjustments": "date", "drafts": "week", "sessions": "date"}
DIRS = ["plans", "reviews", "adjustments", "drafts", "sessions", "workouts", "data", "history", "activities", "wellness",
        "pages"]
PROFILE = "athlete.yaml"
# Names cloud sync tools give to conflicting copies of athlete.yaml
CONFLICT_PATTERNS = [
    r"^athlete.*conflict.*\.ya?ml$",          # Dropbox / Google Drive "(conflicted copy)"
    r"^athlete \d+\.ya?ml$",                   # iCloud "athlete 2.yaml"
    r"^athlete-[^.]+\.ya?ml$",                 # OneDrive "athlete-PCNAME.yaml"
    r"^athlete \(\d+\)\.ya?ml$",               # "athlete (1).yaml"
]
README = """# Coach workspace

Created by claude-coach. Your profile, plans, reviews and adjustments live
here between conversations. Safe to put in a synced folder (iCloud Drive,
OneDrive, Dropbox, Google Drive): set CLAUDE_COACH_HOME to that folder.

- athlete.yaml — your profile (keep it private; it's never published)
- plans/, reviews/, adjustments/ — one dated file per entry, never overwritten
- sessions/ — how each reviewed session went against its plan
- drafts/ — next week as proposed by the scheduled weekly run, until you approve it
- workouts/ — exported workout files per week
- data/ — drop intervals.icu CSV exports or .fit files here
- activities/ — your imported activities, one small file each
- wellness/ — daily HRV, resting HR and sleep, one file per month
- history/ — previous versions of athlete.yaml
- pages/ — each week as a page to open on any device (rebuilt by the coach)
"""


class WorkspaceError(Exception):
    pass


# ------------------------------------------------------------------ location

def resolve(env: dict | None = None, system: str | None = None,
            home: pathlib.Path | None = None) -> tuple[pathlib.Path, str]:
    env = os.environ if env is None else env
    system = system or platform.system()
    home = home or pathlib.Path.home()
    if env.get("CLAUDE_COACH_HOME"):
        return pathlib.Path(env["CLAUDE_COACH_HOME"]).expanduser(), "CLAUDE_COACH_HOME"
    if system == "Windows":
        base = pathlib.Path(env["APPDATA"]) if env.get("APPDATA") else home / "AppData" / "Roaming"
        return base / "claude-coach", "windows default (%APPDATA%)"
    return home / ".claude-coach", f"{system.lower() or 'unix'} default (~/.claude-coach)"


# ------------------------------------------------------------------ helpers

def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def iso_week(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _check_week(s: str) -> str:
    if not re.fullmatch(r"\d{4}-W(0[1-9]|[1-4]\d|5[0-3])", s):
        raise WorkspaceError(f"week must look like 2026-W49, got {s!r}")
    return s


def _check_date(s: str) -> str:
    # strict: Python 3.11+ fromisoformat also accepts week dates like 2026-W49
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise WorkspaceError(f"date must be YYYY-MM-DD, got {s!r}")
    try:
        date.fromisoformat(s)
    except ValueError:
        raise WorkspaceError(f"date must be YYYY-MM-DD, got {s!r}")
    return s


def _write_new(path: pathlib.Path, data: bytes) -> None:
    """Create a file that must not exist yet (never overwrites)."""
    with open(path, "xb") as f:
        f.write(data)


# ------------------------------------------------------------------ operations

def init(root: pathlib.Path) -> list[str]:
    created = []
    for d in [root, *(root / x for x in DIRS)]:
        if not d.exists():
            d.mkdir(parents=True)
            created.append(str(d))
    readme = root / "README.md"
    if not readme.exists():
        readme.write_text(README, encoding="utf-8")
        created.append(str(readme))
    return created


def _require(root: pathlib.Path) -> None:
    if not (root / "plans").is_dir():
        raise WorkspaceError(f"no coach workspace at {root}; run `init` first")


def read_profile(root: pathlib.Path) -> tuple[str | None, str]:
    _require(root)
    p = root / PROFILE
    if not p.exists():
        return None, "new"
    data = p.read_bytes()
    return data.decode("utf-8"), fingerprint(data)


def write_profile(root: pathlib.Path, new_text: str, expect: str,
                  now: datetime | None = None) -> str:
    """Replace athlete.yaml if it still matches `expect` (or doesn't exist and expect == 'new').
    The previous version is copied to history/ first. Returns the new fingerprint."""
    _require(root)
    p = root / PROFILE
    current = p.read_bytes() if p.exists() else None
    actual = fingerprint(current) if current is not None else "new"
    if actual != expect:
        raise WorkspaceError(
            f"athlete.yaml changed since it was read (expected {expect}, found {actual}). "
            "Another session or a sync may have edited it: read it again and re-apply the changes.")
    data = new_text.encode("utf-8")
    if current is not None:
        if current == data:
            return actual
        stamp = (now or datetime.now()).strftime("%Y%m%dT%H%M%S")
        backup = root / "history" / f"athlete.{stamp}.yaml"
        n = 2
        while backup.exists():
            backup = root / "history" / f"athlete.{stamp}.{n}.yaml"
            n += 1
        _write_new(backup, current)
    tmp = root / f".{PROFILE}.tmp"
    tmp.write_bytes(data)
    os.replace(tmp, p)
    return fingerprint(data)


def new_entry(root: pathlib.Path, kind: str, key: str, content: str) -> pathlib.Path:
    """Store a plan/review/adjustment. An existing key gets a revision: 2026-W49.r2.md."""
    _require(root)
    if kind not in KINDS:
        raise WorkspaceError(f"kind must be one of {sorted(KINDS)}")
    key = _check_week(key) if KINDS[kind] == "week" else _check_date(key)
    folder = root / kind
    folder.mkdir(exist_ok=True)  # workspaces made before a kind existed (drafts, sessions)
    path = folder / f"{key}.md"
    n = 2
    while True:
        try:
            _write_new(path, content.encode("utf-8"))
            return path
        except FileExistsError:
            path = folder / f"{key}.r{n}.md"
            n += 1


def _sort_key(p: pathlib.Path):
    m = re.fullmatch(r"(.+?)(?:\.r(\d+))?\.md", p.name)
    return (m.group(1), int(m.group(2) or 1)) if m else (p.name, 0)


def entries(root: pathlib.Path, kind: str) -> list[pathlib.Path]:
    return sorted((root / kind).glob("*.md"), key=_sort_key)


def week_entries(root: pathlib.Path, kind: str, week: str) -> list[pathlib.Path]:
    return [p for p in entries(root, kind) if p.name.split(".")[0] == week]


def weekly_run(root: pathlib.Path, today: date | None = None) -> dict:
    """What the scheduled weekly run should do on `today`.

    It reviews the week that ended on the most recent Sunday (today, if today
    is Sunday) and drafts the week after it. A late run (the computer was off)
    covers the same weeks, and skips what is already done: the review if that
    week has one, the draft if the next week already has an agreed plan or a
    draft."""
    _require(root)
    today = today or date.today()
    last_sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    review_week = iso_week(last_sunday)
    plan_week = iso_week(last_sunday + timedelta(days=1))
    reviews = week_entries(root, "reviews", review_week)
    plans = week_entries(root, "plans", plan_week)
    drafts = week_entries(root, "drafts", plan_week)
    plan_monday = last_sunday + timedelta(days=1)
    return {
        "today": today.isoformat(),
        "review_week": review_week,
        "plan_week": plan_week,
        "plan_week_starts": plan_monday.isoformat(),
        "days_late": (today - last_sunday).days,
        "plan_week_started": today >= plan_monday,
        "review": reviews[-1].name if reviews else None,
        "plan": plans[-1].name if plans else None,
        "draft": drafts[-1].name if drafts else None,
        "do_review": not reviews,
        "do_draft": not plans and not drafts,
    }


def latest(root: pathlib.Path, kind: str) -> pathlib.Path | None:
    _require(root)
    e = entries(root, kind)
    return e[-1] if e else None


def conflicts(root: pathlib.Path) -> list[str]:
    found = []
    for f in root.iterdir():
        if f.name == PROFILE or not f.is_file():
            continue
        if any(re.match(p, f.name, re.IGNORECASE) for p in CONFLICT_PATTERNS):
            found.append(f.name)
    return sorted(found)


def status(root: pathlib.Path, how: str = "") -> dict:
    out = {"path": str(root), "chosen_by": how, "exists": (root / "plans").is_dir()}
    if not out["exists"]:
        out["next_step"] = "run init, then athlete-intake"
        return out
    p = root / PROFILE
    out["profile"] = ({"exists": True, "fingerprint": fingerprint(p.read_bytes()),
                       "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes")}
                      if p.exists() else {"exists": False})
    for kind in KINDS:
        e = entries(root, kind)
        out[kind] = {"count": len(e), "latest": e[-1].name if e else None}
    out["data_files"] = sorted(f.name for f in (root / "data").iterdir() if f.is_file())
    acts = sorted(p.name for p in (root / "activities").rglob("*.json")) if (root / "activities").is_dir() else []
    out["activities"] = {"count": len(acts), "latest": acts[-1][:10] if acts else None}
    out["sync_conflicts"] = conflicts(root)
    out["current_week"] = iso_week(date.today())
    return out


# ------------------------------------------------------------------ CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("path")
    sub.add_parser("init")
    sub.add_parser("status")
    sub.add_parser("read-profile")
    wp = sub.add_parser("write-profile")
    wp.add_argument("file")
    wp.add_argument("--expect", required=True)
    ne = sub.add_parser("new-entry")
    ne.add_argument("kind", choices=sorted(KINDS))
    ne.add_argument("file")
    g = ne.add_mutually_exclusive_group()
    g.add_argument("--week")
    g.add_argument("--date")
    la = sub.add_parser("latest")
    la.add_argument("kind", choices=sorted(KINDS))
    wk = sub.add_parser("week")
    wk.add_argument("--date")
    wk.add_argument("--next", action="store_true")
    wr = sub.add_parser("weekly-run")
    wr.add_argument("--date")
    a = ap.parse_args(argv)

    root, how = resolve()
    try:
        if a.cmd == "path":
            print(f"{root}\n(chosen by: {how})")
        elif a.cmd == "init":
            made = init(root)
            print("\n".join(f"created {m}" for m in made) or f"workspace already set up at {root}")
        elif a.cmd == "status":
            print(json.dumps(status(root, how), indent=2))
        elif a.cmd == "read-profile":
            text, fp = read_profile(root)
            print(f"fingerprint: {fp}", file=sys.stderr)
            if text is not None:
                print(text, end="")
        elif a.cmd == "write-profile":
            fp = write_profile(root, pathlib.Path(a.file).read_text(encoding="utf-8"), a.expect)
            print(f"saved athlete.yaml (fingerprint {fp})")
        elif a.cmd == "new-entry":
            if KINDS[a.kind] == "week":
                key = a.week or iso_week(date.today())
            else:
                key = a.date or date.today().isoformat()
            print(new_entry(root, a.kind, key, pathlib.Path(a.file).read_text(encoding="utf-8")))
        elif a.cmd == "latest":
            p = latest(root, a.kind)
            if p is None:
                sys.exit(f"no {a.kind} yet")
            print(f"# {p.name}", file=sys.stderr)
            print(p.read_text(encoding="utf-8"), end="")
        elif a.cmd == "week":
            d = date.fromisoformat(a.date) if a.date else date.today()
            if a.next:
                d += timedelta(weeks=1)
            print(iso_week(d))
        elif a.cmd == "weekly-run":
            d = date.fromisoformat(_check_date(a.date)) if a.date else None
            print(json.dumps(weekly_run(root, d), indent=2))
    except WorkspaceError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
