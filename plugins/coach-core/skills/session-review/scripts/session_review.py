#!/usr/bin/env python3
"""How well was a session done? Prescribed workout vs the recording, rep by rep.

Inputs:
  - the prescribed workout: canonical workout JSON (workout-export
    references/workout-schema.md), the same file the workout files were rendered from;
  - the recording's per-second streams: `fit_activity.py FILE.fit --streams`, the
    intervals.icu `activity_streams` tool's file, or intervals.icu's raw stream list
    ([{"type": "watts", "data": [...]}, ...]).

Each work step (type `interval`; a workout without intervals uses its `steady`
steps with a target) is located in the recording: the reps are placed in order,
each where the recording best matches its target, at least a quarter of the planned rest
after the previous one (outdoors the rest is often longer: waiting for the lap
button, riding back down). Indoors on a timed file that is simply where the reps were.

A `steady` step (a Z2 ride) is judged as a whole: on NP for power (outdoors
the plain average and second-by-second checks are skewed by coasting and
climbs) and on time ridden rather than time above the floor.

Per rep: mean output against the target, time in the target band, how long the
effort was held, HR, cadence, the rest before it, and a verdict:
  on_target  mean within the band (2% tolerance, 3 bpm for HR)
  under / over
  cut_short  effort held for less than 85% of the rep
  not_done   effort held for less than 30% of the rep (or no data)
Per set (same target, 2+ reps): fade from first to last rep and HR drift
(advance a progression step only when the last rep holds about the same as the
first: Cusick). Whole session: planned vs recorded time, work time in the target
band, NP / IF / TSS for cycling (Coggan), and for a steady session of 60' or more
aerobic decoupling (Friel's Pw:HR or Pa:HR; under 5% = good aerobic endurance).

Flags are facts for the coach, not feedback: the coach words the feedback.

Stdlib only.

Usage:
  python3 session_review.py --workout W49_Tue_SS_3x15.json --streams streams.json \\
      [--ftp 295] [--format markdown|json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys

STEADY_TOL = 0.03      # a single-value power/pace target counts as value +-3%
MEAN_TOL = 0.02        # verdict tolerance on the mean (fraction of the target's middle)
HR_TOL = 3             # bpm
HELD_FLOOR = 0.90      # an effort is "held" while the smoothed output is >= 90% of the band's low end
CUT_SHORT, NOT_DONE = 0.85, 0.30
SMOOTH_S = 10          # rolling mean for power and speed before band checks
STEADY_SMOOTH_S = 30   # steady rides: terrain makes 10 s too jumpy
FILL_GAP_S = 5         # recordings with gaps up to this long (smart recording) are filled forward
FADE_FLAG = 0.03       # last rep more than 3% below the first
DECOUPLING_FLAG = 0.05
MIN_DECOUPLING_S = 3600
VARIABLE_VI = 1.10     # NP/AP above this: too variable for a meaningful decoupling (Friel: steady effort)
OUTDOOR_COASTING = 0.03  # share of zero-power seconds that marks an outdoor ride
CHANNELS = ("watts", "heartrate", "cadence", "velocity")
ICU_NAMES = {"watts": "watts", "heartrate": "heartrate", "cadence": "cadence",
             "velocity_smooth": "velocity", "time": "time", "distance": "distance"}


class ReviewError(Exception):
    pass


# ---------------------------------------------------------------- inputs

def load_streams(data) -> dict:
    """Normalise streams to {"time": [...], "watts": [...], ...} (missing channels left out)."""
    if isinstance(data, list):  # intervals.icu: [{"type": ..., "data": [...]}]
        out = {}
        for s in data:
            k = ICU_NAMES.get(s.get("type"))
            if k and s.get("data") is not None:
                out[k] = s["data"]
        data = out
    if not isinstance(data, dict) or not data.get("time"):
        raise ReviewError("streams need a 'time' channel")
    n = len(data["time"])
    out = {k: v for k, v in data.items() if k not in CHANNELS}
    for k in CHANNELS:
        v = data.get(k)
        if v is not None and len(v) == n and any(x is not None for x in v):
            out[k] = v
    return out


def to_seconds(streams: dict) -> tuple[int, dict]:
    """Resample to one value per second from the first sample; short gaps filled forward,
    longer gaps (pauses) stay None."""
    times = [int(round(t)) for t in streams["time"]]
    t0 = times[0]
    length = times[-1] - t0 + 1
    out = {}
    for k in CHANNELS:
        if k not in streams:
            continue
        arr = [None] * length
        last_t, last_v = None, None
        for t, v in zip(times, streams[k]):
            i = t - t0
            if not 0 <= i < length:
                continue
            if last_t is not None and v is not None and last_v is not None and 1 < i - last_t <= FILL_GAP_S:
                for j in range(last_t + 1, i):
                    arr[j] = last_v
            if v is not None:
                arr[i] = float(v)
                last_t, last_v = i, float(v)
        out[k] = arr
    return length, out


def channel_for(target: dict | None) -> str | None:
    if not target:
        return None
    return {"power_pct": "watts", "pace": "velocity", "hr": "heartrate"}.get(target.get("type"))


def band(target: dict, ftp: float | None) -> tuple[float, float]:
    """The target as (low, high) in the channel's units (W, m/s, bpm)."""
    tt = target["type"]
    if tt == "power_pct":
        if not ftp:
            raise ReviewError("power targets need --ftp (the FTP the session was ridden with)")
        if "value" in target:
            v = float(target["value"])
            lo, hi = v * (1 - STEADY_TOL), v * (1 + STEADY_TOL)
        elif "low" in target:
            lo, hi = float(target["low"]), float(target["high"])
        else:
            a, b = float(target["from"]), float(target["to"])
            lo, hi = min(a, b), max(a, b)
        return lo * ftp, hi * ftp
    if tt == "pace":
        slow, fast = float(target["low_s_per_km"]), float(target["high_s_per_km"])
        return 1000 / max(slow, fast), 1000 / min(slow, fast)
    if tt == "hr":
        return float(target["low_bpm"]), float(target["high_bpm"])
    raise ReviewError(f"unknown target type {tt!r}")


