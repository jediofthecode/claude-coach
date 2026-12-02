# Handoff — where claude-coach stands (2026-12-01)

Read this first in a new session, then `docs/skill-map.md` (all design
decisions, dated) and `CLAUDE.md` (authoring rules). **Upcoming changes, in
order, are under "Roadmap" below**: pick the top one unless Patrick says
otherwise, and update this file when you finish or learn something.

## Roadmap — upcoming changes (in order)

Context: on 2026-12-01 we reviewed what makes the plugin hard to set up and
use, and ranked six improvements. Done so far: fast-start setup, `/coach` +
`/coach-doctor`, short README, week page, fewer install steps, small
fixes, season page, Claude.ai with less copy-paste (see "Done 2026-12-01"
below).

All six ranked improvements are done. Next (Patrick, 2026-12-02): **a
Claude.ai release that works on the Free plan**, so the first setup video
can use the lowest-barrier path. Spec below; build in this order.

### Claude.ai release + Free plan (spec, 2026-12-02)

What the Free plan allows (Claude help centre, read 2026-12-02):
- Custom skills: yes, on every plan including Free (Customize > Skills >
  + > Create skill > Upload a skill, one ZIP each). Needs "Code execution
  and file creation", which is on by default on Free.
- Plugins (our bundle zips): paid plans only. Free users can't use them.
- File creation and downloads (workout files, `athlete.yaml`): all plans,
  30 MB per file.
- Projects on Free: not stated by the help centre; third-party reports
  disagree (a few projects vs none). Treat as unknown until tested.
- Usage limits on Free are much lower: a weekly review with a CSV and the
  scripts may hit them. Unknown until tested.

Problem: on Free today the athlete uploads 16+ single-skill zips one at a
time. That is too much for a "low barrier" video.

Status: steps 1, 2 and 4 done 2026-12-02 (build and docs only, no plugin
changed, so no version bump). `build.py zip_one_skill` writes
`dist/claude-ai/claude-coach.zip` (~250 KB, all 18 skills, all sports):
router template `claude-ai/claude-coach/SKILL.md`, each skill's SKILL.md
renamed `instructions.md` so the zip holds a single SKILL.md, example
profile in `examples/`. The build fails if the router doesn't name a skill
(`tools/test_build.py`). Next: step 3 (Patrick tests on real accounts),
then step 5 (release).

Plan:
1. **One-upload Free skill** (`build.py zip` → `dist/claude-ai/
   claude-coach-free.zip`): a single skill `claude-coach` whose SKILL.md
   routes to the coach skills, packed as `references/` (+ their scripts)
   inside the one folder. Leave out workspace-only parts (`coach-workspace`,
   the intervals.icu API side). Per sport or all sports: decide on the
   size limit (unknown; current bundle is ~260 KB). Tests: zip layout,
   no GENERATED drift, every skill the router names is inside.
2. **No Project required**: the skill itself carries what
   `project-instructions.md` says (read the attached `athlete.yaml`, the
   ⬇ Save line, weekly routine), so a Free user without Projects attaches
   the profile to each chat. A Project stays optional.
3. **Test on real accounts** (Patrick): bundle upload on his paid account
   (re-upload replaces? all skills listed?), then the Free zip on a
   fresh Free account: setup from a CSV, first week, workout file
   downloads, one mid-week adjust. Note where usage limits hit.
4. **docs/claude-ai.md**: Free path first (one zip, no Project needed),
   paid bundle second.
5. **First GitHub release** with the bundle zips, the Free zip and the
   Coach Project files attached (needs Patrick's go; `gh` isn't installed
   here, so via the GitHub web UI or after installing `gh`).

Then the setup video is filmed on the Free path. Other candidates after
this: "Still to verify" below.

## Done 2026-12-01

