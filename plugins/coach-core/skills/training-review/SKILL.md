---
name: training-review
description: Review the athlete's recent training data (intervals.icu, CSV export, .FIT files) against what was planned, assess fatigue and form, and update working thresholds. Use weekly before planning the next week, or when the athlete shares training data.
---

# training-review

## Purpose
The data assessment step of the weekly loop. Its output feeds `weekly-plan`.

## With a coach workspace

When `coach-workspace` is available: the reviewed week's plan is the latest
revision in `plans/` (compare against its `Sessions` block), adjustments are
in `adjustments/`, sessions already reviewed one by one (`session-review`)
are in `sessions/`, and activities come from the activity store
(`coach-workspace`: import new exports from `data/`, then `csv --since` for
the window to analyse). Save the review as a new entry in `reviews/`.

## Data inputs (support several; use whichever the athlete has)
0. **intervals.icu tools** (`intervals-icu`, Claude Code plugin) — preferred
   when available: `sync_activities` and `sync_wellness` into the
   workspace, `athlete_settings` for the platform check.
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
3. **.fit files** — imported into the activity store (`coach-workspace`,
   `import-fit`).
4. **Pasted summary or screenshots** — last resort; ask for the key numbers.

## Analysis: the training-analyst

**Claude Code with the plugin**: after syncing/importing, delegate the
number-crunching to the coach's `training-analyst` agent
(`coach-core:training-analyst`): give it the week, the review date and the
check-in. It works read-only through the `coach-data` tools and returns an
evidence brief. The brief is the coach's working material, not something
to show the athlete: use it for the steps below and speak to the athlete in
your own words as their coach.

**Without the agent** (Claude.ai, or no plugin), compute the same yourself:
- `scripts/intervals_csv.py` on the window (block, spikes, running ramp);
- `scripts/compliance.py --plan <plan.md> --activities <week.json>`, with
  the week's activities from `activity_store.py list --since <Mon> --until <Sun> --format json`;
- `scripts/wellness_trends.py <wellness.json> --until <Sun>`, with
  `wellness_store.py list --since <70 days back>` (only when wellness is
  stored; otherwise use what the athlete reports).

## Steps (outline)
1. Load the plan for the reviewed week (if available), any `plan-adjust` notes (illness, lost time), and the actual sessions. Missed load explained by those notes is not a recovery signal.
2. Compliance: planned vs done (sessions, duration, time in zone, load).
3. Block check: report the block position and any `running_spikes` (a breach of the running hard limit is always reported, with the injury-risk reason); if `recovery_due` is true, tell `weekly-plan` the next week should be a recovery week. Report any `load_spikes`.
4. Fatigue/form: load trend, fitness/fatigue/form if provided, wellness trends (HRV and resting HR against the athlete's own baseline, sleep), subjective notes (RPE, sleep, soreness). Trends are context for load, never a diagnosis; any flag pointing at illness or symptoms goes to `coaching-safety` and a question to the athlete.
5. Platform check: compare the FTP column of the export (or `athlete_settings`) with `working_threshold`, indoor FTP included; if they differ, say how it skews IF and load.
6. Threshold check: evidence the working FTP / threshold pace is too high or low (hard efforts, HR drift, failed reps). Recommend `fitness-assessment` only when evidence is weak or stale.
7. Write a short verdict: what went well, what to change next week.

## Progressions

For each key session done, update `progressions.<sport>.<family>`:
`completed` (last rep held about the same power as the first, ~3%) → the next
session uses the next step; `repeated` → same step; `failed` (couldn't finish
or power dropped) → same step, and drop one step after a second failure.
A session note in `sessions/` for that day already has the answer
(`ready to progress` = completed, `repeat this step` = repeated, a rep not
done or cut short = failed) and the athlete's RPE: use it. For a key
session without a note, run `session-review`'s `session_review.py` when the
recording's streams are available. Otherwise ask for first- and last-rep power.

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
- Updated `working_threshold` values in `athlete.yaml` if changed, with
  reason, saved as in "Saving the profile" below.
- Handoff notes for `weekly-plan`.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).

## Open questions
- Which load metric to standardise on (TSS-like load from intervals.icu vs computed)?