def flatten(workout: dict) -> list[dict]:
    steps = []
    for s in workout.get("steps") or []:
        if s.get("type") == "repeat":
            n = int(s.get("count", 1))
            for r in range(n):
                for sub in s["steps"]:
                    steps.append({**sub, "rep": r + 1, "reps": n})
        else:
            steps.append(dict(s))
    if not steps:
        raise ReviewError("workout has no steps")
    return steps


def work_indices(steps: list[dict]) -> list[int]:
    w = [i for i, s in enumerate(steps) if s.get("type") == "interval" and s.get("target")]
    if not w:
        w = [i for i, s in enumerate(steps) if s.get("type") == "steady" and s.get("target")]
    return w


# ---------------------------------------------------------------- maths

def prefix(arr):
    """Prefix sums of values and of present-sample counts."""
    ps, pc = [0.0], [0]
    for v in arr:
        ps.append(ps[-1] + (v or 0.0))
        pc.append(pc[-1] + (v is not None))
    return ps, pc


def rolling(arr, w):
    out, run, cnt = [], 0.0, 0
    for i, v in enumerate(arr):
        if v is not None:
            run, cnt = run + v, cnt + 1
        if i >= w and arr[i - w] is not None:
            run, cnt = run - arr[i - w], cnt - 1
        out.append(run / cnt if cnt and v is not None else None)
    return out


def centred(arr, w):
    """Rolling mean centred on each sample (no lag at the start of an effort)."""
    r = rolling(arr, w)
    h = w // 2
    return [r[i + h] if i + h < len(r) and arr[i] is not None else None for i in range(len(arr))]


def mean(arr, a, b):
    vals = [v for v in arr[a:b] if v is not None]
    return sum(vals) / len(vals) if vals else None


def np_coggan(watts) -> float | None:
    vals = [v or 0.0 for v in watts]
    if len(vals) < 60:
        return None
    r = rolling(vals, 30)[29:]
    return (sum(x ** 4 for x in r) / len(r)) ** 0.25


