# Workspace entry formats

## plans/<week>.md

```markdown
# Plan 2026-W49 (1–7 Dec 2026)

Phase: base · Block: load week 2 of 3 · Planned load ~560 (last load week 534)
Check-in: feeling 3/5, slept badly; Tue/Wed 1h30, Fri 3h, Sat free.
Changes: <what the review or check-in changed>

| Day | Indoor workout (+ file) | Outdoor workout | Coach notes |
|---|---|---|---|
| ... |

## Sessions
```json
[
  {"date": "2026-12-01", "sport": "cycling", "family": "sweet_spot", "step": 4,
   "priority": "key", "minutes": 90, "main_set": "3x15 @ 88-93% FTP",
   "files": ["W49_Tue_SS_3x15.zwo"],
   "outdoor": {"minutes": 100, "main_set": "4x11 @ 88-93% FTP on the long climb",
               "files": ["W49_Tue_SS_3x15_outdoor.fit"]}}
]
```
```

The `Sessions` block is what `training-review` compares against next week:
keep it accurate. A cycling session with an outdoor alternative (sessions
hard to ride outside) carries it under `outdoor`; sessions that ride
outdoors as written have none. A swap on the day doesn't change the plan,
it's logged as an adjustment.

## drafts/<week>.md

Next week as proposed by the scheduled weekly run (`/coach-sunday`), before
the athlete has checked in. Same layout as a plan, with a status line under
the title, the profile's default availability as the check-in, and no
workout files:

```markdown
# Draft plan 2026-W49 (1–7 Dec 2026)

Status: DRAFT — awaiting the athlete's check-in and approval (scheduled run 2026-11-29)
Phase: base · Block: load week 2 of 3 · Planned load ~560 (last load week 534)
Check-in: none yet; default availability from the profile.
```

A draft is never the agreed plan: compliance, reviews and the calendar read
only `plans/`. `/coach-week` starts from the draft, applies the check-in and
saves the result in `plans/` with the athlete there to approve it. Drafts stay
as they are (the record of what was proposed).

## reviews/<week>.md

The reviewed week (not the week being planned). Summary, the
`intervals_csv.py` tables, compliance (planned vs done per session),
progression results, adaptation notes, and the hand-off to `weekly-plan`.
A review written by the scheduled run has no check-in yet and lists any
profile changes under **Proposed profile changes** (applied by
`/coach-week`, never by the scheduled run).

## sessions/<date>.md

One completed session reviewed against its plan (`session-review`). A second
session the same day gets `.r2`.

```markdown
# Session 2026-12-01 (2026-W49): SS 3x15, cycling, indoor

Plan: 2026-W49 · sweet_spot step 4 · W49_Tue_SS_3x15
Verdict: done as written · progression ready
Athlete: RPE 7, legs fine

<session_review.py markdown: reps table, set line, session line, flags>

Feedback: <what the coach told the athlete, in a few lines>
```

`training-review` reads the week's session notes: progression evidence
(`progression ready` / `repeat this step`) and how the athlete felt.

## adjustments/<date>.md

```markdown
# Adjustment 2026-12-02 (2026-W49)

What happened: ill (above the neck, no fever)
Decision: Wed threshold → Fri; Thu easy
Note for review: ill Wed–Thu, 2 days easy
```

The remaining-days table goes in a revised plan (`plans/<week>.r2.md`), so
the latest plan revision is always the full current week.
