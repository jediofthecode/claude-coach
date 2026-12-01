---
name: fitness-assessment
description: Choose, schedule and interpret a fitness test (cycling FTP, threshold heart rate, running threshold pace) to set training zones. Use when zones are missing, when training-review flags them as stale, or after a test result is shared.
---

# fitness-assessment

On demand, not a fixed step: triggered by intake `gaps`, by `training-review`
(threshold stale or evidence it has moved), or when the athlete asks.
Protocols are standard published field tests; compute results with
`scripts/thresholds.py`, never by hand.

## 0. Safety first

Show the full `coaching-safety` disclaimer. Schedule a maximal test only if
`health.cleared_by_doctor` is `true` and the athlete feels well (no illness,
no unusual fatigue). Never the day after a hard session.

## 1. Choose the test

Ask which equipment they'll use and what they've done before; offer one
default and one alternative.

| Sport | Test | Result | Notes |
|---|---|---|---|
| Cycling | **Ramp test** (default indoors) | FTP = 75% of best 1-min power | short, repeatable; can over-estimate FTP for anaerobic riders, under-estimate for diesel types |
| Cycling | **20-min test** | FTP = 95% of 20-min average | needs pacing skill; good outdoors on a long steady climb |
| Cycling | **2×8-min test** | FTP = 90% of the average of the two | easier pacing; fits shorter climbs |
| Cycling / running | **30-min solo TT** | LTHR = average HR of the last 20 min | Friel; gives HR zones |
| Running | **30-min TT** (default) | threshold pace = average pace | Friel |
| Running | **Recent race** (no test) | threshold pace from a race 5–21 km, via Riegel | estimate; mark it as such |

Data-based estimates (e.g. intervals.icu eFTP) can be reported, but say they
are estimates and prefer a test when it matters.

## 2. Schedule it

- Best placed at the end of a recovery week or the start of a new block, so
  the athlete is fresh and the new zones drive the next block.
- Typical interval: every 6–8 weeks in base/build, or when `training-review`
  flags a mismatch. Not in a taper or within 10 days of an A or B race.
- Outdoors: pick a suitable segment from `terrain` (`local-scouting`), e.g.
  a climb taking at least 20' for the 20-min test.
- Add the test as a session via `cycling-session` / `workout-export`.

## 3. Interpret

1. Run the script for the protocol used, e.g.
   `python3 scripts/thresholds.py 20min --avg 310`.
2. Sanity-check against recent training: a change of more than ~8% from the
   working threshold, or a test done while ill/tired, is worth questioning
   before adopting it.
3. Recompute zones (`cycling-zones` for cycling).
4. Progressions: keep the ladder steps; targets in % FTP scale automatically.

## Output

- The result with method and date, and the change vs the previous value.
- New zones table.
- Updated `sports.<sport>.metrics` (tested value + date) and
  `working_threshold` in `athlete.yaml`, with `reason: test <date>`. Cycling:
  if the athlete keeps a separate indoor FTP, an indoor test updates the
  indoor fields (`indoor_ftp_w`, `cycling_indoor_ftp_w`) and an outdoor test
  the outdoor ones; otherwise the test sets the single FTP. Ask where the test
  was done if it isn't clear.
- Reminder to update FTP in Zwift / Garmin / trainer apps
  (`workout-export` files use % FTP).

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).