MIN_GAP = 0.25        # a rest may be cut to a quarter of the plan (flagged below 80%)
EFFORT_CEIL = 1.15     # for placing reps: smoothed output within [90% of low, 115% of high] is the effort


def align(length: int, arrays: dict, steps: list[dict], work: list[int], bands: dict) -> list[int]:
    """Start second of each work step: ordered, non-overlapping, at least a quarter of the
    planned gap after the previous one. A window scores by the share of it that looks like the
    effort (smoothed output near the band), then by how close its mean is to the band."""
    total_planned = sum(int(s["duration_s"]) for s in steps)
    horizon = length + total_planned  # windows may run past the recording: they score as no data
    grid = max(1, math.ceil(horizon * len(work) / 1_500_000))
    pad = lambda a: (a or []) + [None] * (horizon - len(a or []))  # noqa: E731
    values, effort = {}, {}
    for i in work:
        k = channel_for(steps[i]["target"])
        if k not in values:
            values[k] = prefix(pad(arrays.get(k)))
        if bands[i] not in effort:
            lo, hi = bands[i]
            sm = pad(centred(arrays[k], SMOOTH_S) if k in ("watts", "velocity") else arrays[k])
            raw = pad(arrays[k])
            # half from the smoothed output near the band (robust to noise), half from the raw
            # samples at or above the floor (sharp edges, so a rep isn't pulled into its rest)
            effort[bands[i]] = prefix([0.5 * (v is not None and lo * HELD_FLOOR <= v <= hi * EFFORT_CEIL)
                                       + 0.5 * (r is not None and r >= lo * HELD_FLOOR)
                                       for v, r in zip(sm, raw)])[0]

    def score(i, s):
        k = channel_for(steps[i]["target"])
        d = int(steps[i]["duration_s"])
        ps, pc = values[k]
        n = pc[s + d] - pc[s]
        ef = effort[bands[i]]
        share = (ef[s + d] - ef[s]) / d  # no data counts as no effort
        if n < d * 0.5:
            return share
        lo, hi = bands[i]
        mid = (lo + hi) / 2
        return share - 0.1 * abs((ps[s + d] - ps[s]) / n - mid) / mid  # closeness only breaks ties

    lead = sum(int(s["duration_s"]) for s in steps[:work[0]])
    prev_best, chains = None, []
    for j, i in enumerate(work):
        d = int(steps[i]["duration_s"])
        starts = list(range(0, horizon - d + 1, grid))
        cur, back = [None] * len(starts), [None] * len(starts)
        if j == 0:
            earliest = int(lead * 0.5)  # the warm-up may be cut short, not skipped
            for c, s in enumerate(starts):
                if s >= earliest:
                    cur[c] = score(i, s)
        else:
            pd = int(steps[work[j - 1]]["duration_s"])
            min_gap = int(sum(int(x["duration_s"]) for x in steps[work[j - 1] + 1:i]) * MIN_GAP)
            best, arg, p = None, None, 0  # best previous chain ending early enough for start s
            for c, s in enumerate(starts):
                while p < len(starts) and starts[p] + pd + min_gap <= s:
                    if prev_best[p] is not None and (best is None or prev_best[p] > best):
                        best, arg = prev_best[p], p
                    p += 1
                if best is not None:
                    cur[c] = best + score(i, s)
                    back[c] = arg
        chains.append((starts, back))
        prev_best = cur
    c = max((x for x in range(len(prev_best)) if prev_best[x] is not None),
            key=lambda x: prev_best[x], default=None)
    if c is None:
        raise ReviewError("the recording is too short to place the workout's reps")
    out = []
    for starts, back in reversed(chains):
        out.append(starts[c])
        c = back[c]
    return list(reversed(out))


# ---------------------------------------------------------------- review

def mmss(s) -> str:
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def pace(v) -> str | None:
    return None if not v else mmss(1000 / v) + "/km"


