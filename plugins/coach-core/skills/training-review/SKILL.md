---
name: training-review
description: Review the athlete's recent training data (intervals.icu, CSV export, .FIT files) against what was planned, assess fatigue and form, and update working thresholds. Use weekly before planning the next week, or when the athlete shares training data.
---

# training-review

> Status: draft — outline only. To be hashed out.

## Purpose
The data assessment step of the weekly loop. Its output feeds `weekly-plan`.

## Data inputs (support several; use whichever the athlete has)
1. **intervals.icu in a browser** — read the athlete's activity list / fitness
   page through a browser tool when one is available in the session.
2. **CSV export** — intervals.icu activities CSV (first-class). Run
   `python3 scripts/intervals_csv.py <file> --weeks 8 --block-pattern <adaptation.block_pattern>`
   for a weekly summary (add `--format json` for structured output). It tags
   each week as load / recovery / in progress, compares each load week with
   the previous load week (recovery weeks skipped), flags spikes above 10%,
   and reports the block position (`load_weeks_since_recovery`,
   `recovery_due`). Use at least 8 weeks so a recovery week is in the window.
   Pass `--running-limit <adaptation.running_ramp_limit_pct>`; it reports
   weekly running time and `running_spikes` (running time up more than the
   limit vs the previous comparable week). Format notes and the FTP
   gotcha are in `references/intervals-csv.md`.
3. **.FIT / .TCX / .GPX files** — parsed by a script in `scripts/`.
4. **Pasted summary or screenshots** — last resort; ask for the key numbers.
5. *(future)* intervals.icu API — Claude Code only; needs the athlete's API key.

## Steps (outline)
1. Load the plan for the reviewed week (if available), any `plan-adjust` notes (illness, lost time), and the actual sessions. Missed load explained by those notes is not a recovery signal.
2. Compliance: planned vs done (sessions, duration, time in zone, load).
3. Block check: report the block position and any `running_spikes` (a breach of the running hard limit is always reported, with the injury-risk reason); if `recovery_due` is true, tell `weekly-plan` the next week should be a recovery week. Report any `load_spikes`.
4. Fatigue/form: load trend, fitness/fatigue/form if provided, subjective notes (RPE, sleep, soreness).
5. Platform check: compare the FTP column of the export with `working_threshold`; if they differ, say how it skews IF and load.
6. Threshold check: evidence the working FTP / threshold pace is too high or low (hard efforts, HR drift, failed reps). Recommend `fitness-assessment` only when evidence is weak or stale.
7. Write a short verdict: what went well, what to change next week.

## Progressions

For each key session done, update `progressions.<sport>.<family>`:
`completed` (last rep held about the same power as the first, ~3%) → the next
session uses the next step; `repeated` → same step; `failed` (couldn't finish
or power dropped) → same step, and drop one step after a second failure.
Ask for first- and last-rep power if the data doesn't show it.

## Adaptation (learning how this athlete responds)

The base skills start from industry defaults; this step is how the athlete
profile gets better over time. After each review, add a dated note to
`adaptation.recovery_response.evidence` when there is a signal, e.g.:
- performance and HR at the same power rebound after a recovery week (or don't);
- quality of the last load week of a block (completed reps, RPE, HR drift);
- how fast form recovers after a B race or a big weekend;
- subjective notes (sleep, soreness, motivation) when provided.

Only change a setting (`block_pattern`, taper days, `recovery_response`)
with `source: data` when at least two blocks point the same way, and move
one step at a time (e.g. 3+1 → 4+1, or 3+1 → 2+1; B taper 4 → 3 days).
Never overwrite a setting whose `source` is `athlete`; report the
disagreement instead.

## Output
- Review summary (prose + small table).
- Updated `working_threshold` values in `athlete.yaml` if changed, with reason.
- Handoff notes for `weekly-plan`.

## Open questions
- Which load metric to standardise on (TSS-like load from intervals.icu vs computed)?
