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
     they use intervals.icu. If yes, offer to connect it now with the
     `intervals-icu` skill's **Guided key setup** (two minutes and a
     restart), or to carry on now with a CSV export and connect later. If
     they have an export or `.fit` files, import them from `data/` (or
     attached) as in `coach-workspace`. No data at all is fine: intake asks
     instead.
3. **Sport plugins.** The coach needs `coach-cycling` to plan rides and
   `coach-running` to plan runs. Take their sports from the synced
   activities (rides, runs) or ask "Do you ride, run, or both?". A sport
   plugin is there when its skills are (`cycling-zones`, `running-zones`);
   if unsure, `claude plugin list --json`. For each one missing, offer to
   install it: "To plan your rides I need the cycling module — install it
   now?" Only on their yes, run `claude plugin install
   coach-cycling@claude-coach` (or `coach-running@claude-coach`) yourself;
   if that command isn't available, give them `/plugin install
   coach-cycling@claude-coach` to type. A new plugin loads after a restart:
   if the key setup also needs one, do both before restarting. Ask whether
   to restart now (then come back to this conversation and say "done";
   setup carries on) or carry on and restart before the first week (step
   6). Never install a plugin they didn't say yes to.
4. Follow `athlete-intake` (it shows the `coaching-safety` disclaimer and
   asks about doctor clearance first, then its fast start confirms what the
   data shows). Save the profile with `write-profile`.
5. Follow `season-goals` for their goal, which may be an event, a target
   such as FTP, or just staying fit (races found on the calendar come
   pre-filled as suggestions) and save again.
6. Offer the first week now. If a sport plugin installed in step 3 hasn't
   loaded yet (no restart since), the profile and season are saved: ask
   them to restart and run `/coach`, which plans the first week. If yes, continue exactly as `/coach-week` from
   its step 2, with the check-in from this conversation; with no earlier
   plan the review is a short baseline of the recent weeks. If not: "Run
   `/coach-week` when you're ready to plan."
7. Offer the follow-ups once, as a short list, none required for the first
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
     and the desktop app's scheduled-task tools are available:
     0. If `CLAUDE_COACH_HOME` is set only in their shell profile, the
        scheduled run won't see it: fix that first (under `"env"` in
        `~/.claude/settings.json`, on their yes), or the run uses another
        folder.
     1. Create a local task (cron `0 19 * * 0`, prompt `Run
        /coach-core:coach-sunday. This is unattended: ask nothing and never
        change the intervals.icu calendar.`).
     2. Do its first run now (`run_scheduled_task`), so they see it work
        and grant its permissions once while they're here. Say that it
        opens as its own session (link it), takes a few minutes, and will
        ask to use the coach's tools: choose **Always allow** for
        - running the coach's scripts (`python3 …` in Bash),
        - the coach-data tools (all read-only),
        - the intervals.icu tools `athlete_settings`, `sync_activities`,
          `sync_wellness`, `wellness` and `calendar` (reading only),
        - the `training-analyst` agent and notifications.
        Never always-allow `push_week` or `remove_coach_workouts`: the
        Sunday run never calls them, and calendar changes should keep
        asking. A first run with this week's review already done may only
        draft or say there's nothing to do; that's fine.
     3. When it finishes, check the result (`list_task_runs` or the run's
        session): a draft in `drafts/` or "nothing to do" means it works;
        a run stopped on a permission prompt means a tool wasn't allowed:
        name it.
     Without the scheduled-task tools, point them to "Weekly scheduled run"
     in https://github.com/jediofthecode/claude-coach/blob/main/docs/claude-code.md.
8. Run `coach_doctor.py` (in `coach-workspace/scripts/`) quietly and
   mention only what it says to fix or warns about, e.g. a key or
   `CLAUDE_COACH_HOME` exported only in `~/.zshrc`.
9. Finish with the rhythm in one line: "From now on, just run `/coach`: I'll
   work out whether it's time to check in, adjust or plan" (with
   intervals.icu: "I'll pull your data"; without: "drop your export in
   `data/` first").

Starting context from the athlete: $ARGUMENTS