- **Indoor ride cap** (coach-core 0.17.0, coach-cycling 0.3.6; Patrick:
  "3 hours max indoors, 4 hours outdoors, and the 4h outdoors likely has
  less or equal stimulus"). Optional `availability.indoor_max_minutes`;
  rides over it get a capped indoor version (work kept, Z2 shortened and
  moved to upper Z2), checked by `stimulus.py --indoor-max` (≥ 85% of the
  outdoor load). Rules in `weekly-plan` section 5; details in skill-map
  2026-12-01. Patrick's profile doesn't have the field yet: `weekly-plan`
  asks the next time a ride is over ~2h30.
- **Session review** (coach-core 0.16.0; Patrick: "analyse the day's
  workout vs the prescribed one and give feedback"; he chose intervals.icu
  + .fit and a new command). `session-review` skill + `/coach-session`;
  `/coach` routes "how did today go?" there and offers it when today's
  session is done without a note. `session_review.py` (workout JSON +
  per-second streams → per-rep verdict, set fade/HR drift/progression
  ready, NP/IF/TSS, Friel decoupling, flags); details in skill-map
  2026-12-01. Streams: new intervals.icu tool `activity_streams` (GET
  `/activity/{id}/streams.json?types=...`, saved to the local cache
  `streams/intervals-<id>.json`; the analyst is denied it) or
  `fit_activity.py --streams` (the reader now keeps HR, cadence, speed,
  distance per record). Workspace kind `sessions/<date>.md`, read by
  `training-review` and the analyst as progression evidence.
  `workout-export` now keeps `<file_name>.json` next to the files: weeks
  planned before (Patrick's W49) have none, so the skill rebuilds the JSON
  from the plan row. Not yet checked live: the streams endpoint (the
  OpenAPI spec wasn't reachable from here; path and stream names from
  memory of the API, response normalised either way) and a real ride
  through the whole skill. First real ride (Patrick's W49 Tue Z2, outdoor,
  .fit via Strava export, 2026-12-01): rep placement and .fit streams work;
  it exposed that an outdoor ride was compared with the indoor Z2 blocks
  (fixed: the skill uses the Outdoor column; the script flags it), steady
  rides judged on NP and time ridden (not "cut short" by coasting),
  decoupling on pedalling samples only and "indicative" above VI 1.10.
- **Outdoor Garmin files that wait for the lap button** (coach-core 0.15.0,
  coach-running 0.1.4; Patrick, from a month on JOIN: its Garmin files
  auto-advance every step, useless outside). `workout_export.py --outdoor`
  (fit only): efforts timed; warm-up, cool-down and free steps open (lap);
  each recovery = timed planned rest + open "To start, lap when ready"
  inside the repeat; a file ending on a timed step gets "Ride/Run home".
  Step names carry duration and lap cue (name shortened, never the cue).
  Garmin users get `<file>_outdoor.fit` for every session that can be
  ridden outside (not only alternatives); running `.fit` is always outdoor
  except treadmill; the outdoor swap on intervals.icu pushes it. Test files
  for Patrick's Edge in `dist/garmin-test/` (git-ignored). Not yet ridden.
- **Claude.ai with less copy-paste** (coach-core 0.14.0). Checked the
  rules (help centre + claude.com/docs/plugins, 2026-12-01): a skill zip
  holds one skill; multi-skill zips aren't documented. Paid plans can
  upload a whole plugin (Customize → Plugins → Upload plugin, .zip with
  `.claude-plugin/plugin.json`; chat loads skills, loads commands as
  skills, ignores agents/hooks/stdio MCP). So `build.py zip` now also
  writes `dist/claude-ai/coach-{cycling,running,all}-bundle.zip` (skills
  only, no commands: ours assume a workspace and MCP tools; version =
  member versions joined with `+`, passes `claude plugin validate`) and
  `dist/claude-ai/coach-project/` (project instructions from
  `claude-ai/project-instructions.md` + the example profile). Single-skill
  zips stay for the Free plan. The seven skills that change the profile
  have a "Saving the profile" section ending with "⬇ Save this
  athlete.yaml; it replaces your old one (…)" without a workspace, and
  `write-profile` with one (`tools/test_skills.py` enforces it). Not yet
  tried: uploading a bundle to a real Claude.ai account (does a re-upload
  replace the old version? do 17 skills all show?).
- **Fast-start setup** (`athlete-intake` step 3, `/coach-setup`): reads
  `athlete_settings`, 8 weeks of activities (`athlete-intake/scripts/
  training_habits.py`: hours from load weeks, day caps from the upper
  quartile rounded to 15', indoor-only days, split, equipment hints) and
  RACE_A/B/C calendar entries; the athlete confirms in one reply; setup ends
  with the first week; terrain, tests and the Sunday run become follow-ups.
  Checked on Patrick's history: days, rest day and 4 of 5 day caps match
  his profile; hours 10.5 vs his 12 (history ≠ intent, the confirm step
  catches it); thresholds match intervals.icu (FTP 295, LTHR 169, max 186).
- **`/coach`** (single entry point; routes to setup / week / adjust /
  status / doctor, or shows today's session) and **`/coach-doctor`**
  (`coach-workspace/scripts/coach_doctor.py` + live checks of both MCP
  servers and the Sunday task). Patrick tested both after updating: working.
- **README** cut to a quickstart; details in `docs/how-it-works.md`,
  `docs/claude-code.md`, `docs/claude-ai.md`, `docs/development.md`.
- **Week page**: `weekly-plan/scripts/week_page.py` → `pages/<week>.html`
  in the workspace; rendered by `/coach-week`, `/coach-adjust`,
  `/coach-sunday` (as a draft), `/coach` and `/coach-status`. Checked on
  Patrick's W49 in light/dark, phone/desktop.
- **Fewer install steps** (coach-core 0.11.0; Patrick chose setup-offers-
  install over a bundle plugin): README install is marketplace + coach-core
  only. `/coach-setup` step 3 finds the athlete's sports and, on their yes,
  runs `claude plugin install coach-<sport>@claude-coach` (one restart,
  shared with the key setup). Guided key setup is in the `intervals-icu`
  skill (note: `claude plugin configure <p>` in a shell only shows options
  or reads JSON from stdin, so the guide uses `/plugin configure
  coach-core` inside `claude`). The Sunday task's first run happens in
  setup (`run_scheduled_task`) with the tools to always allow listed.
  `/coach-doctor` checks sport modules against the profile and offers
  Run now for a task that never ran. Not yet tried end to end on a fresh
  machine.
- **Small fixes** (coach-core 0.11.1): `activity_store.data_file_status`
  judges files in `data/` by content (every activity already has a
  record = imported), used by both `workspace_overview` and
  `coach_doctor.py`, so they agree (Patrick's CSV: all imported).
  `training_habits.py` reports `ftp_on_rides` (the FTP intervals.icu
  scored rides with; Patrick's: 308 W vs 295 setting, 288/295 profile)
  and intake flags a platform or ride FTP above the tested/working one.
  Zwift is detected from the API's `source`/`device_name` as well as the
  name. HR still suggests `hr_strap` (an optical watch looks the same in
  the data; the athlete confirms).
- **Season page** (coach-core 0.12.0): `status-check/scripts/season_page.py`
  → `pages/season.html`; `/coach-status` (and `/coach` via it) renders it.
  Input: the profile's `season` as JSON plus the check's `headline`,
  `targets`, `flags`, and `intervals_csv.py --format json`. Checked on
  Patrick's season (light/dark, phone/desktop) from hand-written JSON; not
  yet rendered by a real `/coach-status` run.
- **Patrick's small improvements** (coach-core 0.13.0, coach-cycling
  0.3.5): pages are linked as clickable `file://` links; `season-goals`
  starts from an open goal (event, performance like FTP, or general such as
  winter maintenance) with a `maintenance` phase and a phase `focus`; Z2
  and recovery rides have no ramp warm-up. Patrick's existing W49 workout
  files still have the old warm-ups (regenerate with `/coach-week` or on
  the next plan).
- intervals.icu missing-key error now explains that the desktop app and
  scheduled tasks don't read `~/.zshrc`.

## What exists

- **Skills** — `coach-core` (intake, season goals, weekly review/plan,
  mid-week adjust, status check, fitness assessment, local terrain, workout
  export, safety, workspace, intervals-icu), `coach-cycling` (zones, session
  library, terrain-fitted outdoor rides), `coach-running` (Friel zones,
  road/trail library). Deterministic work is in tested scripts.
- **Commands (Claude Code)** — `/coach` (entry point), `/coach-setup`,
  `/coach-week`, `/coach-session`, `/coach-adjust`, `/coach-status`, `/coach-doctor`, and the
  unattended `/coach-sunday` (weekly scheduled run) in
  `plugins/coach-core/commands/`.
- **Coach workspace** — `coach-workspace/scripts/coach_workspace.py`;
  layout: profile, `plans/`, `reviews/`, `adjustments/`, `drafts/`, `sessions/`, `workouts/`,
  `data/`, `activities/`, `wellness/`, `history/`, `pages/` (week pages,
  derived, safe to delete).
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
    sync_activities, sync_wellness, wellness, calendar, activity_streams, push_week,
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
- **Versions** — coach-core 0.17.0, coach-cycling 0.3.6, coach-running 0.1.4
  (Patrick's machine: coach-core 0.14.0 and coach-cycling 0.3.5 until he
  updates).
- **Build** — `build.py sync|check|zip`; shared scripts are declared in
  `shared-scripts.json` and copied as GENERATED files. `zip` also writes
  the Claude.ai files (`dist/claude-ai/`: three plugin bundles and the Coach
  Project template from `claude-ai/project-instructions.md`). Before every
  commit: `python3 build.py check`, all tests including `tools/`
  (`docs/development.md`), and `claude plugin validate plugins/coach-core`.

## Weekly scheduled run (built 2026-11-30, scheduled 2026-12-01)

`/coach-sunday` (unattended): `weekly-run` → sync activities + wellness →
review via `training-analyst` (saved in `reviews/`, profile changes only
proposed) → draft of next week from the profile's default availability
(`drafts/<week>.md`, no workout files) → PushNotification "run /coach-week
to confirm". Never pushes to or changes the intervals.icu calendar.
`/coach-week` reuses the saved review and starts from the draft;
`/coach-status` mentions a waiting draft. Decided with Patrick: Sunday
19:00, drafts as a separate kind, a missed run catches up at next app
launch and skips what's done. Setup guide: `docs/claude-code.md` → "Weekly
scheduled run"; `/coach-setup` step 7 offers to create the task (and does its first Run now) (only on
the athlete's yes). Created on Patrick's machine 2026-12-01 (task `coach-sunday`,
saved in Auto mode, so runs don't stop on permission prompts). First Run
now: the prompt expanded `/coach-core:coach-sunday`, plugin tools worked,
and it correctly found W48 reviewed and W49 planned (nothing to do).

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

Roadmap is empty: ask Patrick. Meanwhile, when convenient: work through "Still to verify" (the first real Sunday run is 2026-12-06).

## Still to verify (needs an installed plugin or real devices)

- Done 2026-12-01: plugin installed and updated from the marketplace
  (`claude plugin marketplace update claude-coach`, then `claude plugin
  update coach-core@claude-coach`, restart); commands and both MCP servers
  work.
- Session review on a real ride: after updating, `/coach-session` on a
  done W49 session (`activity_streams` live: endpoint, stream names,
  Strava-sourced error; rep placement on a real outdoor ride).
- With real data, not yet: the calendar race lookup (Patrick has no races
  on his intervals.icu calendar); the `/coach-setup` first-week path
  (`training-review` with no earlier plan); a draft week page from a real
  `/coach-sunday` run.
- Still open from install: the
  `training-analyst` agent seeing its tools as
  `mcp__plugin_coach-core_<server>__<tool>` and Claude Code honouring its
  allow/deny lists (ask it to write a file and confirm it can't).
- Fewer install steps: Claude running `claude plugin install` from a
  desktop-app session; `run_scheduled_task` from setup and the permission
  prompts in that first run matching the always-allow list.
- The scheduled run: a desktop-app scheduled task expanding
  `/coach-core:coach-sunday` in its prompt; the run seeing plugin MCP tools
  and the agent; `CLAUDE_COACH_HOME` from `~/.claude/settings.json` `env`
  reaching the scripts and both MCP servers; PushNotification from an
  unattended session (if it's skipped, the run's final message is the
  fallback); a missed run catching up at launch.
- Garmin `.fit` workout files on a physical device, especially the
  outdoor (lap-button) files: Patrick to ride `dist/garmin-test/
  Lap_test_3x2_outdoor.fit` on his Edge (does an open step show the lap
  cue and elapsed time; does the repeat jump back after "To start"?).
  The Garmin FIT SDK decoder test is skipped here (`garmin-fit-sdk` not
  installed). `.fit` activity import from Wahoo recordings.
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
- Done 2026-12-01: Patrick's intervals.icu key is no longer exported in
  `~/.zshrc` (it lives in the plugin setting).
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
  local git config only), with **no** `Co-Authored-By: Claude` trailer
  (Patrick, 2026-12-01: Claude must not show as a contributor). Commit and push straight to `main`, no pull
  requests for now (Patrick, 2026-12-01). To ship to Patrick's own install:
  `claude plugin marketplace update claude-coach` and `claude plugin update
  coach-core@claude-coach`, then he restarts the app.
- In sessions where deleting files in this folder is blocked, git leaves
  `.lock` files after commits; rename them under `.git/` (`stale-*`), never
  delete or touch `.git/refs`. `_to_delete/` holds leftovers for Patrick to
  remove.
- Live intervals.icu checks: in sessions whose shell doesn't load
  `~/.zshrc`, run the server through `zsh -ic '...'` so it inherits the key
  (once the key is only in the plugin settings, use the MCP tools instead), never print
  it, and use a throwaway workspace (`CLAUDE_COACH_HOME` in the scratchpad).
  Clean up any test calendar events afterwards.
