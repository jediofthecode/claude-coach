#!/usr/bin/env python3
"""Check that the coach is set up to work, and say how to fix what isn't.

Local checks only: Python, the workspace and its profile, sync conflicts,
environment variables the Claude desktop app and scheduled tasks can't see,
data freshness and where the weekly loop stands. The intervals.icu
connection and the scheduled task are checked by /coach-doctor with their
own tools; this script only reports what it can see on disk.

Never prints a secret: for the intervals.icu key it only says where a value
is set, never the value.

Usage:
  python3 coach_doctor.py [--format text|json] [--date YYYY-MM-DD]

Each check has a status: ok, info, warn (works, but something will bite) or
fail (the coach can't work until fixed), a message and, unless ok, a fix.
Exit code 1 if any check fails.

Stdlib only. Uses coach_workspace.py and wellness_store.py (same folder).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import sys
import tempfile
from datetime import date, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import activity_store as store  # noqa: E402
import coach_workspace as ws  # noqa: E402
import wellness_store as wst  # noqa: E402

MIN_PYTHON = (3, 9)
STALE_ACTIVITY_DAYS = 8
SHELL_PROFILES = [".zshrc", ".zprofile", ".zshenv", ".bash_profile", ".bashrc", ".profile",
                  ".config/fish/config.fish"]
VARS = ("CLAUDE_COACH_HOME", "INTERVALS_ICU_API_KEY")


def check(name, status, message, fix=None):
    out = {"check": name, "status": status, "message": message}
    if fix and status != "ok":
        out["fix"] = fix
    return out


# ------------------------------------------------------------------ environment sources

def shell_exports(home: pathlib.Path) -> dict[str, list[tuple[str, str]]]:
    """VAR -> [(profile file, value)] for `export VAR=...` / `set -x VAR ...` lines in shell profiles."""
    found: dict[str, list[tuple[str, str]]] = {}
    for rel in SHELL_PROFILES:
        p = home / rel
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#"):
                continue
            for var in VARS:
                m = (re.match(rf"(?:export\s+)?{var}=(.*)$", line)
                     or re.match(rf"set\s+-[a-zA-Z]*x[a-zA-Z]*\s+{var}\s+(.*)$", line))
                if m:
                    found.setdefault(var, []).append((f"~/{rel}", _unquote(m.group(1))))
    return found


def _unquote(v: str) -> str:
    v = v.split(" #")[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1]
    return v


def settings_env(home: pathlib.Path) -> dict[str, str]:
    """The "env" block of ~/.claude/settings.json (what the desktop app and scheduled tasks see)."""
    p = home / ".claude" / "settings.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    env = data.get("env") if isinstance(data, dict) else None
    return {k: str(v) for k, v in env.items()} if isinstance(env, dict) else {}


def _expand(v: str, home: pathlib.Path) -> str:
    v = v.replace("${HOME}", str(home)).replace("$HOME", str(home))
    if v.startswith("~"):
        v = str(home) + v[1:]
    return os.path.normpath(v) if v else v


# ------------------------------------------------------------------ checks

def check_python(version=None) -> dict:
    v = version or sys.version_info[:3]
    shown = ".".join(map(str, v))
    if tuple(v[:2]) < MIN_PYTHON:
        return check("python", "fail", f"Python {shown} at {sys.executable} is too old",
                     "Install Python 3.9 or newer (python.org, or `xcode-select --install` on a Mac) "
                     "and make sure `python3` runs it.")
    return check("python", "ok", f"Python {shown} ({sys.executable})")


def check_env_vars(home: pathlib.Path, env: dict) -> list[dict]:
    shell = shell_exports(home)
    settings = settings_env(home)
    out = []

    # CLAUDE_COACH_HOME: shell-only means the app and scheduled runs use a different folder
    in_shell = shell.get("CLAUDE_COACH_HOME", [])
    in_settings = settings.get("CLAUDE_COACH_HOME")
    if in_shell and not in_settings:
        out.append(check("workspace_env", "warn",
                         f"CLAUDE_COACH_HOME is set in {in_shell[-1][0]} but not in ~/.claude/settings.json: "
                         "the Claude desktop app and scheduled runs don't read shell profiles and will use "
                         "the default folder instead",
                         'Add it under "env" in ~/.claude/settings.json with the full path, e.g. '
                         '"env": {"CLAUDE_COACH_HOME": "/Users/you/Library/Mobile Documents/'
                         'com~apple~CloudDocs/claude-coach"}, then restart the app.'))
    elif in_shell and in_settings and _expand(in_shell[-1][1], home) != _expand(in_settings, home):
        out.append(check("workspace_env", "warn",
                         f"CLAUDE_COACH_HOME differs between {in_shell[-1][0]} and ~/.claude/settings.json: "
                         "the terminal and the app would use different workspaces",
                         "Make both the same path (or remove the shell one)."))
    elif in_shell or in_settings or env.get("CLAUDE_COACH_HOME"):
        out.append(check("workspace_env", "ok", "CLAUDE_COACH_HOME is set where the app can see it"))

    # intervals.icu key: only where it is set, never the value
    key_shell = [f for f, v in shell.get("INTERVALS_ICU_API_KEY", []) if v]
    if key_shell:
        out.append(check("intervals_key_env", "warn",
                         f"An intervals.icu API key is exported in {', '.join(key_shell)}: the Claude desktop "
                         "app and scheduled runs don't read shell profiles, so the coach there won't see it",
                         "Enter the key in the plugin's settings instead: `/plugin configure coach-core` "
                         "(run `claude` in a terminal if your app has no plugin settings), restart, then "
                         "remove the export line."))
    if settings.get("INTERVALS_ICU_API_KEY"):
        out.append(check("intervals_key_settings", "warn",
                         "An intervals.icu API key is stored in plain text in ~/.claude/settings.json",
                         "Move it to the plugin's settings (`/plugin configure coach-core`, kept in your "
                         "system's credential store) and remove it from settings.json."))
    return out


def check_workspace(root: pathlib.Path, how: str, today: date) -> list[dict]:
    out = []
    if not (root / "plans").is_dir():
        return [check("workspace", "fail", f"No coach workspace at {root} ({how})",
                      "Run /coach-setup.")]
    try:
        with tempfile.NamedTemporaryFile(dir=root, prefix=".doctor-", delete=True):
            pass
        out.append(check("workspace", "ok", f"Workspace at {root} ({how})"))
    except OSError as e:
        out.append(check("workspace", "fail", f"Can't write to the workspace at {root}: {e.strerror}",
                         "Check the folder's permissions, or that the synced drive is available."))

    st = ws.status(root, how)
    if st["sync_conflicts"]:
        out.append(check("sync_conflicts", "fail",
                         f"Conflicting copies of the profile: {', '.join(st['sync_conflicts'])}",
                         "Open them next to athlete.yaml, keep the right version as athlete.yaml and "
                         "delete the copies."))

    p = root / ws.PROFILE
    if not p.exists():
        out.append(check("profile", "fail", "No athlete.yaml yet", "Run /coach-setup."))
    else:
        text = p.read_text(encoding="utf-8", errors="replace")
        missing = [k for k in ("health", "goal", "sports", "availability")
                   if not re.search(rf"^{k}:", text, re.MULTILINE)]
        if missing:
            out.append(check("profile", "warn", f"athlete.yaml has no {', '.join(missing)} section",
                             "Run /coach-setup to complete the profile."))
        elif not re.search(r"^\s+cleared_by_doctor:\s*true\b", text, re.MULTILINE):
            out.append(check("profile", "warn",
                             "Doctor clearance isn't recorded as yes: the coach won't prescribe training",
                             "If a doctor has cleared you, tell the coach (it updates "
                             "health.cleared_by_doctor)."))
        else:
            out.append(check("profile", "ok", "athlete.yaml is complete"))

    latest = st["activities"]["latest"]
    if not latest:
        out.append(check("activities", "warn", "No activities stored yet",
                         "Connect intervals.icu (the coach syncs on /coach-week), or drop an intervals.icu "
                         "CSV export or .fit files in data/."))
    else:
        age = (today - date.fromisoformat(latest)).days
        if age > STALE_ACTIVITY_DAYS:
            out.append(check("activities", "warn",
                             f"{st['activities']['count']} activities, the newest {age} days old ({latest})",
                             "Run /coach-week to sync, or drop a new export in data/. If you've trained "
                             "since, check intervals.icu receives your rides (Strava-sourced ones can't "
                             "be read)."))
        else:
            out.append(check("activities", "ok",
                             f"{st['activities']['count']} activities, newest {latest}"))
    if st["data_files"]:
        df = store.data_file_status(root)
        if df["not_imported"]:
            out.append(check("data_folder", "info",
                             f"Not imported yet from data/: {', '.join(df['not_imported'])}",
                             "Run /coach-week (it imports new exports), or `activity_store.py import-csv` "
                             "/ `import-fit`; activities already stored are skipped."))
        elif df["imported"]:
            out.append(check("data_folder", "ok",
                             f"{len(df['imported'])} export(s) in data/, all imported"))
        if df["unreadable"]:
            out.append(check("data_files_unreadable", "warn",
                             f"Can't read these files in data/: {', '.join(df['unreadable'])}",
                             "Re-export them from intervals.icu (activities CSV) or your device (.fit), "
                             "or remove them."))

    last_w = wst.last_day(root)
    out.append(check("wellness", "ok" if last_w else "info",
                     f"Wellness up to {last_w}" if last_w else "No wellness data (HRV, resting HR, sleep)",
                     "Optional: with intervals.icu connected, the coach syncs it on /coach-week."))

    run = ws.weekly_run(root, today)
    this_week = ws.iso_week(today)
    plans = ws.week_entries(root, "plans", this_week)
    if plans:
        msg = f"This week ({this_week}) has a plan ({plans[-1].name})"
        if run["draft"] and not run["plan"] and run["plan_week"] != this_week:
            msg += f"; next week ({run['plan_week']}) is drafted and waiting for /coach-week"
        out.append(check("weekly", "ok", msg))
    elif run["draft"]:
        out.append(check("weekly", "info", f"{run['plan_week']} is drafted, not yet agreed",
                         "Run /coach-week to check in and approve it."))
    else:
        out.append(check("weekly", "info", f"No plan for this week ({this_week})",
                         "Run /coach-week to plan it."))
    return out


def run_checks(env=None, home=None, today=None, system=None) -> list[dict]:
    env = os.environ if env is None else env
    home = home or pathlib.Path.home()
    today = today or date.today()
    root, how = ws.resolve(env, system, home)
    return [check_python(), *check_env_vars(home, env), *check_workspace(root, how, today)]


ICON = {"ok": "✓", "info": "·", "warn": "!", "fail": "✗"}


def to_text(results: list[dict]) -> str:
    lines = []
    for r in results:
        lines.append(f"{ICON[r['status']]} {r['check']}: {r['message']}")
        if r.get("fix"):
            lines.append(f"    fix: {r['fix']}")
    counts = {s: sum(1 for r in results if r["status"] == s) for s in ("fail", "warn")}
    lines.append(f"{counts['fail']} to fix, {counts['warn']} warnings")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--date", type=date.fromisoformat, default=None)
    a = ap.parse_args(argv)
    results = run_checks(today=a.date)
    print(json.dumps(results, indent=1) if a.format == "json" else to_text(results))
    sys.exit(1 if any(r["status"] == "fail" for r in results) else 0)


if __name__ == "__main__":
    main()
