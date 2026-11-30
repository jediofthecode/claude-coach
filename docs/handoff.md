# Handoff — where claude-coach stands (2026-11-30)

Read this first in a new session, then `docs/skill-map.md` (all design
decisions, dated) and `CLAUDE.md` (authoring rules).

## What exists

- **Skills** — `coach-core` (intake, season goals, weekly review/plan,
  mid-week adjust, status check, fitness assessment, local terrain, workout
  export, safety, workspace, intervals-icu), `coach-cycling` (zones, session
  library, terrain-fitted outdoor rides), `coach-running` (Friel zones,
  road/trail library). Deterministic work is in tested scripts.
- **Commands (Claude Code)** — `/coach-setup`, `/coach-week`,
  `/coach-adjust`, `/coach-status`, and the unattended `/coach-sunday`
  (weekly scheduled run) in `plugins/coach-core/commands/`.
- **Coach workspace** — `coach-workspace/scripts/coach_workspace.py`;
  layout: profile, `plans/`, `reviews/`, `adjustments/`, `drafts/`, `workouts/`,
  `data/`, `activities/`, `wellness/`, `history/`.
- **Activity store** — `activity_store.py`: one JSON per activity, SQLite
  index in a non-synced cache. Imports intervals.icu CSV, `.fit` files
  (`fit_activity.py`; original kept beside the record; cycling load from
  the athlete's FTP via `--ftp`/`--ftp-indoor`) and the intervals.icu API.
  The same activity from two sources/devices (same sport, start ±2 min) is
  counted once, resolved at index time.
- **Wellness store** — `wellness_store.py`: one JSON per month in
  `wellness/`, filled by the `sync_wellness` tool.
- **Two MCP servers** (plugin `.mcp.json`), stdlib Python on a shared stdio
  layer (`intervals-icu/scripts/mcp_stdio.py`):
  - `intervals-icu` (`icu_mcp.py`, `icu_client.py`): athlete_settings,
    sync_activities, sync_wellness, wellness, calendar, push_week,
    remove_coach_workouts. Live-checked against a real account. Coach events
    are identified by `external_id` `claude-coach:<week>:<file>` + tag (the
    API replaces client uids); the server upserts by external_id itself and
    refuses to touch any other event. API key: sensitive plugin `userConfig`
    (OS credential store), `INTERVALS_ICU_API_KEY` env var as fallback.
  - `coach-data` (`training-review/scripts/coach_data_mcp.py`), read-only:
    workspace_overview, training_summary, compliance, wellness_trends,
    activities.
- **Analysis subagent** — `plugins/coach-core/agents/training-analyst.md`
  (Sonnet): the coach's internal analysis step, returns an evidence brief to
  the coach (never to the athlete). Read-only by construction: no
  Bash/Write/Edit, only Read/Grep/Glob, `coach-data` and the read-only
  intervals.icu tools; a test fails if a write tool is ever allowed.
  Scripts: `compliance.py` (planned vs done), `wellness_trends.py` (7-day vs
  60-day baseline, ±0.5 SD, Plews et al.).
- **Versions** — coach-core 0.7.4, coach-cycling 0.3.4, coach-running 0.1.3.
- **Build** — `build.py sync|check|zip`; shared scripts are declared in
  `shared-scripts.json` and copied as GENERATED files. Before every commit:
  `python3 build.py check`, all tests (README → Development), and
  `claude plugin validate plugins/coach-core`.

## Weekly scheduled run (built 2026-11-30, not yet scheduled)

`/coach-sunday` (unattended): `weekly-run` → sync activities + wellness →
review via `training-analyst` (saved in `reviews/`, profile changes only
proposed) → draft of next week from the profile's default availability
(`drafts/<week>.md`, no workout files) → PushNotification "run /coach-week
to confirm". Never pushes to or changes the intervals.icu calendar.
`/coach-week` reuses the saved review and starts from the draft;
`/coach-status` mentions a waiting draft. Decided with Patrick: Sunday
19:00, drafts as a separate kind, a missed run catches up at next app
launch and skips what's done. Setup guide: README → "Weekly scheduled run";
`/coach-setup` step 8 offers to create the task (only on the athlete's yes).
Patrick chose not to create the task yet: do it once the plugin is installed.

## Indoor or outdoor on the day (2026-11-30)

Every ride can be done indoors or outdoors with the same training effect;
a separate version only where one side needs it (outdoor alternative for
long blocks that traffic breaks up, indoor variant in blocks for long Z2),
checked by `workout-export/scripts/stimulus.py`. The weekly table always
has both columns. Whether an interval session needs an outdoor alternative
is decided from the athlete's own terrain (`fit_reps.py --segment ...`,
`outdoor-ride` section 0), so Patrick configures his own climbs and flats
in `/coach-setup` (local-scouting). One calendar event per session with
the alternative in its notes; "riding outside today" (`/coach-adjust`)
swaps it (`push_week` `replaces`). Rules: `weekly-plan` section 5,
`outdoor-ride` section 0, `intervals-icu` "Swap on the day". Live-checked
2026-11-30: a real week pushed with `other_version` shows the coach notes
and the outdoor alternative above the file's steps (a GET straight after
the push can still return the file's text alone; it settles within
seconds). Still to check live: the swap itself (`replaces`), and back.

