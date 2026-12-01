---
description: How did today's session go? Rep-by-rep review against the plan, with feedback
argument-hint: "[optional: which day or session, and how it felt, e.g. 'yesterday's run, RPE 8']"
---

Review one completed session against its plan. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. `status` (stop on sync conflicts). The session is today's unless the
   athlete names another day or session below. The week is `week --date
   <that day>`, and its plan is the latest revision in `plans/`.
2. If the intervals.icu tools are available, `sync_activities` for that day
   so the activity is in the store.
3. Follow `session-review`: the prescribed workout JSON, the recording
   (`activity_streams`, or the `.fit` file), `session_review.py`, then the
   feedback. Ask for RPE in one line if the athlete didn't give it. Illness,
   pain or other symptoms go to `coaching-safety` first.
4. Save the review with `new-entry sessions --date <that day>`.
5. If the feedback points to changing the rest of the week, offer
   `/coach-adjust`. Don't re-plan here.

Which session, and how it felt: $ARGUMENTS