def review(workout: dict, streams: dict, ftp: float | None = None) -> dict:
    streams = load_streams(streams)
    length, arr = to_seconds(streams)
    steps = flatten(workout)
    work = work_indices(steps)
    if not work:
        raise ReviewError("workout has no steps with a target to compare (interval or steady)")
    bands = {}
    for i in work:
        k = channel_for(steps[i]["target"])
        if k not in arr:
            raise ReviewError(f"the recording has no {k} data for this workout's targets")
        bands[i] = band(steps[i]["target"], ftp)
    starts = align(length, arr, steps, work, bands)

    reps, flags = [], []
    prev_end = None
    for j, (i, s) in enumerate(zip(work, starts)):
        st, d = steps[i], int(steps[i]["duration_s"])
        k = channel_for(st["target"])
        lo, hi = bands[i]
        mid = (lo + hi) / 2
        raw = (arr[k] + [None] * (s + d))[s:s + d]
        smooth_s = STEADY_SMOOTH_S if st.get("type") == "steady" else SMOOTH_S
        win = rolling(raw, smooth_s) if k in ("watts", "velocity") else raw  # smoothed inside the rep only
        m = mean(raw, 0, d)
        present = [v for v in win if v is not None]
        held = sum(1 for v in present if v >= lo * HELD_FLOOR)
        steady = st.get("type") == "steady"
        np_ = None
        if steady:
            # a steady ride is judged as a whole: time ridden, and NP for power (outdoors,
            # coasting and climbs make the plain average and second-by-second checks meaningless)
            held = sum(1 for v in raw if v is not None)
            if k == "watts":
                np_ = np_coggan([v for v in raw if v is not None])
                m = np_ if np_ is not None else m
        in_band = sum(1 for v in present if lo <= v <= hi)
        tol = HR_TOL if k == "heartrate" else mid * MEAN_TOL
        if m is None or held < d * NOT_DONE:
            verdict = "not_done"
        elif held < d * CUT_SHORT:
            verdict = "cut_short"
        elif m < lo - tol:
            verdict = "under"
        elif m > hi + tol:
            verdict = "over"
        else:
            verdict = "on_target"
        planned_rest = None
        if j:
            planned_rest = sum(int(x["duration_s"]) for x in steps[work[j - 1] + 1:i])
        rep = {"step": j + 1, "label": _label(st), "start": mmss(s), "planned_s": d,
               "target": _target_text(st["target"], lo, hi, ftp), "channel": k,
               "mean": None if m is None else round(m, 2 if k == "velocity" else 0),
               "in_band_pct": round(100 * in_band / d), "held_pct": round(100 * held / d),
               "verdict": verdict,
               "rest_before_s": None if prev_end is None else s - prev_end,
               "planned_rest_s": planned_rest}
        if np_ is not None:
            rep["judged_on"] = "np"
        if k == "watts" and m is not None and ftp:
            rep["pct_ftp"] = round(100 * m / ftp)
        if k == "velocity" and m:
            rep["pace"] = pace(m)
        for c, name in (("heartrate", "hr"), ("cadence", "cadence"), ("watts", "watts")):
            if c in arr and c != k:
                v = mean(arr[c] + [None] * (s + d), s, s + d)
                if v is not None:
                    rep[name] = round(v)
        if "heartrate" in arr:
            hr_win = [v for v in (arr["heartrate"] + [None] * (s + d))[s:s + d] if v is not None]
            if hr_win:
                rep["hr_max"] = round(max(hr_win))
        reps.append(rep)
        prev_end = s + d
        if rep["rest_before_s"] is not None and planned_rest and rep["rest_before_s"] < planned_rest * 0.8:
            flags.append(f"rest before {rep['label']} {mmss(rep['rest_before_s'])} vs {mmss(planned_rest)} planned")

    if "watts" in arr:
        pw = [v for v in arr["watts"] if v is not None]
        coasting = sum(1 for v in pw if v == 0) / len(pw) if pw else 0
        easy_blocks = [i for i in work if steps[i].get("type") == "interval"
                       and steps[i]["target"].get("type") == "power_pct" and ftp
                       and sum(bands[i]) / 2 < 0.76 * ftp]
        if coasting >= OUTDOOR_COASTING and len(easy_blocks) >= 3 and len(easy_blocks) == len(work):
            flags.append(f"recording looks like an outdoor ride ({round(100 * coasting)}% coasting) but the "
                         "workout is endurance in blocks: if that is the indoor variant, compare with the "
                         "steady outdoor version")

    for r in reps:
        if r["verdict"] != "on_target":
            flags.append(f"{r['label']}: {r['verdict'].replace('_', ' ')}")

    sets = _sets(work, steps, reps, flags)
    session = _session(workout, steps, work, reps, arr, length, ftp, flags)
    return {"workout": workout.get("name"), "sport": workout.get("sport"), "ftp": ftp,
            "reps": reps, "sets": sets, "session": session, "flags": flags}