## Next step

Install the plugin from the marketplace and work through "Still to verify",
then create the weekly scheduled task.

## Still to verify (needs an installed plugin or real devices)

- The plugin installed from the marketplace: Claude Code asking for the
  intervals.icu key (`userConfig`) and passing `${user_config...}`; commands
  using `${CLAUDE_PLUGIN_ROOT}`; both MCP servers starting; the
  `training-analyst` agent seeing its tools as
  `mcp__plugin_coach-core_<server>__<tool>` and Claude Code honouring its
  allow/deny lists (ask it to write a file and confirm it can't).
- The scheduled run: a desktop-app scheduled task expanding
  `/coach-core:coach-sunday` in its prompt; the run seeing plugin MCP tools
  and the agent; `CLAUDE_COACH_HOME` from `~/.claude/settings.json` `env`
  reaching the scripts and both MCP servers; PushNotification from an
  unattended session (if it's skipped, the run's final message is the
  fallback); a missed run catching up at launch.
- Garmin `.fit` workout files on a physical device; `.fit` activity import
  from Wahoo recordings.
- Already checked with real files (2026-11-30): Zwift and Garmin Connect
  `.fit` imports (start to the second, NP within 1 W, counted once against
  intervals.icu); intervals.icu settings, wellness, calendar push/update/
  remove; analysis tools on real wellness and activity history.

## Loose ends

- **intervals.icu and Strava**: activities that reach intervals.icu via
  Strava aren't available over its API (`sync_activities` reports
  `skipped_from_strava`). Such athletes stay on CSV/.fit until they connect
  devices to intervals.icu directly. A forum notice (Oct 2026, unverified)
  said Garmin data access to intervals.icu may be restricted.
- Patrick should move his intervals.icu key from `~/.zshrc` to
  `/plugin configure coach-core` once the plugin is installed.
- Plugin icons (`.claude-plugin/icon.png`, 1024 px, one style): coach-core
  training blocks (three load weeks, a recovery week, the next block
  higher), coach-cycling a bike, coach-running a track. The listing takes
  an icon only once, at first submission: Patrick to approve them before
  then.
- Done 2026-11-30: the unpushed commits were squashed into one (no personal
  numbers left in reachable history).

## Decided

- intervals.icu: our own small MCP server, Python stdlib only.
- Calendar writes: automatic once the athlete approves the week's shape;
  other weeks or events the coach didn't create still ask.
- Analyst: wellness stored in the workspace; agent runs on Sonnet.

## Principles agreed with Patrick

- **Claude is the coach; the user is the athlete.** The plugin is not a tool
  for human coaches. Everything the athlete reads is the coach speaking to
  them; helper agents and scripts are the coach's own working steps and
  never address the athlete directly.
- Prescriptions follow industry standards and named experts (Coggan, Friel,
  Cusick, Daniels, Rønnestad, Plews), not personal opinion; label general
  practice as such.
- Start from defaults, adapt from the athlete's data; precedence is
  athlete override > data > default (e.g. the profile FTP beats a device's).
- The coach adapts to life (plan-adjust), never makes up lost load.
- Safety: doctor clearance gate, ~10% weekly load limit, hard 10% running
  increase limit (athlete override only, with waiver), medical disclaimer.
- Skills must work with and without a workspace (Claude.ai = attached
  `athlete.yaml`); plugin-only features (MCP tools, agent) need a fallback.
- Privacy: no personal athlete data in the repo; no addresses/coordinates in
  terrain; API keys never in files, chat or the profile.

## Practical notes

- Repo: `git@github.com:jediofthecode/claude-coach.git`, branch `main`.
  Commits use Patrick Johnson <patrick@jedioftheco.de> (set in the repo's
  local git config only). Patrick pushes from his own terminal.
- In sessions where deleting files in this folder is blocked, git leaves
  `.lock` files after commits; rename them under `.git/` (`stale-*`), never
  delete or touch `.git/refs`. `_to_delete/` holds leftovers for Patrick to
  remove.
- Live intervals.icu checks: the agent's shell doesn't load `~/.zshrc`; run
  the server through `zsh -ic '...'` so it inherits the key, never print
  it, and use a throwaway workspace (`CLAUDE_COACH_HOME` in the scratchpad).
  Clean up any test calendar events afterwards.
