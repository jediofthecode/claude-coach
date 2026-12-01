#!/usr/bin/env python3
"""Render the athlete's season as one self-contained HTML page.

The season-long companion of weekly-plan's week page: where they are in the
season, what's coming, how training has gone and what to watch. One HTML file
with no scripts, fonts or images from anywhere else, so it opens offline, on a
phone, from a synced folder or as an attachment, and nothing about the athlete
is sent anywhere.

The page shows:
  - today: the current phase, its week and block pattern, the next events;
  - a timeline of the season's phases with events, constraints and today;
  - weekly load (bars) and hours from the activity store, recovery weeks and
    load spikes marked (from intervals_csv.py, same folder);
  - countdowns, targets (current / target / by / on track) and flags.

Usage:
  python3 season_page.py --season SEASON.json [--weeks SUMMARY.json]
                         [--today YYYY-MM-DD] [--out PAGE.html]

  --season  JSON object: the profile's `season` (`events`, `phases`), optionally its
            `goal` (shown when there's no A race ahead) and, from the
            status check, optional `headline` (one or two sentences), `targets`
            (list of {"metric", "current", "target", "by", "on_track"}) and
            `flags` (list of short strings). Without `targets`, the current
            phase's own `targets` are listed.
  --weeks   intervals_csv.py JSON (`--format json`) for the window to chart,
            e.g. the last 12 weeks or the whole season so far
  --out     default: print the HTML to stdout

Stdlib only.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import sys
from datetime import date, timedelta

PHASES = ("base", "build", "peak", "taper", "transition", "maintenance")
PRIORITY_ORDER = {"A": 0, "B": 1, "C": 2}


class PageError(Exception):
    pass


def _date(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def esc(v) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


# ------------------------------------------------------------------ model

def build(season: dict, summary: dict | None, today: date) -> dict:
    phases = []
    for p in season.get("phases") or []:
        s, e = _date(p.get("start")), _date(p.get("end"))
        if s and e and e >= s:
            phases.append({**p, "start": s, "end": e, "kind": str(p.get("name", "")).lower()})
    phases.sort(key=lambda p: p["start"])
    events = []
    for ev in season.get("events") or []:
        d = _date(ev.get("date"))
        if d:
            events.append({**ev, "date": d, "end": _date(ev.get("end")) or d,
                           "priority": str(ev.get("priority") or "")})
    events.sort(key=lambda e: e["date"])
    if not phases and not events:
        raise PageError("the season has no phases or events with dates (run season-goals first)")

    current = next((p for p in phases if p["start"] <= today <= p["end"]), None)
    where = None
    if current:
        week = (today - current["start"]).days // 7 + 1
        weeks = ((current["end"] - current["start"]).days + 1 + 6) // 7
        where = {"phase": current, "week": week, "weeks": weeks}
    nxt = next((p for p in phases if p["start"] > today), None)
    races = [e for e in events if e["priority"].upper() in PRIORITY_ORDER and e["date"] >= today]
    next_a = next((e for e in races if e["priority"].upper() == "A"), None)
    phases_left = len([p for p in phases if p["end"] >= today and next_a and p["start"] <= next_a["date"]])

    # the season spans its phases (and events after them); events before the first phase are history
    first = min(p["start"] for p in phases) if phases else min(e["date"] for e in events)
    last = max([p["end"] for p in phases] + [e["end"] for e in events])
    events = [e for e in events if e["end"] >= first]
    done_weeks = max(0, min((today - first).days, (last - first).days) // 7)
    total_weeks = max(1, ((last - first).days + 1 + 6) // 7)

    targets = season.get("targets")
    if targets is None and current:
        targets = [{"metric": t} for t in current.get("targets") or []]
    return {"today": today, "phases": phases, "events": events, "where": where, "next_phase": nxt,
            "upcoming": [e for e in events if e["end"] >= today], "next_a": next_a,
            "phases_left_to_a": phases_left, "first": first, "last": last,
            "season_weeks": (done_weeks, total_weeks), "headline": season.get("headline"),
            "targets": targets or [], "flags": season.get("flags") or [],
            "goal": season.get("goal") if isinstance(season.get("goal"), dict) else None,
            "weeks": _weeks(summary), "summary": summary or {}}


def _weeks(summary: dict | None) -> list[dict]:
    out = []
    for w in (summary or {}).get("weeks") or []:
        ws = _date(w.get("week_start"))
        if ws:
            out.append({"start": ws, "load": round(w.get("total_load") or 0),
                        "hours": w.get("endurance_hours") or 0, "kind": w.get("kind"),
                        "spike": bool(w.get("spike")), "complete": w.get("complete", True)})
    return out


# ------------------------------------------------------------------ HTML pieces

def _when(d: date, today: date) -> str:
    days = (d - today).days
    if days < 0:
        return "now"
    if days == 0:
        return "today"
    if days < 21:
        return f"in {days} days"
    w, r = divmod(days, 7)
    return f"in {w} weeks" + (f" {r} d" if r else "")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _badge(priority: str) -> str:
    p = priority.upper()
    if p in PRIORITY_ORDER:
        return f'<span class="race race-{p.lower()}">{esc(p)}</span>'
    return '<span class="race race-x">—</span>' if p else ""


def _phase_label(p: dict) -> str:
    return str(p.get("name", "")).capitalize()


def _timeline(m: dict) -> str:
    first, last, today = m["first"], m["last"], m["today"]
    span = max(1, (last - first).days + 1)
    W, top, bar = 1000, 30, 40
    x = lambda d: round((d - first).days / span * W, 1)  # noqa: E731
    out = [f'<svg viewBox="-14 0 {W + 28} 116" class="timeline" role="img" '
           f'aria-label="Season phases from {first:%d %b %Y} to {last:%d %b %Y}">']
    for e in m["events"]:  # constraints as a band behind the phases
        if e["priority"].lower() == "constraint":
            out.append(f'<rect class="constraint" x="{x(e["date"])}" y="{top - 6}" '
                       f'width="{max(3, x(e["end"] + timedelta(1)) - x(e["date"]))}" height="{bar + 12}">'
                       f'<title>{esc(e.get("name"))}: {e["date"]:%d %b} – {e["end"]:%d %b}</title></rect>')
    for p in m["phases"]:
        kind = p["kind"] if p["kind"] in PHASES else "other"
        x0, x1 = x(p["start"]), x(p["end"] + timedelta(1))
        out.append(f'<rect class="ph ph-{kind}" x="{x0}" y="{top}" width="{max(1, x1 - x0 - 2)}" '
                   f'height="{bar}" rx="4"><title>{esc(_phase_label(p))}: {p["start"]:%d %b} – '
                   f'{p["end"]:%d %b %Y}</title></rect>')
        if x1 - x0 > 60:
            out.append(f'<text class="phl" x="{x0 + 6}" y="{top + 26}">{esc(_phase_label(p))}</text>')
    for e in m["events"]:
        pr = e["priority"].upper()
        if pr not in PRIORITY_ORDER:
            continue
        cx = x(e["date"]) + 1
        out.append(f'<path class="ev ev-{pr.lower()}" d="M{cx} {top - 22} l10 10 l-10 10 l-10 -10 z">'
                   f'<title>{esc(e.get("name"))} ({pr}) · {e["date"]:%d %b %Y}</title></path>')
    d = date(first.year, first.month, 1)
    while d <= last:  # month ticks
        if d >= first:
            out.append(f'<text class="mon" x="{x(d)}" y="{top + bar + 26}">{d:%b}</text>')
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    if first <= today <= last:
        tx = x(today)
        out.append(f'<line class="now" x1="{tx}" x2="{tx}" y1="2" y2="{top + bar + 6}"/>'
                   f'<text class="nowl" x="{min(tx + 5, W - 50)}" y="14">today</text>')
    out.append("</svg>")
    return "".join(out)


def _phase_list(m: dict) -> str:
    today, rows = m["today"], []
    for p in m["phases"]:
        cur = p["start"] <= today <= p["end"]
        past = p["end"] < today
        kind = p["kind"] if p["kind"] in PHASES else "other"
        cls = "cur" if cur else ("past" if past else "")
        extra = f' · {esc(p["block_pattern"])}' if p.get("block_pattern") else ""
        rows.append(f'<li class="{cls}"><i class="sw ph-{kind}"></i><b>{esc(_phase_label(p))}</b>'
                    f'<span>{p["start"]:%d %b} – {p["end"]:%d %b}{extra}</span>'
                    f'{"<em>now</em>" if cur else ""}</li>')
    return f'<ul class="phases">{"".join(rows)}</ul>' if rows else ""


def _load_chart(weeks: list[dict]) -> str:
    if not weeks:
        return '<p class="muted">No training data yet: the chart fills in as activities are synced or imported.</p>'
    n = len(weeks)
    peak = max([w["load"] for w in weeks] + [50])
    bw, gap, h, top = 28, 8, 120, 18
    W = n * (bw + gap)
    out = [f'<svg viewBox="0 0 {W} {h + 34}" class="chart" style="max-width:{round(W * 1.8)}px" '
           f'role="img" aria-label="Weekly training load">']
    every = 1 if n <= 14 else 2 if n <= 28 else 4
    for i, w in enumerate(weeks):
        x = i * (bw + gap)
        bh = round((h - top) * w["load"] / peak)
        cls = ("spike" if w["spike"] else "recovery" if w["kind"] == "recovery"
               else "progress" if not w["complete"] else "load")
        label = {"spike": "load spike", "recovery": "recovery week", "progress": "in progress",
                 "load": "load week"}[cls]
        if bh:
            out.append(f'<rect class="b {cls}" x="{x}" y="{h - bh}" width="{bw}" height="{bh}" rx="3">'
                       f'<title>Week of {w["start"]:%d %b}: load {w["load"]}, {w["hours"]} h ({label})'
                       f'</title></rect>')
            if n <= 16:
                out.append(f'<text class="val" x="{x + bw / 2}" y="{h - bh - 4}" text-anchor="middle">'
                           f'{w["hours"]:g}h</text>')
        if i % every == 0:
            out.append(f'<text class="axis" x="{x + bw / 2}" y="{h + 16}" text-anchor="middle">'
                       f'{w["start"].day} {w["start"]:%b}</text>')
    out.append(f'<line class="base" x1="0" x2="{W - gap}" y1="{h}" y2="{h}"/></svg>')
    return "".join(out)


def _countdowns(m: dict) -> str:
    items = []
    for e in m["upcoming"]:
        when = _when(e["date"], m["today"])
        dates = (f'{e["date"]:%d %b} – {e["end"]:%d %b}' if e["end"] != e["date"] else f'{e["date"]:%a %d %b %Y}')
        target = f'<span class="tg">{esc(e["target"])}</span>' if e.get("target") else ""
        items.append(f'<li>{_badge(e["priority"])}<span class="evn">{esc(e.get("name"))}</span>'
                     f'<span class="when">{when} · {dates}</span>{target}</li>')
    return f'<ul class="events">{"".join(items)}</ul>' if items else '<p class="muted">No events ahead.</p>'


def _targets(m: dict) -> str:
    rows = m["targets"]
    if not rows:
        return ""
    has = lambda k: any(r.get(k) not in (None, "") for r in rows)  # noqa: E731
    cols = [k for k in ("current", "target", "by", "on_track") if has(k)]
    head = "".join(f"<th>{c.replace('_', ' ').capitalize()}</th>" for c in cols)
    body = ""
    for r in rows:
        cells = ""
        for c in cols:
            v = r.get(c)
            if c == "on_track" and v not in (None, ""):
                ok = v is True or str(v).lower() in ("yes", "true", "on track")
                cells += f'<td><span class="ok-{"y" if ok else "n"}">{esc("yes" if v is True else v)}</span></td>'
            else:
                cells += f"<td>{esc(v)}</td>"
        body += f"<tr><td>{esc(r.get('metric'))}</td>{cells}</tr>"
    return (f'<h2>Targets</h2><div class="card scroll"><table><thead><tr><th>Target</th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1b1f24;--muted:#5d6670;--line:#e2e6ea;--accent:#2f6fde;
--accent-soft:#dde8fb;--done:#1f8a4c;--done-soft:#dcf2e5;--warn:#b45309;--warn-soft:#fdecd3;
--miss:#b42318;--miss-soft:#fde2df;--key:#7c3aed;--key-soft:#ede5fd;
--rec:#b9cdf3;--base:#7aa7ef;--build:#e8a25a;--peak:#a07ae8;--taper:#4cb782;--transition:#b8c0c8;--maintenance:#5bb3c4}
@media (prefers-color-scheme:dark){:root{--bg:#0f1216;--card:#181c22;--ink:#e8ebef;--muted:#9aa4af;
--line:#2a3038;--accent:#6b9cf0;--accent-soft:#1d2a40;--done:#4cc282;--done-soft:#163324;--warn:#f0a44b;
--warn-soft:#3a2810;--miss:#f07b70;--miss-soft:#3d1a17;--key:#b394f5;--key-soft:#2a2140;
--rec:#3b5482;--base:#4f7fcf;--build:#c47f37;--peak:#8461cc;--taper:#36996a;--transition:#4a525c;--maintenance:#3a8d9c}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,BlinkMacSystemFont,
"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:820px;margin:0 auto;padding:20px 16px 40px}
h1{font-size:22px;margin:0 0 2px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;
color:var(--muted);margin:24px 0 8px}
.sub,.muted{color:var(--muted)}.sub{margin:0 0 12px}
.headline{font-size:16px;margin:8px 0 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.scroll{overflow-x:auto}
.stats{display:grid;gap:12px 20px;grid-template-columns:repeat(auto-fit,minmax(130px,1fr))}.stat b{display:block;font-size:20px}
.stat span{color:var(--muted);font-size:13px}
.tl{overflow-x:auto;margin:0 -4px}.timeline{width:100%;min-width:600px;height:auto;display:block}
.ph-base{fill:var(--base);background:var(--base)}.ph-build{fill:var(--build);background:var(--build)}
.ph-peak{fill:var(--peak);background:var(--peak)}.ph-taper{fill:var(--taper);background:var(--taper)}
.ph-maintenance{fill:var(--maintenance);background:var(--maintenance)}
.ph-transition,.ph-other{fill:var(--transition);background:var(--transition)}
.timeline .phl{fill:#fff;font-size:18px;font-weight:600}
.timeline .constraint{fill:var(--line)}
.timeline .mon{fill:var(--muted);font-size:18px}
.timeline .now{stroke:var(--ink);stroke-width:2}.timeline .nowl{fill:var(--ink);font-size:16px;font-weight:700}
.ev{stroke:var(--card);stroke-width:1.5}.ev-a{fill:var(--key)}.ev-b{fill:var(--accent)}.ev-c{fill:var(--muted)}
.phases{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:4px}
.phases li{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.phases li span{color:var(--muted);font-size:13px}
.phases li.past{opacity:.55}.phases li.cur b{color:var(--accent)}
.phases em{font-style:normal;font-size:11px;font-weight:700;background:var(--accent);color:#fff;
border-radius:999px;padding:1px 8px}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px}
.chart{width:100%;height:auto;display:block;max-height:260px}
.chart .b.load{fill:var(--accent)}.chart .b.recovery{fill:var(--rec)}
.chart .b.spike{fill:var(--miss)}.chart .b.progress{fill:none;stroke:var(--accent);stroke-dasharray:3 2}
.chart .val{fill:var(--muted);font-size:10px}.chart .axis{fill:var(--muted);font-size:10px}
.chart .base{stroke:var(--line)}
.legend{font-size:12px;color:var(--muted);margin-top:6px}.legend i{display:inline-block;width:10px;height:10px;
border-radius:2px;margin:0 4px 0 10px;vertical-align:-1px}.legend i:first-child{margin-left:0}
.events{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.events li{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.evn{font-weight:600}
.when{color:var(--muted);font-size:13px;width:100%;margin-top:-4px}
.tg{font-size:13px;width:100%;margin-top:-6px}
.race{font-size:11px;font-weight:700;border-radius:4px;padding:1px 6px;background:var(--line)}
.race-a{background:var(--key-soft);color:var(--key)}.race-b{background:var(--accent-soft);color:var(--accent)}
.race-x{color:var(--muted)}
table{border-collapse:collapse;width:100%;font-size:14px}th{text-align:left;font-size:12px;color:var(--muted);
font-weight:600}th,td{padding:6px 8px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}
.ok-y{color:var(--done);font-weight:600}.ok-n{color:var(--warn);font-weight:600}
.flags{margin:0;padding:0;list-style:none;display:grid;gap:6px}
.flags li{background:var(--warn-soft);color:var(--warn);border-radius:8px;padding:8px 12px}
footer{margin-top:24px;color:var(--muted);font-size:13px}footer p{margin:4px 0}
"""


