---
name: outdoor-ride
description: Decide whether a cycling session rides outdoors as written and, if not, write an outdoor alternative fitted to local terrain with the same training stimulus. Use for cycling sessions from weekly-plan or plan-adjust.
---

# outdoor-ride

Takes a session from `cycling-session` and makes sure the athlete can ride
it from home with the same training effect as indoors, using the `terrain`
section of `athlete.yaml` (`local-scouting`). If there's no terrain profile,
say so once and suggest `local-scouting`.

## 0. Does it need an alternative? The athlete's terrain decides

Whether a session rides outdoors as written depends on this athlete's
roads and the day, not on a fixed rule. Any stretch counts, not just
climbs: a climb, a long flat without lights or junctions, a rolling road or
a loop, for as long as it holds the effort without stopping. 2×20' sweet
spot is "as written" for an athlete with a 20' climb or a flat they can ride
20' uninterrupted, and needs an alternative for one whose longest stretch is
an 8'30 climb. The same athlete can get both in one week: 5×8' on their
weekday climb on Tuesday, 2×20' as written on their weekend climb on
Saturday. Never assume a
terrain; use the athlete's `terrain` from intake (`local-scouting`).

- **Steady rides** (endurance, recovery): always as written outdoors
  (section 1); their indoor side is the variant.
- **Interval sessions**: run `scripts/fit_reps.py` with every segment that
  suits the family and is reachable that day (section 2). Its decision:
  - `as_written`: a segment holds the planned reps. Outdoor column: "same
    workout, no separate outdoor version needed", plus where (that segment)
    and the outdoor targets.
  - `alternative`: reps reshaped to a segment keep the time in zone. Write
    the outdoor alternative on that segment (section 3).
  - `indoor`: no reachable terrain keeps the time in zone. Outdoor column:
    "indoor recommended" and which terrain would work (e.g. "weekend: the
    long climb").

An alternative must give **the same training stimulus** as the indoor
version: check it with `workout-export`'s `scripts/stimulus.py <indoor.json>
<outdoor.json>` (time in each work band within 10%, intensity within 3% FTP,
no less load). If it fails, rework the reps; if it still fails, recommend
indoor for that day. Never offer an alternative that does less, or more.

## 1. Steady rides (endurance, recovery)

Target **NP** in the zone (e.g. upper Z2) with a cap on climbs (top of Z3 for
Z2 rides), plus HR cap if the athlete uses one. Suggest a route type, not a
route: "rolling, avoid long steep climbs". Outdoors a long Z2 ride stays one
steady ride: the terrain keeps it varied. It's the indoor side that gets
broken into blocks (`cycling-session`).

## 2. Interval sessions: pick the segment

1. Take every segment in `terrain` that suits the family, with its `when`.
   What the athlete can reach changes with the day (e.g. an 8'30 climb on
   weekdays, a 30' climb or a long flat at weekends), so pass the session's day: the
   script keeps only segments reachable that day. Leave out segments whose
   trip there and back doesn't fit the day's time.
2. Each segment's duration at the session's effort: `minutes_at.<family>`
   (ridden time preferred), else an estimate from `scripts/climb_time.py`
   (say so); for a flat, rolling road or loop, `uninterrupted_min` (how
   long it holds a steady effort without stopping). On rolling roads, hold
   the target as average power and don't count descents as work.
3. Let the script choose:

```
python3 scripts/fit_reps.py \
  --family <family> --reps <n> --rep-min <min> --rest-min <min> \
  --day <mon..sun> --segment "<name>=<minutes>,<return minutes>@<when>" [--segment ...] \
  [--budget-min <time left for the main set>]
```

   It prefers a segment that holds the planned reps (`as_written`), then the
   reshaped set closest to the planned time in zone (`alternative`), and
   says `indoor` when nothing reachable keeps it. Reshaping keeps time in
   zone within 10% of the plan, never adds to it, rounds reps to 30" (5" for
   short reps), and uses the descent as recovery. Example: 3×12' sweet spot
   on a climb that takes 8'30 → 4×8'30, 34' in zone (−6%); the same session
   on a 13' climb or a 15' uninterrupted flat rides as written.
4. Per-segment detail is in `options` (`not_feasible`: shorter than the
   family's minimum rep; `shortened`: the day's time cuts time in zone).
   Don't offer a shortened set as the same session.

## 3. Write it

- Where: segment name and how many repeats, plus warm-up/cool-down riding.
- Targets: interval average power (from `cycling-zones`), cadence if it
  matters (low-cadence strength), recovery on the descent.
- What changed vs indoor and why, and that the stimulus is the same (e.g.
  "4×8'30 instead of 3×12' to fit your climb (or flat); 34' vs 36' in zone, same
  sweet-spot effect"), using the athlete's own segment names.
- Safety: no intervals on descents, in traffic or through junctions.
