---
description: Unattended weekly run (scheduled) — sync the week, review it, draft next week for the athlete to confirm
---

The scheduled weekly run of the coach. **Unattended: nobody is there to
answer.** Never ask a question or wait for one; when something blocks a step,
skip what depends on it, say why at the end, and notify. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

Hard limits for this run:
- **Never** call `push_week` or `remove_coach_workouts`, and never change the
  intervals.icu calendar: the calendar is only written after the athlete
  approves the week in `/coach-week`.
- Don't write `athlete.yaml`, don't export workout files and don't save to
  `plans/`. The only things saved are synced data, the review and a draft in
  `drafts/`.

1. `status`. Stop (notify with the reason) if there's no workspace, no
   profile or there are sync conflicts. Then `read-profile` and `weekly-run`
   (JSON: `review_week`, `plan_week`, what's already done). If both
   `do_review` and `do_draft` are false, there is nothing to do: end with one
   line saying so, without notifying.
2. Data: if the intervals.icu tools are available, follow `intervals-icu`:
   `sync_activities` since the last stored activity and `sync_wellness`.
   Import any new export in `data/` (`activity_store.py import-csv` or
   `import-fit` with the profile's FTPs, as in `coach-workspace`). If a sync
   fails, carry on with what's stored and note it.
3. Review (only if `do_review`): follow `training-review` for `review_week`.
   Hand the number-crunching to the `coach-core:training-analyst` agent
   (week, today's date, "no check-in yet: scheduled run") and review from
   its brief. Profile changes the review would make (progressions, working
   threshold, adaptation notes) go in the review under **Proposed profile
   changes** for `/coach-week` to apply. Save with
   `new-entry reviews --week <review_week>`. If `do_review` is false, read
   that week's saved review instead.
4. Draft (only if `do_draft`): follow `weekly-plan` for `plan_week` with the
   profile's default `availability` and the review, as if the athlete had
   checked in with "no changes". If `plan_week_started` is true (late run),
   plan only from today to Sunday and say so. Indoor and outdoor as in an
   agreed plan (an outdoor alternative only where a session needs one);
   list sessions without workout files. Save in the draft format of `coach-workspace`'s
   `references/entry-formats.md` with `new-entry drafts --week <plan_week>`.
   Follow `coaching-safety` exactly as for an agreed plan. Render the
   draft's week page (`weekly-plan`, "Week page"); it shows as a draft.
5. Notify the athlete (PushNotification when available), one line under 200
   characters, as their coach: the headline of the review and
   "Next week is drafted — run /coach-week to confirm." If the run stopped,
   say what's needed instead (e.g. "Weekly review couldn't run: sync conflict
   in your profile — open /coach-week.").
6. End with a short message to the athlete (it's what they see if they open
   this run): the week in two or three sentences, the draft's shape (one
   line per day), what was skipped and why, and the one-line disclaimer.
   Ask them to run `/coach-week` with their availability and how they feel.