def render(m: dict) -> str:
    today = m["today"]
    yrs = f"{m['first'].year}" + (f"–{str(m['last'].year)[-2:]}" if m["last"].year != m["first"].year else "")
    title = f"Season {yrs}"
    stats = []
    if m["where"]:
        w = m["where"]
        bp = f" · {esc(w['phase']['block_pattern'])}" if w["phase"].get("block_pattern") else ""
        stats.append(f'<div class="stat"><b>{esc(_phase_label(w["phase"]))}</b>'
                     f'<span>week {w["week"]} of {w["weeks"]}{bp}</span></div>')
    elif m["next_phase"]:
        stats.append(f'<div class="stat"><b>{esc(_phase_label(m["next_phase"]))}</b>'
                     f'<span>starts {_when(m["next_phase"]["start"], today)}</span></div>')
    if m["next_a"]:
        a = m["next_a"]
        stats.append(f'<div class="stat"><b>{(a["date"] - today).days // 7} weeks</b>'
                     f'<span>to {esc(a.get("name"))}</span></div>')
    elif m["goal"]:
        g = m["goal"]
        by = _date(g.get("date"))
        stats.append(f'<div class="stat"><b>{esc(g.get("description") or "Goal")}</b>'
                     f'<span>{"by " + format(by, "%d %b %Y") if by else "goal"}</span></div>')
    done, total = m["season_weeks"]
    stats.append(f'<div class="stat"><b>{done} / {total}</b><span>season weeks</span></div>')
    headline = f'<p class="headline">{esc(m["headline"])}</p>' if m["headline"] else ""
    note = ""
    if m["where"] and m["where"]["phase"].get("notes"):
        note = f'<p class="muted" style="margin:10px 0 0">{esc(m["where"]["phase"]["notes"])}</p>'

    s = m["summary"]
    block = s.get("block") or {}
    trend = s.get("load_trend") or {}
    bits = []
    if trend.get("change_pct") is not None:
        bits.append(f"last load week {trend['change_pct']:+d}% vs the one before")
    if block.get("last_recovery_week"):
        bits.append(f"last recovery week {_date(block['last_recovery_week']):%d %b}")
    if block.get("recovery_due"):
        bits.append("recovery week due")
    trend_line = f'<p class="muted" style="margin:0 0 6px">{esc(_cap("; ".join(bits)))}</p>' if bits else ""
    legend = ('<div class="legend"><i style="background:var(--accent)"></i>load week'
              '<i style="background:var(--rec)"></i>recovery week'
              '<i style="background:var(--miss)"></i>load spike (&gt;10%) · bar height = load, label = hours</div>'
              if m["weeks"] else "")

    flags = "".join(f"<li>{esc(f)}</li>" for f in m["flags"])
    flags_html = f'<h2>Flags</h2><ul class="flags">{flags}</ul>' if flags else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{CSS}</style></head>
<body><main>
<h1>{esc(title)}</h1>
<p class="sub">{m['first']:%d %b %Y} – {m['last']:%d %b %Y} · updated {today:%a %d %b}</p>
<div class="card"><div class="stats">{"".join(stats)}</div>{headline}{note}</div>
<h2>The season</h2><div class="card"><div class="tl">{_timeline(m)}</div>{_phase_list(m)}</div>
<h2>Coming up</h2><div class="card">{_countdowns(m)}</div>
<h2>Training load by week</h2><div class="card">{trend_line}{_load_chart(m['weeks'])}{legend}</div>
{_targets(m)}
{flags_html}
<footer><p>Not medical advice — consult a doctor about any health concern.</p></footer>
</main></body></html>
"""


# ------------------------------------------------------------------ CLI

def _load(path: str | None, kind: type):
    if not path:
        return None
    text = sys.stdin.read() if path == "-" else pathlib.Path(path).read_text(encoding="utf-8")
    data = json.loads(text or "null")
    if not isinstance(data, kind):
        raise PageError(f"{path}: expected a JSON {'object' if kind is dict else 'list'}")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", required=True)
    ap.add_argument("--weeks")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today())
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        page = render(build(_load(a.season, dict), _load(a.weeks, dict), a.today))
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
