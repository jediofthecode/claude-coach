---
description: Weekly coaching — review last week's training and plan next week
argument-hint: "[availability and how you feel, e.g. 'Tue/Wed 1h30, Fri 3h, feeling 3/5']"
---

Run the weekly coaching loop. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. `status`. Stop and ask if there are sync conflicts or no profile (then
   suggest `/coach-setup`). `read-profile` and keep the fingerprint.
   `weekly-run` tells you the week to review, the week to plan and whether
   the scheduled run (`/coach-sunday`) already saved a review or a draft.
2. Gather what the review needs: the latest plan (`latest plans`) and this
   week's adjustments. If the intervals.icu tools are available, follow
   `intervals-icu`: `sync_activities` since the last stored activity and
   `sync_wellness`. Also import any new export in `data/` (or one
   the athlete attaches) with `activity_store.py import-csv` (CSV) or
   `import-fit` with the profile's FTPs (`.fit`, as in `coach-workspace`).
   If nothing new arrived since last week and there's
   no intervals.icu connection, ask for an export covering the days since
   then; if they can't provide one, say the week will be planned without
   data.
3. Follow `training-review` for the week just finished (the ISO week of the
   most recent Sunday): hand the number-crunching to the
   `coach-core:training-analyst` agent (week, today's date, the check-in
   below) and review from its brief. Save the review with
   `new-entry reviews --week <that week>`. If the scheduled run already
   saved one, start from it instead of redoing the analysis (sync first so
   late uploads count): save a new revision only if the check-in or new data
   changes it, and apply its **Proposed profile changes** in step 6.
4. Check-in: use what the athlete wrote below; ask only for what's missing
   (availability per day, feeling 1–5, anything coming up).
5. Follow `weekly-plan` for the week to plan: `plan_week` from
   `weekly-run`; if that week already has an agreed plan (run late in the
   week to plan ahead), the week after it (`week --next`), and if it's
   unclear which week they mean, ask. Use the review, the check-in and the
   profile. If there's a draft for that week, start from it and tell the
   athlete what the check-in changed. Export the workout files with
   `workout-export` into `workouts/<week>/`. Save the plan with
   `new-entry plans --week <week>` in the format in the
   `coach-workspace` skill's `references/entry-formats.md`.
6. If the review changed the profile (progressions, working threshold,
   adaptation notes), save it with `write-profile --expect <fingerprint>`.
7. Render the week page (`weekly-plan`, "Week page") to
   `pages/<week>.html`. Show the summary, the four-column table, the file
   paths and a clickable link to the page, and ask the athlete to approve the week or say what
   to change. End with the one-line disclaimer.
8. Once they approve (after any changes, saved as a new plan revision), and
   the intervals.icu tools are available, `push_week` that week as in
   `intervals-icu` without asking again (one event per session, an outdoor
   alternative in its notes), and say what was pushed. Remind them once that
   they choose indoor or outdoor on the day with the same training effect:
   for a session with an alternative, "riding outside today" via
   `/coach-adjust` swaps the calendar.

Athlete's check-in: $ARGUMENTS