def _label(st) -> str:
    name = st.get("name") or st.get("type")
    return f"{name} {st['rep']}/{st['reps']}" if st.get("reps") else name


def _target_text(t, lo, hi, ftp) -> str:
    if t["type"] == "power_pct":
        return f"{round(lo)}-{round(hi)} W ({round(100 * lo / ftp)}-{round(100 * hi / ftp)}% FTP)"
    if t["type"] == "pace":
        return f"{pace(lo)}-{pace(hi)}"
    return f"{round(lo)}-{round(hi)} bpm"


def _sets(work, steps, reps, flags) -> list[dict]:
    """Group consecutive reps with the same target; fade and HR drift per group of 2+."""
    groups, cur = [], []
    for i, r in zip(work, reps):
        key = json.dumps(steps[i]["target"], sort_keys=True), int(steps[i]["duration_s"])
        if cur and cur[0][0] == key:
            cur.append((key, r))
        else:
            if cur:
                groups.append(cur)
            cur = [(key, r)]
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        rs = [r for _, r in g]
        if len(rs) < 2:
            continue
        done = [r for r in rs if r["verdict"] != "not_done" and r["mean"]]
        item = {"reps": len(rs), "target": rs[0]["target"],
                "on_target": sum(r["verdict"] == "on_target" for r in rs)}
        if len(done) >= 2:
            first, last = done[0], done[-1]
            fade = (last["mean"] - first["mean"]) / first["mean"]
            item["fade_pct"] = round(100 * fade, 1)
            if first.get("hr") and last.get("hr"):
                item["hr_drift_bpm"] = last["hr"] - first["hr"]
            item["held_like_first"] = fade >= -FADE_FLAG
            if fade < -FADE_FLAG:
                flags.append(f"set {rs[0]['target']}: last rep {abs(item['fade_pct'])}% below the first")
        item["progression_ready"] = bool(item["on_target"] == len(rs) and item.get("held_like_first"))
        out.append(item)
    return out


def _session(workout, steps, work, reps, arr, length, ftp, flags) -> dict:
    planned = sum(int(s["duration_s"]) for s in steps)
    chan = next(iter(arr.values()))
    recorded = sum(1 for v in chan if v is not None)
    planned_work = sum(int(steps[i]["duration_s"]) for i in work)
    in_band = sum(r["in_band_pct"] * r["planned_s"] / 100 for r in reps)
    out = {"planned_s": planned, "recorded_s": recorded, "planned": mmss(planned), "recorded": mmss(recorded),
           "work_planned": mmss(planned_work), "work_in_band": mmss(in_band),
           "work_in_band_pct": round(100 * in_band / planned_work) if planned_work else None}
    if recorded < planned * 0.85:
        flags.append(f"session {mmss(recorded)} recorded vs {mmss(planned)} planned")
    if "watts" in arr and ftp:
        np_ = np_coggan(arr["watts"])
        if np_:
            if_ = np_ / ftp
            out.update({"np": round(np_), "if": round(if_, 2),
                        "tss": round(recorded / 3600 * if_ ** 2 * 100)})
    steady = all(s.get("type") != "interval" for s in steps)
    out_ch = "watts" if "watts" in arr else "velocity" if "velocity" in arr else None
    if out_ch == "watts" and out.get("np"):
        ap = mean(arr["watts"], 0, len(arr["watts"]))
        if ap:
            out["vi"] = round(out["np"] / ap, 2)
    if steady and out_ch and "heartrate" in arr and recorded >= MIN_DECOUPLING_S:
        dec = decoupling(arr[out_ch], arr["heartrate"])
        if dec is not None:
            out["decoupling_pct"] = round(100 * dec, 1)
            out["decoupling_basis"] = "Pw:HR" if out_ch == "watts" else "Pa:HR"
            if out.get("vi", 1) > VARIABLE_VI:
                out["decoupling_note"] = f"variable ride (VI {out['vi']}): indicative only"
            elif dec > DECOUPLING_FLAG:
                flags.append(f"aerobic decoupling {out['decoupling_pct']}% (over 5%)")
    return out


