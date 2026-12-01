---
description: Set up coaching — connect your data, confirm your profile, get your first week
argument-hint: "[anything to start with, e.g. your A race]"
---

Set up this athlete for coaching with claude-coach. Aim for a first week the
same day: read what the data already says, ask only what it can't. Workspace
commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. Run `path`, `init`, then `status`. Tell the athlete in one line where
   their coaching data lives (if `CLAUDE_COACH_HOME` isn't set, add once that
   a synced folder keeps it on all their devices). If a profile already
   exists, this is not a fresh setup: summarise it and ask what they want to
   change instead.
2. **Connect data first.** If the intervals.icu tools are available, call
   `athlete_settings`:
   - It works: say intervals.icu is connected, then `sync_activities` for
     the last 8 weeks and `sync_wellness`, so intake and the first review
     have history.
   - Key missing or refused, or no intervals.icu tools: ask once whether
     they use intervals.icu. If yes, give the `intervals-icu` skill's Setup
     steps (create the key, `/plugin configure coach-core`, restart) and
     offer to carry on now with a CSV export instead. If they have an export
     or `.fit` files, import them from `data/` (or attached) as in
     `coach-workspace`. No data at all is fine: intake asks instead.
3. Follow `athlete-intake` (it shows the `coaching-safety` disclaimer and
   asks about doctor clearance first, then its fast start confirms what the
   data shows). Save the profile with `write-profile`.
4. Follow `season-goals` for their events (races found on the calendar
   come pre-filled) and save again.
5. Offer the first week now. If yes, continue exactly as `/coach-week` from
   its step 2, with the check-in from this conversation; with no earlier
   plan the review is a short baseline of the recent weeks. If not: "Run
   `/coach-week` when you're ready to plan."
6. Offer the follow-ups once, as a short list, none required for the first
   week:
   - their local climbs and flats (`local-scouting`), so outdoor sessions
     fit their roads; ask only if they ride or run outdoors;
   - a test for any threshold still missing or older than 8 weeks
     (`fitness-assessment`);
   - with intervals.icu connected and none set up yet, the weekly scheduled
     run: every Sunday 19:00 the coach syncs and reviews the week, drafts
     the next one and notifies them; nothing reaches their calendar until
     they approve it in `/coach-week`. It runs while the Claude desktop app
     is open (a missed run happens at next launch). Only if they say yes,
     and the desktop app's scheduled-task tools are available, create a
     local task (cron `0 19 * * 0`, prompt `Run /coach-core:coach-sunday.
     This is unattended: ask nothing and never change the intervals.icu
     calendar.`) and tell them to use **Run now** once and always allow the
     coach's tools; otherwise point them to "Weekly scheduled run" in
     https://github.com/jediofthecode/claude-coach/blob/main/docs/claude-code.md.
     If `CLAUDE_COACH_HOME` is set only in their shell profile, tell them
     the scheduled run won't see it and to add it under `"env"` in
     `~/.claude/settings.json`.
7. Run `coach_doctor.py` (in `coach-workspace/scripts/`) quietly and
   mention only what it says to fix or warns about, e.g. a key or
   `CLAUDE_COACH_HOME` exported only in `~/.zshrc`.
8. Finish with the rhythm in one line: "From now on, just run `/coach`: I'll
   work out whether it's time to check in, adjust or plan" (with
   intervals.icu: "I'll pull your data"; without: "drop your export in
   `data/` first").

Starting context from the athlete: $ARGUMENTS
