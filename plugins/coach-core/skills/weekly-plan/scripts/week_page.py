#!/usr/bin/env python3
"""Render a week's plan as one self-contained HTML page the athlete can look at.

Reads a saved plan (plans/<week>.md or drafts/<week>.md, format in
coach-workspace's references/entry-formats.md) and, optionally, the week's
activities, and writes a single HTML file: no scripts, fonts or images from
anywhere else, so it opens offline, on a phone, from a synced folder or as an
attachment, and nothing about the athlete is sent anywhere.

The page shows, for each day: the indoor and outdoor versions, coach notes,
the session's priority and whether it's done, moved, missed, today or still
to come (matched with compliance.py, same folder). Above the days: phase and
block, planned vs done time with a bar per day, and a countdown to the next
events.

Usage:
  python3 week_page.py --plan PLAN.md [--activities ACTS.json] [--events EVENTS.json]
                       [--today YYYY-MM-DD] [--out PAGE.html]

  --activities  activity-store rows for that week
                (`activity_store.py list --since <monday> --until <sunday> --format json`)
  --events      JSON list of {"name", "date", "priority"} (A/B/C/constraint), e.g. the
                profile's season.events; past events are left out
  --out         default: print the HTML to stdout

Stdlib only.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
from datetime import date, datetime, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compliance as comp  # noqa: E402

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
META_KEYS = ("Status", "Phase", "Check-in", "Changes")
STATUS_LABEL = {"done": "Done", "moved": "Done another day", "missed": "Missed", "today": "Today",
                "upcoming": "", "rest": "Rest", "partly": "Partly done"}


class PageError(Exception):
    pass


# ------------------------------------------------------------------ parsing

def parse_plan(text: str) -> dict:
    title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), "")
    m = re.search(r"(\d{4})-W(\d{2})", title)
    if not m:
        raise PageError("the plan's title has no ISO week (e.g. '# Plan 2026-W49 (...)')")
    week = m.group(0)
    monday = datetime.strptime(f"{week}-1", "%G-W%V-%u").date()
    meta = {}
    for line in text.splitlines():
        for k in META_KEYS:
            if line.startswith(k + ":"):
                meta[k] = line[len(k) + 1:].strip()
    rows = _table(text, monday)
    try:
        sessions = comp.sessions_from_plan(text)
    except comp.ComplianceError:
        sessions = []
    notes = [l.strip() for l in text.split("## Sessions")[0].splitlines()
             if re.match(r"^(Files|Not medical advice)", l.strip())]
    return {"title": title, "week": week, "monday": monday, "draft": title.lower().startswith("draft"),
            "meta": meta, "rows": rows, "sessions": sessions, "notes": notes}


def _table(text: str, monday: date) -> list[dict]:
    rows, in_table = [], False
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if in_table:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not in_table:
            in_table = True  # header row
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        cells += [""] * (4 - len(cells))
        idx = _weekday(cells[0])
        rows.append({"label": cells[0], "date": monday + timedelta(days=idx) if idx is not None else None,
                     "indoor": cells[1], "outdoor": cells[2], "notes": " | ".join(cells[3:]).strip(" |")})
    return rows


def _weekday(label: str) -> int | None:
    m = re.match(r"\W*([A-Za-z]{3})", label)
    return DAYS.index(m.group(1).lower()) if m and m.group(1).lower() in DAYS else None


def inline(md: str) -> str:
    """The little markdown the plan tables use: **bold**, `code`, *italic*."""
    s = html.escape(md, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def _plain(md: str) -> str:
    return re.sub(r"[*`]", "", md).strip()


# ------------------------------------------------------------------ model

def build(plan: dict, activities: list[dict], events: list[dict], today: date) -> dict:
    result = comp.compare(plan["sessions"], activities) if plan["sessions"] else {"sessions": [], "extra": []}
    by_day: dict[date, list[dict]] = {}
    for r in result["sessions"]:
        by_day.setdefault(date.fromisoformat(r["date"]), []).append(r)
    done_by_day: dict[date, int] = {}
    for a in activities:
        if a.get("sport") in ("cycling", "running") and not a.get("duplicate_of") and a.get("start"):
            d = date.fromisoformat(str(a["start"])[:10])
            done_by_day[d] = done_by_day.get(d, 0) + round((a.get("duration_s") or 0) / 60)

    days = []
    rows = {r["date"]: r for r in plan["rows"] if r["date"]}
    for i in range(7):
        d = plan["monday"] + timedelta(days=i)
        row = rows.get(d, {"label": f"{DAY_NAMES[i][:3]} {d.day} {d:%b}", "indoor": "", "outdoor": "", "notes": ""})
        sess = by_day.get(d, [])
        days.append({"date": d, "name": DAY_NAMES[i], "row": row, "sessions": sess,
                     "status": _day_status(d, sess, row, today),
                     "priority": _priority(sess),
                     "planned_min": sum(s.get("planned_min") or 0 for s in sess),
                     "done_min": done_by_day.get(d, 0)})

    planned = sum(d["planned_min"] for d in days)
    to_date = sum(d["planned_min"] for d in days if d["date"] < today
                  or (d["date"] == today and d["status"] in ("done", "partly")))
    done = sum(d["done_min"] for d in days)
    upcoming = sorted((e for e in events if e.get("date") and _date(e["date"]) and _date(e["date"]) >= today),
                      key=lambda e: _date(e["date"]))
    return {"plan": plan, "today": today, "days": days, "planned_min": planned,
            "planned_to_date_min": to_date, "done_min": done, "events": upcoming[:3]}


def _date(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _day_status(d: date, sess: list[dict], row: dict, today: date) -> str:
    if not sess:
        return "rest" if re.search(r"\brest\b", _plain(row["indoor"]) + " " + _plain(row["outdoor"]), re.I) \
            or not (row["indoor"] or row["outdoor"]) else ("today" if d == today else "upcoming")
    states = [s["status"] for s in sess]
    if all(s in ("done", "moved") for s in states):
        return "moved" if all(s == "moved" for s in states) else "done"
    if any(s in ("done", "moved") for s in states):
        return "partly"
    if d > today:
        return "upcoming"
    if d == today:
        return "today"
    return "missed"


def _priority(sess: list[dict]) -> str | None:
    ps = [s.get("priority") for s in sess]
    for p in ("key", "supporting", "optional"):
        if p in ps:
            return p
    return None


# ------------------------------------------------------------------ HTML

def _hm(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{h}h{m:02d}" if h else f"{m}'"


def _dates(monday: date) -> str:
    sun = monday + timedelta(days=6)
    left = f"{monday.day} {monday:%b}" if monday.month != sun.month else f"{monday.day}"
    return f"{left} – {sun.day} {sun:%b} {sun.year}"


def _chart(days: list[dict], today: date) -> str:
    peak = max([d["planned_min"] for d in days] + [d["done_min"] for d in days] + [60])
    w, h, gap, top = 44, 96, 10, 6
    out = [f'<svg viewBox="0 0 {7 * (w + gap)} {h + 34}" role="img" class="chart" '
           f'aria-label="Planned and done minutes per day">']
    for i, d in enumerate(days):
        x = i * (w + gap)
        ph = round((h - top) * d["planned_min"] / peak)
        dh = round((h - top) * d["done_min"] / peak)
        if ph:
            out.append(f'<rect class="planned" x="{x}" y="{h - ph}" width="{w}" height="{ph}" rx="4">'
                       f'<title>{d["name"]}: {_hm(d["planned_min"])} planned</title></rect>')
        if dh:
            out.append(f'<rect class="done" x="{x + 8}" y="{h - dh}" width="{w - 16}" height="{dh}" rx="3">'
                       f'<title>{d["name"]}: {_hm(d["done_min"])} done</title></rect>')
        cls = "axis today" if d["date"] == today else "axis"
        out.append(f'<text class="{cls}" x="{x + w / 2}" y="{h + 18}" text-anchor="middle">{d["name"][:3]}</text>')
    out.append(f'<line class="base" x1="0" x2="{7 * (w + gap) - gap}" y1="{h}" y2="{h}"/></svg>')
    return "".join(out)


def _countdown(events: list[dict], today: date) -> str:
    if not events:
        return ""
    items = []
    for e in events:
        days = (_date(e["date"]) - today).days
        when = "today" if days == 0 else f"in {days} days" if days < 21 else f"in {days // 7} weeks"
        pr = str(e.get("priority") or "")
        badge = f'<span class="race race-{html.escape(pr.lower())}">{html.escape(pr)}</span>' if pr else ""
        items.append(f'<li>{badge}<span class="ev">{html.escape(str(e.get("name", "")))}</span>'
                     f'<span class="when">{when} · {_date(e["date"]):%d %b}</span></li>')
    return f'<ul class="events">{"".join(items)}</ul>'


def _day_card(d: dict, today: date) -> str:
    row, st = d["row"], d["status"]
    same = re.match(r"\s*(same|—|-|rest)\b", _plain(row["outdoor"]), re.I) is not None
    classes = ["day", f"st-{st}"] + (["is-today"] if d["date"] == today else [])
    label = STATUS_LABEL.get(st, "")
    if st in ("done", "moved", "partly") and d["done_min"]:
        label += f" · {_hm(d['done_min'])}"
    pill = f'<span class="pill pill-{st}">{label}</span>' if label else ""
    prio = f'<span class="prio prio-{d["priority"]}">{d["priority"]}</span>' if d["priority"] else ""
    plan_min = f'<span class="mins">{_hm(d["planned_min"])}</span>' if d["planned_min"] else ""
    if st == "rest":
        body = '<p class="rest">Rest day</p>'
    else:
        outdoor = (f'<div class="opt"><h4>Outdoor</h4><p>{inline(row["outdoor"])}</p></div>'
                   if row["outdoor"] and not same else
                   f'<div class="opt same"><h4>Outdoor</h4><p>{inline(row["outdoor"]) or "Same workout"}</p></div>')
        body = (f'<div class="opts"><div class="opt"><h4>Indoor</h4><p>{inline(row["indoor"])}</p></div>'
                f'{outdoor}</div>')
        if row["notes"]:
            body += f'<p class="notes">{inline(row["notes"])}</p>'
    return (f'<section class="{" ".join(classes)}"><header><h3>{d["name"]} <small>{d["date"].day} '
            f'{d["date"]:%b}</small></h3>{prio}{plan_min}{pill}</header>{body}</section>')


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1b1f24;--muted:#5d6670;--line:#e2e6ea;--accent:#2f6fde;
--accent-soft:#dde8fb;--done:#1f8a4c;--done-soft:#dcf2e5;--warn:#b45309;--warn-soft:#fdecd3;
--miss:#b42318;--miss-soft:#fde2df;--key:#7c3aed;--key-soft:#ede5fd}
@media (prefers-color-scheme:dark){:root{--bg:#0f1216;--card:#181c22;--ink:#e8ebef;--muted:#9aa4af;
--line:#2a3038;--accent:#6b9cf0;--accent-soft:#1d2a40;--done:#4cc282;--done-soft:#163324;--warn:#f0a44b;
--warn-soft:#3a2810;--miss:#f07b70;--miss-soft:#3d1a17;--key:#b394f5;--key-soft:#2a2140}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,BlinkMacSystemFont,
"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:820px;margin:0 auto;padding:20px 16px 40px}
h1{font-size:22px;margin:0 0 2px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;
color:var(--muted);margin:24px 0 8px}
.sub{color:var(--muted);margin:0 0 12px}
.draft{background:var(--warn-soft);color:var(--warn);border-radius:8px;padding:8px 12px;margin:10px 0;font-weight:600}
.meta{margin:0;padding:0;list-style:none;display:grid;gap:4px}.meta li{color:var(--muted)}
.meta b{color:var(--ink);font-weight:600}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.stats{display:flex;gap:20px;flex-wrap:wrap;margin-bottom:6px}.stat b{display:block;font-size:20px}
.stat span{color:var(--muted);font-size:13px}
.chart{width:100%;max-width:440px;height:auto;margin-top:6px;display:block}.chart .planned{fill:var(--accent-soft)}
.chart .done{fill:var(--done)}.chart .axis{fill:var(--muted);font-size:12px}
.chart .axis.today{fill:var(--accent);font-weight:700}.chart .base{stroke:var(--line)}
.legend{font-size:12px;color:var(--muted)}.legend i{display:inline-block;width:10px;height:10px;
border-radius:2px;margin:0 4px 0 10px;vertical-align:-1px}
.events{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.events li{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.ev{font-weight:600}
.when{color:var(--muted);font-size:13px;width:100%;margin-top:-4px}
.race{font-size:11px;font-weight:700;border-radius:4px;padding:1px 6px;background:var(--line)}
.race-a{background:var(--key-soft);color:var(--key)}.race-b{background:var(--accent-soft);color:var(--accent)}
.days{display:grid;gap:10px}
.day{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px}
.day.is-today{border:2px solid var(--accent)}
.day header{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.day h3{font-size:16px;margin:0;flex:1 1 auto}.day h3 small{color:var(--muted);font-weight:400}
.st-done,.st-moved{opacity:.8}.st-rest{padding:10px 16px}.st-rest .rest{margin:4px 0 0;color:var(--muted)}
.pill{font-size:12px;font-weight:600;border-radius:999px;padding:2px 9px}
.pill-done,.pill-moved{background:var(--done-soft);color:var(--done)}
.pill-partly{background:var(--warn-soft);color:var(--warn)}
.pill-missed{background:var(--miss-soft);color:var(--miss)}
.pill-today{background:var(--accent);color:#fff}.pill-rest{background:var(--line);color:var(--muted)}
.prio{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.prio-key{color:var(--key)}.mins{font-size:13px;color:var(--muted)}
.opts{display:grid;grid-template-columns:1fr;gap:8px;margin-top:8px}
@media (min-width:640px){.opts{grid-template-columns:1fr 1fr}}
.opt{background:var(--bg);border-radius:8px;padding:8px 10px}
.opt h4{margin:0 0 2px;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.opt p{margin:0}.opt.same p{color:var(--muted)}
.notes{margin:8px 0 0;color:var(--muted)}
code{font:12px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--line);border-radius:4px;
padding:1px 4px;overflow-wrap:anywhere}
footer{margin-top:24px;color:var(--muted);font-size:13px}footer p{margin:4px 0}
"""


