---
name: outdoor-ride
description: Decide whether a cycling session rides outdoors as written and, if not, write an outdoor alternative fitted to local terrain with the same training stimulus. Use for cycling sessions from weekly-plan or plan-adjust.
---

# outdoor-ride

Takes a session from `cycling-session` and makes sure the athlete can ride
it from home with the same training effect as indoors, using the `terrain`
section of `athlete.yaml` (`local-scouting`). If there's no terrain profile,
say so once and suggest `local-scouting`.

## 0. Does it need an alternative?

Not every session does; an alternative is there for sessions that are hard
to ride outdoors, not as a rule.
- **Rides outdoors as written** (no alternative, Outdoor column "same
  workout, no separate outdoor version needed" with outdoor targets):
  endurance and recovery rides (section 1, the steady ride; their indoor
  side is the variant),
  short reps (VO2max, 30/15s, sprints, openers) on a safe flat or climb, and
  any interval set that `fit_reps.py` leaves unchanged on a reachable
  segment.
- **Needs an alternative**: long continuous efforts (tempo, sweet spot,
  threshold blocks of ~15' and more) that the athlete's roads can't hold
  without traffic, junctions or descents breaking them up, i.e. the set is
  reshaped by `fit_reps.py` (section 2).
- **Indoor only**: `not_feasible` on every reachable segment.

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
- What changed vs indoor and why, and that the stimulus is the same (e.g.
  "4×8'30 instead of 3×12' to fit the climb; 34' vs 36' in zone, same
  sweet-spot effect").
- Safety: no intervals on descents, in traffic or through junctions.
