---
name: outdoor-ride
description: Write the outdoor version of a cycling session, reshaped to fit the athlete's local terrain (climbs, flats) while keeping its time in zone. Use for every outdoor cycling session produced by weekly-plan or plan-adjust.
---

# outdoor-ride

Takes a session from `cycling-session` and turns it into something the
athlete can actually ride from home, using the `terrain` section of
`athlete.yaml` (`local-scouting`). Terrain is always taken into account; if
there's no terrain profile, say so once and suggest `local-scouting`.

## 1. Steady rides (endurance, recovery)

Target **NP** in the zone (e.g. upper Z2) with a cap on climbs (top of Z3 for
Z2 rides), plus HR cap if the athlete uses one. Suggest a route type, not a
route: "rolling, avoid long steep climbs".

## 2. Interval sessions: pick the segment

1. Find segments in `terrain` that suit the family and are reachable that
   day (`when`, minutes available including travel).
2. Use the segment's duration at the target effort: ridden time if known,
   otherwise an estimate from `scripts/climb_time.py`.
3. Reshape the main set:

```
python3 scripts/fit_reps.py \
  --family <family> --reps <n> --rep-min <min> --rest-min <min> \
  --segment-min <segment duration> --return-min <descent/turnaround> \
  [--budget-min <time left for the main set>]
```

   The script keeps time in zone within 10% of the plan, never adds to it,
   rounds reps to 30" (5" for short reps), and uses the descent as recovery.
   Example: 3×12' sweet spot on a climb that takes 8'30 → 4×8'30, 34' in
   zone (−6%), recovering on the descent.
4. **`not_feasible`** (segment shorter than the family's minimum rep, e.g.
   tempo on an 8' climb): recommend the indoor version for that day, and say
   which terrain would work (e.g. "weekend: Vaugneray → Yzeron").
5. **`shortened`** (time budget too small): say how much time in zone is lost.

## 3. Write it

- Where: segment name and how many repeats, plus warm-up/cool-down riding.
- Targets: interval average power (from `cycling-zones`), cadence if it
  matters (low-cadence strength), recovery on the descent.
- What changed vs indoor and why (e.g. "4×8'30 instead of 3×12' to fit the
  climb; 34' vs 36' in zone").
- Safety: no intervals on descents, in traffic or through junctions.
