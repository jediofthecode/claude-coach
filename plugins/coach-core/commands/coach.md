---
description: Talk to your coach — it works out what's needed (setup, weekly check-in, adjust, status)
argument-hint: "[optional: how you feel, your week, what happened, or a question]"
---

The one entry point to the coach. Work out what the athlete needs now and do
it, by following the matching command file in
`${CLAUDE_PLUGIN_ROOT}/commands/` (read it, then follow it with the
athlete's words as its `$ARGUMENTS`). The coaching rules live in those
commands and their skills; this one only chooses. Say in one line what you're
doing ("Checking in on next week…"), then do it; don't ask which mode they
want. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. Run `status`.
   - No workspace or no profile: welcome them and follow `coach-setup.md`.
   - Sync conflicts: stop, name the conflicting files and the fix (keep the
     right version as `athlete.yaml`, delete the copies).
2. **The athlete said something** (below): act on what it's about.
   - Something changed this week (ill, injured, tired, short on time, missed
     or moved a session, weather, "riding outside today"): `coach-adjust.md`.
     Illness, pain or other symptoms go to `coaching-safety` first, as that
     command says.
   - How a session went ("how did today go?", "review my ride", "just
     finished the intervals"): `coach-session.md`.
   - Availability or how they feel for the week to plan, or asking for a
     plan or review: `coach-week.md`.
   - "Where am I?", progress, fitness, countdown questions, "show my
     season": `coach-status.md` (it also renders the season page).
   - Something not working (sync, intervals.icu, calendar, files):
     `coach-doctor.md`.
   - Anything else about their training (a session, zones, a race, a new
     event): answer as their coach from the profile and the relevant skill;
     if it changes the profile or the season, follow `athlete-intake` or
     `season-goals` and save.
   If it's genuinely unclear which, ask one short question.
3. **Nothing said**: decide from `weekly-run` (`--date` today).
   - `plan` is null (the week starting `plan_week_starts` has no agreed
     plan), or a `draft` is waiting for it: `coach-week.md`. With a draft,
     open with "Your week is drafted" and ask for the check-in (days
     available, feeling 1–5).
   - Otherwise the week is planned. Sync first if the intervals.icu tools
     are available, so done sessions show. From the latest revision of this
     week's plan, show **today's session** (indoor and outdoor, or rest)
     and what's left this week, one line per day, and re-render the week
     page (`weekly-plan`, "Week page") with the latest activities. If
     today's (or yesterday's) planned session is done and has no note in
     `sessions/`, offer to review it (`coach-session.md`). Then ask how it's going:
     anything that changes the week goes to `coach-adjust.md`. On Friday to
     Sunday, if next week (`week --next`) has no plan or draft, offer to
     plan it now (`coach-week.md`).
4. If a tool or sync fails along the way, finish what you can and suggest
   `/coach-doctor`.
5. The shortcuts still work: mention once, at most, that `/coach-week`,
   `/coach-session`, `/coach-adjust`, `/coach-status` and `/coach-doctor` go straight there.

What the athlete said: $ARGUMENTS
