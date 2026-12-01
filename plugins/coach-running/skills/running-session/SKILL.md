---
name: running-session
description: Choose and design running sessions from a standard library (easy, long, strides, tempo, threshold, intervals, hills, trail) at the right progression step, for road, trail or mixed focus, fitted to the athlete's time and terrain. Use when weekly-plan or plan-adjust needs the content of a running session.
---

# running-session

Running sessions come from a standard library of workout types used by
established coaches (Jack Daniels, Joe Friel), with general-practice
progressions (`references/session-library.md`). It is a first version meant
to be refined over time; the library says where a rule is general practice.

Intensities use `running-zones` (Friel). Paces are shown in the athlete's
unit (min/km or min/mile).

## 1. Focus and constraints

- `sports.running.focus`: `road`, `trail` or `mix` (set at intake or in
  `season-goals`; the A race's terrain decides if unset).
- Days and minutes from `weekly-plan`; terrain from `terrain` (`local-scouting`).
- **Be dynamic about terrain, like cycling.** Many athletes can only reach
  trails or real hills at weekends. On weekdays, use what is reachable:
  - hill repeats on whatever short hill, bridge ramp or car-park ramp is
    near home; or a treadmill at 5–10% incline;
  - stairs or step-ups for climbing strength when there's no hill at all;
  - keep long trail runs and vertical-gain runs for days with time to get to
    trails.

## 2. Pick the family and step

- Distribution by phase: mostly easy running in base (with strides and
  short hills), tempo/threshold added in build, race-specific work (pace for
  road; climbing and descending for trail) in peak.
- Current step per family from `progressions.running`; advance one step
  when the last session was completed with consistent pace/effort across
  reps; otherwise repeat. Recovery weeks drop 1–2 steps.
- **Running increase limit**: total weekly running time may rise at most
  `adaptation.running_ramp_limit_pct` (10% by default) over the previous
  comparable week. See `coaching-safety`. Long run growth counts toward it.

## 3. Fit to terrain

For terrain-dependent sessions (hill repeats, long hills, trail intervals),
reshape the main set to the reachable hill with
`scripts/fit_reps.py --family run_hill_repeats|run_intervals|run_threshold|run_tempo ...`
(same rules as cycling: keep time in zone within 10%, never add, jog down as
recovery). If nothing fits, use the treadmill or stairs alternative and say so.

## 4. Write the session

One version (running is the same indoors and out), with:
1. Name, purpose, family and step.
2. Structure with paces (road) or HR/RPE (hills, trail) in the athlete's unit.
3. Where: which terrain segment or alternative.
4. Coach notes: priority, what to record, fuelling for runs over 75–90 min.
5. Workout JSON for `workout-export` (Garmin `.fit` uses pace or HR targets
   and is rendered with `--outdoor` unless it's a treadmill session: reps
   timed, lap button to start each rep and for warm-up and the way home).
