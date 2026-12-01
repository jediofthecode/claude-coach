---
name: plan-adjust
description: Adjust the current training week when life gets in the way: illness, less time, a missed session, fatigue, bad weather, or unexpected free time. Use mid-week when the athlete says today or the rest of the week can't go as planned.
---

# plan-adjust

Life-proofs the week. The goal is not to save the plan but to get the most
useful training out of what the athlete can actually do now, without trying
to make up lost load.


With a coach workspace (`coach-workspace`), the current week is the latest
plan revision; save the adjustment and a new plan revision as in the
`/coach-adjust` command.

## 1. Get the current week

Use the week plan from this conversation if there is one. Otherwise ask the
athlete to paste the week's table (or describe what's left). Note which days
are already done.

## 2. Ask what changed — briefly

One message, only what's missing:
- **What happened**: sick, short on time, missed a session, tired, weather,
  travel, or extra time.
- **What's possible today**: minutes, indoor/outdoor, energy 1–5.
- **Any change to the rest of the week's availability.**

## 3. Apply the rules for the situation

**Illness, pain or symptoms**: apply `coaching-safety` sections 4–5 (illness
rules, red flags) and show its disclaimer. Then re-plan with what's allowed.

**Less time today**: keep the key part of the session and cut warm-up/
cool-down and Z2 filler first. Under ~30 min, swap to a short version with
the same purpose or move the session.

**Missed session**: if it was a key session, move it to a later day only if
there is a full easy day between it and the next hard session; otherwise
drop it. Supporting/optional sessions are simply dropped. Never stack two
sessions in one day to catch up.

**Tired / bad legs** (feeling 1–2, or HR not responding): swap today's hard
session for Z2 or rest, and re-check tomorrow. Two bad days in a row: make
the remaining week easier and flag it for `training-review`.

**Indoor ↔ outdoor (weather, mood, group ride)**: the athlete picks on the
day; it's the same training effect either way, so nothing else in the week
changes and no new plan revision is needed. If the session rides outdoors
as written, just give the outdoor targets (outdoor FTP). If it has an
outdoor alternative, confirm its targets, log a one-line adjustment ("Sat:
outdoor alternative"), and if the week is on the intervals.icu calendar
swap that day's workout right away, without asking again (the athlete's
request is the approval; how: `intervals-icu`, "Swap on the day"). A
session with no alternative and no fitting terrain stays indoors (or, if
they can't ride indoors, re-plan the day with the rules above).
A ride longer than `availability.indoor_max_minutes` going indoors rides
its capped indoor version (`weekly-plan` section 5); if the plan has none,
write one by the same rules (with a new cap if the athlete gives one).

**Extra time**: extend Z2, not intensity. Don't add a hard session.

## 4. Re-plan the rest of the week

- Keep the week's purpose (phase and block week). Protect the remaining key
  sessions first; drop optional ones first.
- No two hard days in a row; respect the new availability.
- Total load may end up lower than planned. That's fine; say so.

## Output

1. One or two lines: what changed and the decision (e.g. "Wednesday's
   threshold session moves to Friday; Thursday becomes easy").
2. The **remaining days only**, in the same table as `weekly-plan`
   (Day | Indoor workout (+ file) | Outdoor workout | Coach notes), with
   changed rows marked ✏️ and the reason in Coach notes.
3. New workout files only for sessions that changed, sent after the table.
   If the week is on the intervals.icu calendar, offer to update it; on yes,
   `push_week` the revised week (`intervals-icu`). An indoor ↔ outdoor swap
   is the exception: update the calendar straight away.
4. A one-line note for the next `training-review` (e.g. "ill Wed–Thu, 2 days
   off"), so missed load isn't read as poor recovery.
5. The one-line disclaimer from `coaching-safety`.
