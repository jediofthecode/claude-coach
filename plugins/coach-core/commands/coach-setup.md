---
description: Set up coaching — workspace, athlete profile, season, local terrain and thresholds
argument-hint: "[anything to start with, e.g. your A race]"
---

Set up this athlete for coaching with claude-coach. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. Run `path`. Tell the athlete where their coaching data will live. If
   `CLAUDE_COACH_HOME` isn't set, mention once that pointing it at a synced
   folder keeps the data on all their devices, then continue.
2. Run `init`, then `status`. If a profile already exists, this is not a fresh
   setup: summarise it and ask what they want to change instead.
3. Follow `athlete-intake` (it shows the `coaching-safety` disclaimer and
   asks about doctor clearance first). Save the profile with `write-profile`.
   If the intervals.icu tools are available, `sync_activities` for the last
   8 weeks so the first review has history.
4. Follow `season-goals` for their events and save again.
5. If they train outdoors, follow `local-scouting` and save again.
6. If thresholds are missing or stale, suggest `fitness-assessment`.
7. Finish with what's next. With the intervals.icu tools available: "Each
   week, run `/coach-week`; I'll pull your data from intervals.icu." Without
   them: "Each week, drop your intervals.icu export in `data/` and run
   `/coach-week`", and mention once that setting an intervals.icu API key
   (`intervals-icu` skill, Setup) lets the coach sync data and fill the
   calendar.
8. With the intervals.icu tools available, offer the weekly scheduled run
   once: every Sunday 19:00 the coach syncs and reviews the week, drafts the
   next one and notifies them; nothing reaches their calendar until they
   approve it in `/coach-week`. It runs while the Claude desktop app is
   open (a missed run happens at next launch). Only if they say yes, and the
   desktop app's scheduled-task tools are available, create a local task
   (cron `0 19 * * 0`, prompt `Run /coach-core:coach-sunday. This is
   unattended: ask nothing and never change the intervals.icu calendar.`);
   otherwise point them to README → "Weekly scheduled run". If
   `CLAUDE_COACH_HOME` is set only in their shell profile, tell them the
   scheduled run won't see it and to add it under `"env"` in
   `~/.claude/settings.json`.

Starting context from the athlete: $ARGUMENTS