def render(model: dict) -> str:
    plan, today = model["plan"], model["today"]
    num = int(plan["week"][-2:])
    title = f"Week {num} · {_dates(plan['monday'])}"
    meta = "".join(f"<li><b>{k}:</b> {inline(v)}</li>" for k, v in plan["meta"].items() if k != "Status")
    draft = (f'<p class="draft">{inline(plan["meta"].get("Status", "Draft — not agreed yet"))}</p>'
             if plan["draft"] else "")
    total = model["planned_min"]
    stats = (f'<div class="stats"><div class="stat"><b>{_hm(total)}</b><span>planned</span></div>'
             f'<div class="stat"><b>{_hm(model["done_min"])}</b><span>done</span></div>')
    if plan["monday"] <= today <= plan["monday"] + timedelta(days=6):
        stats += (f'<div class="stat"><b>{_hm(model["planned_to_date_min"])}</b>'
                  f'<span>planned up to today</span></div>')
    stats += "</div>"
    legend = ('<div class="legend"><i style="background:var(--accent-soft)"></i>planned'
              '<i style="background:var(--done)"></i>done</div>')
    events = _countdown(model["events"], today)
    events_html = f'<h2>Coming up</h2><div class="card">{events}</div>' if events else ""
    days = "".join(_day_card(d, today) for d in model["days"])
    foot = "".join(f"<p>{inline(n)}</p>" for n in plan["notes"])
    if not any(n.startswith("Not medical advice") for n in plan["notes"]):
        foot += "<p>Not medical advice — consult a doctor about any health concern.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head>
<body><main>
<h1>{html.escape(title)}</h1>
<p class="sub">{html.escape(plan['week'])} · updated {today:%a %d %b}</p>
{draft}<ul class="meta">{meta}</ul>
<h2>This week</h2><div class="card">{stats}{_chart(model['days'], today)}{legend}</div>
{events_html}
<h2>Day by day</h2><div class="days">{days}</div>
<footer>{foot}</footer>
</main></body></html>
"""


# ------------------------------------------------------------------ CLI

def _load_json(path: str | None) -> list:
    if not path:
        return []
    text = sys.stdin.read() if path == "-" else pathlib.Path(path).read_text(encoding="utf-8")
    data = json.loads(text or "[]")
    if not isinstance(data, list):
        raise PageError(f"{path}: expected a JSON list")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--activities")
    ap.add_argument("--events")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today())
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        plan = parse_plan(pathlib.Path(a.plan).read_text(encoding="utf-8"))
        page = render(build(plan, _load_json(a.activities), _load_json(a.events), a.today))
    except (PageError, OSError, json.JSONDecodeError) as e:
        sys.exit(f"error: {e}")
    if a.out:
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
        print(out)
    else:
        sys.stdout.write(page)


if __name__ == "__main__":
    main()