def decoupling(output, hr) -> float | None:
    """Friel: (output/HR first half - second half) / first half, over samples with both."""
    pairs = [(o, h) for o, h in zip(output, hr) if o and h]  # moving / pedalling only: coasting skews it
    if len(pairs) < 600:
        return None
    half = len(pairs) // 2
    def ratio(ps):
        return (sum(o for o, _ in ps) / len(ps)) / (sum(h for _, h in ps) / len(ps))
    r1, r2 = ratio(pairs[:half]), ratio(pairs[half:])
    return (r1 - r2) / r1 if r1 else None


# ---------------------------------------------------------------- output

VERDICT = {"on_target": "on target", "under": "under", "over": "over",
           "cut_short": "cut short", "not_done": "not done"}


def markdown(r: dict) -> str:
    lines = [f"### {r['workout']}", ""]
    lines.append("| Rep | Start | Target | Done | In band | Held | HR | Rest | Verdict |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for x in r["reps"]:
        if x["channel"] == "watts":
            done = ("NP " if x.get("judged_on") == "np" else "") + f"{x['mean']:.0f} W" + (f" ({x['pct_ftp']}%)" if "pct_ftp" in x else "") if x["mean"] else "—"
        elif x["channel"] == "velocity":
            done = x.get("pace") or "—"
        else:
            done = f"{x['mean']:.0f} bpm" if x["mean"] else "—"
        rest = "" if x["rest_before_s"] is None else mmss(x["rest_before_s"]) + (
            f" ({mmss(x['planned_rest_s'])})" if x["planned_rest_s"] else "")
        lines.append(f"| {x['label']} | {x['start']} | {x['target']} | {done} | {x['in_band_pct']}% | "
                     f"{x['held_pct']}% | {x.get('hr', '—')} | {rest} | {VERDICT[x['verdict']]} |")
    for s in r["sets"]:
        bits = [f"{s['on_target']}/{s['reps']} on target"]
        if "fade_pct" in s:
            bits.append(f"last vs first {s['fade_pct']:+}%")
        if "hr_drift_bpm" in s:
            bits.append(f"HR {s['hr_drift_bpm']:+} bpm")
        bits.append("ready to progress" if s["progression_ready"] else "repeat this step")
        lines += ["", f"Set {s['target']}: " + ", ".join(bits)]
    se = r["session"]
    parts = [f"recorded {se['recorded']} of {se['planned']} planned",
             f"work in band {se['work_in_band']} of {se['work_planned']} ({se['work_in_band_pct']}%)"]
    if "np" in se:
        parts.append(f"NP {se['np']} W, IF {se['if']}, TSS {se['tss']}" + (f", VI {se['vi']}" if "vi" in se else ""))
    if "decoupling_pct" in se:
        parts.append(f"{se['decoupling_basis']} decoupling {se['decoupling_pct']}%"
                     + (f" ({se['decoupling_note']})" if "decoupling_note" in se else ""))
    lines += ["", "Session: " + "; ".join(parts) + "."]
    if r["flags"]:
        lines += ["", "Flags:"] + [f"- {f}" for f in r["flags"]]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workout", required=True)
    ap.add_argument("--streams", required=True)
    ap.add_argument("--ftp", type=float)
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a = ap.parse_args(argv)
    try:
        with open(a.workout, encoding="utf-8") as f:
            workout = json.load(f)
        with open(a.streams, encoding="utf-8") as f:
            streams = json.load(f)
        r = review(workout, streams, a.ftp)
    except (OSError, json.JSONDecodeError, ReviewError, KeyError, ValueError) as e:
        sys.exit(f"error: {e}")
    print(json.dumps(r, indent=1) if a.format == "json" else markdown(r))


if __name__ == "__main__":
    main()
