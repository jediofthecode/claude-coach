---
name: intervals-icu
description: Sync activities, wellness and platform settings from intervals.icu and push approved weeks of workouts to its calendar. Use when the intervals.icu tools are available (Claude Code plugin).
---

# intervals-icu

The plugin's MCP server (`scripts/icu_mcp.py`, started from the plugin's
`.mcp.json`) connects the coach to the athlete's intervals.icu account. Its
tools appear as `athlete_settings`, `sync_activities`, `sync_wellness`,
`wellness`, `calendar`, `push_week` and `remove_coach_workouts`.

**Not available** (Claude.ai, or no API key): fall back to the intervals.icu
CSV export and `.fit` files (`coach-workspace`), and skip calendar pushes:
the athlete imports the exported workout files themselves.

## Setup (once, by the athlete)

1. intervals.icu → Settings → Developer Settings → create an API key.
2. Enter it as the plugin's **intervals.icu API key** setting: Claude Code
   asks when the plugin is enabled, or later with
   `/plugin configure coach-core`. It is stored in the system's secure
   credential store, not in a file. Restart Claude Code afterwards.
   (Fallback, e.g. for development: an `INTERVALS_ICU_API_KEY` environment
   variable. The Claude desktop app and scheduled tasks don't read shell
   profiles such as `~/.zshrc`, so a key exported only there isn't seen.)
3. The key never goes in `athlete.yaml`, the workspace, a chat message or a
   file. Never print, store or repeat it. If the athlete pastes it in chat,
   tell them to revoke it in intervals.icu and enter a new one in step 2.

If a tool says the key is missing or refused, give step 2; don't retry.

**Guided key setup** (Claude Code; from `/coach-setup` or `/coach-doctor`).
Walk the athlete through it one step at a time, waiting for "done" after
each; never ask them to paste the key in chat, and never run a command that
would carry the key yourself:

1. Open intervals.icu → Settings (the cog, bottom left) → **Developer
   Settings** → API key → *Generate* (or copy the existing one).
2. Enter it in the plugin's settings. If the app shows plugin settings for
   coach-core, paste it there. Otherwise open a terminal, run `claude`,
   type `/plugin configure coach-core`, paste the key into **intervals.icu
   API key** (leave the athlete ID empty), save, then `/exit`.
3. Restart Claude (quit the desktop app fully and reopen it, or start a new
   `claude`), come back to this conversation and say "done".
4. Re-check: call `athlete_settings` (or run `/coach-doctor`). Connected:
   carry on. Still missing: the key was saved for another plugin or the
   app wasn't fully restarted; refused: the key was mistyped or revoked,
   make a new one. A key also exported in `~/.zshrc` can be removed now.

**Strava-sourced activities**: intervals.icu doesn't share activities it got
from Strava over its API. If `sync_activities` reports `skipped_from_strava`,
tell the athlete once: connect their devices (Garmin, Zwift, Wahoo, ...)
directly in intervals.icu, or keep using the CSV export / `.fit` files.
Wellness, settings and the calendar work either way.

## Reading

- **Before a review or status check**: `sync_activities` from the day after
  the last stored activity (or 8 weeks back on first use) to today, then
  analyse from the activity store as usual (`activity_store.py csv --since`).
  It writes the same records as the CSV import, so mixing both is safe.
- **Platform settings**: `athlete_settings` at intake, after a
  `fitness-assessment`, and in each weekly review. Compare FTP, indoor FTP,
  LTHR, max HR and threshold pace with `athlete.yaml` ("Which cycling FTP" in
  `athlete-intake/references/profile-schema.md`). If they differ, say how it
  skews IF and load (`training-review`), and tell the athlete which value to
  change in intervals.icu. Never change the profile from platform values
  without the athlete's agreement.
- **Wellness**: `sync_wellness` before each review stores daily wellness in
  the workspace (`wellness/`), so trends can be computed against a 60-day
  baseline (`training-review`); `wellness` returns days without storing
  them. Use trends (resting HR up, HRV down, poor sleep over several days) as
  context for the week's load, never as a diagnosis. Illness, pain or other
  symptoms go to `coaching-safety`. Don't comment on weight unless the
  athlete asks.
- **Calendar**: `calendar` to see races, notes and planned workouts the
  athlete added themselves before planning a week; respect them.

## Writing to the calendar

- **Push only an approved week.** After the athlete approves the week's shape
  (`weekly-plan`, `/coach-week`), export the workout files
  (`workout-export`) and `push_week` that week without asking again. Any
  other week, or a change after approval, needs the athlete's yes first.
- One entry per session with its file, date, `type` (`VirtualRide` for
  indoor rides, `Ride`, `Run`, ...), `indoor`, a short `description` from the
  coach notes, `minutes` and planned `load`. intervals.icu recomputes
  duration and load from the file; the coach notes appear above its workout
  text.
- **Indoor and outdoor**: one event per cycling session (two would double
  the planned load). Push the indoor version; when the session has an
  outdoor alternative, put it in `other_version` (one or two lines: targets
  and where), so the athlete can choose on the day from the calendar. A
  session that rides outdoors as written needs no swap: the athlete just
  rides it outside.
- **Swap on the day** (outdoor alternative instead, or back indoors): the
  athlete's request is the approval, no need to ask again. `push_week` that
  week with `replace: false` and one entry: the other version's file
  (outdoor: the `_outdoor.fit`, `indoor: false`, `type: Ride`),
  `replaces` = the file now on the calendar, and `other_version` = the
  version swapped out. Garmin users have an `_outdoor.fit` for every
  session that can be ridden outside (lap-button steps), so swap to it even
  when the session rides the same both ways; the device then gets the
  outdoor file. Without an outdoor file, swap only the notes: push the
  same file again with the outdoor version as `description`.
- Re-pushing the same week updates it; `replace` (default) removes coach
  workouts no longer in the plan, e.g. after `plan-adjust`. Use
  `remove_coach_workouts` when a week is cancelled.
- The server only changes or deletes events the coach created
  (`external_id` `claude-coach:<week>:<file>`, tag `claude-coach`). Events the athlete or another app added are never
  touched; if one conflicts with the plan, tell the athlete.
- Say what was pushed or removed (names and dates) after each write.

Every prescription pushed here follows `coaching-safety`.

## Development

```
python3 -m unittest discover -s plugins/coach-core/skills/intervals-icu/tests
```

`activity_store.py`, `coach_workspace.py`, `fit_activity.py` and
`intervals_csv.py` in `scripts/` are generated copies (`build.py sync`).
API paths and fields follow the official OpenAPI spec
(https://intervals.icu/api/v1/docs); limits are 5000 requests/day and 2500
per 15 minutes per key.
