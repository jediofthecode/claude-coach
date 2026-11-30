---
description: Adjust this week's plan when life gets in the way (illness, less time, missed session, weather)
argument-hint: "[what happened, e.g. 'woke up sick' or 'only 45 minutes today']"
---

Adjust the current week. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. `status` (stop on sync conflicts), then `latest plans` for the current
   week's plan. If there's no plan for this week, say so and offer `/coach-week`.
2. Follow `plan-adjust` with what the athlete said below; ask only for
   what's missing. Illness, pain or symptoms: `coaching-safety` first.
3. Save the adjustment note with `new-entry adjustments --date <today>`, and
   the full updated week as a new plan revision with
   `new-entry plans --week <current week>` (it becomes `.r2`, `.r3`, …).
   New workout files go in `workouts/<week>.rN/`.
4. Show only the remaining days, changed rows marked ✏️, plus the one-line
   disclaimer.
5. If this week was pushed to intervals.icu, ask whether to update the
   calendar; on yes, `push_week` the revised week (`replace` removes dropped
   coach workouts), as in `intervals-icu`.

What happened: $ARGUMENTS
