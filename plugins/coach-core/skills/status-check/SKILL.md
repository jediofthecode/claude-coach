---
name: status-check
description: Give the athlete an overview of where they stand: season phase and block week, countdown to events, fitness and load trends, progress toward targets, what the coach has learned about them, and open flags. Use when the athlete asks "where am I?", for a status or performance check, or a progress overview.
---

# status-check

A read-only overview. It changes nothing in the plan or profile; it reports
and points to the skill that should act on each finding.


With a coach workspace (`coach-workspace`), read the profile, plans, reviews
and adjustments from it and activities from its activity store, which can
cover the whole season (see `/coach-status`).

## 1. Gather

- `athlete.yaml` (required): `season`, `working_threshold`, `adaptation`,
  `goal`, `gaps`, sport metrics and test dates.
- Training data if available, over a longer window than the weekly review
  (8–12 weeks). For an intervals.icu CSV, use `scripts/intervals_csv.py` with `--weeks 12 --block-pattern <adaptation.block_pattern> --format json`.
  Use its `kind` per week, `block` and `load_spikes` fields rather than
  judging recovery weeks by eye.
- Notes from recent `training-review` and `plan-adjust` in this conversation
  (illness, missed weeks), so dips are explained.

If there's no profile, say a status check needs one and suggest
`athlete-intake`. If there's no data, do the calendar and profile parts and
say which parts need data.

## 2. Work out

**Where they are**
- Today's phase and week in block (e.g. "Base, load week 2 of 3"). With data, take the block position from the script's `block` field; without data, from `season`.
- Countdown: weeks and days to the next A race and the next B race; phases
  left before the next A race.
- Season progress: how far through the season (weeks done / total).

**How training is going** (with data)
- Weekly load and hours for each week in the window, and the trend
  (building, steady, dropping). Compare recovery weeks to load weeks: are
  recovery weeks actually lighter?
- Consistency: weeks that hit the plan vs weeks affected by life (from
  `plan-adjust` notes).
- Distribution: share of time easy vs hard, if the data allows.

**Fitness and targets**
- Working threshold vs last test, with dates; trend over the season.
- Progress toward each phase target (e.g. FTP goal, W/kg, long-ride duration)
  as current / target, and whether it's on track for the date.

**What the coach has learned**
- Each `adaptation` setting with its source (default / data / athlete) and the
  latest evidence, in one line each.

**Flags** (only those that apply)
- Threshold test older than 8 weeks, or platform FTP ≠ working threshold.
- Load spikes (`load_spikes`: a load week >10% above the previous load week).
- Recovery week due (`block.recovery_due`) while the current plan is a load week.
- Calendar issues: event clashes, a constraint inside a peak or taper.
- Missing profile data (`gaps`).
- Health gate not cleared.

## Output

1. **Headline**: one or two sentences, e.g. "Base phase, load week 2 of 3.
   27 weeks to L'Ardéchoise. Load building steadily; threshold due a retest."
2. **Season at a glance**: table of phases with dates and a ▶ marker on the
   current one; events listed with countdowns.
3. **Training trend**: weekly table (week, load, hours, notes) for the window.
4. **Fitness & targets**: table (metric, current, target, by, on track?).
5. **Coach's learnings**: the adaptation settings, one line each.
6. **Flags & next steps**: each flag with the skill that handles it
   (`fitness-assessment`, `season-goals`, `weekly-plan`, `athlete-intake`).
7. If any health topic came up, the full disclaimer from `coaching-safety`;
   otherwise its one-line version.

Keep it scannable: tables and short lines, no plan prescriptions.

## Season page

After the check, render the season as a page the athlete can open on any
device (`scripts/season_page.py`): today's phase and week, a timeline of the
phases with events, constraints and today, weekly load and hours, countdowns,
targets and flags.

```
python3 scripts/intervals_csv.py <activities.csv> --weeks 12 --block-pattern <pattern> \
  --format json > <weeks.json>
python3 scripts/season_page.py --season <season.json> --weeks <weeks.json> --out <pages/season.html>
```

- `--season`: a JSON object (write it to a temporary file) with the
  profile's `season.events`, `season.phases` and `goal` as they are, plus what this
  check worked out: `headline` (the Output headline), `targets` (the
  Fitness & targets rows as `metric`, `current`, `target`, `by`,
  `on_track`) and `flags` (one short line each). Leave a key out rather
  than guess.
- `--weeks`: the same `intervals_csv.py` JSON as step 1 (12 weeks, or the
  season so far for a longer view); leave out when there's no data.
- With a coach workspace, write to `pages/season.html` in it (re-rendering
  overwrites it) and **link it** so the athlete can open it with one click:
  a markdown link to its absolute path as a `file://` URL, spaces and other
  special characters percent-encoded, e.g.
  `[Open your season](file:///Users/pat/Library/Mobile%20Documents/com~apple~CloudDocs/claude-coach/pages/season.html)`.
  Show the link, not only the path; in Claude Code, also offer to open it in
  their browser (`open` on macOS, `xdg-open` on Linux, `start` on Windows).
  Without a workspace (Claude.ai), write it to a file and
  give it to the athlete as a downloadable or viewable file.
- Self-contained: nothing is loaded from or sent to anywhere. Never publish
  it to a hosted or shared page unless the athlete asks: it holds their
  training and health-related data.
- The chat still gets the summary above; the page is for looking at later.
