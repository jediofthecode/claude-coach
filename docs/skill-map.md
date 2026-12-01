# Skill map — coaching from start to finish

Approach: periodised season as the frame, planned **week by week** from the
previous week's data and the athlete's availability (JOIN-style), with every
session rideable indoors or outdoors with the same training effect.

Core skills are sport-agnostic; sport modules (`coach-<sport>`) supply zones,
session design, terrain and output formats.

## Flow

```
setup (once / when things change)
  athlete-intake ──> season-goals ──> local-scouting (cycling + running)
                          │
weekly loop               ▼
  training-review ──> weekly-plan ──> cycling-session ──> outdoor-ride (uses terrain)
        ▲                  │      └──────────────────> workout-export (zwo / erg / mrc / fit)
        │                  ▼
        ├──── session-review (after each session: rep by rep vs the plan, feedback)
        └──── plan-adjust (mid-week: illness, less time, missed session, weather)

any time
  status-check (read-only overview: phase, countdowns, trends, targets, learnings, flags)
        └── triggers fitness-assessment when thresholds are stale
```

| Skill | Plugin | Role | Status |
|---|---|---|---|
| coaching-safety | core | guardrails + medical disclaimer for every prescribing skill | v1 written |
| athlete-intake | core | profile (`athlete.yaml`) | v1 written |
| season-goals | core | A/B/C events, phases, targets | v1 written |
| training-review | core | weekly data assessment (intervals.icu, CSV, .FIT) | v1 + scripts + tests + `training-analyst` agent |
| fitness-assessment | core | on-demand tests → thresholds → zones | v1 + script + tests |
| weekly-plan | core | next week inside current phase | v1 written |
| session-review | core | one session vs its prescribed workout, rep by rep, and feedback | v1 + script + tests |
| plan-adjust | core | mid-week changes when life gets in the way | v1 written |
| status-check | core | read-only overview of season, trends, targets, flags | v1 written |
| coach-workspace | core | the coach's memory: profile, plans, reviews, adjustments on disk (sync-safe) | v1 + script + tests |
| workout-export | core | canonical workout JSON → .zwo / .erg / .mrc / Garmin .fit | v1 + script + tests |
| intervals-icu | core | intervals.icu MCP server: sync activities/wellness/settings, push approved weeks (Claude Code) | v1 + server + tests |
| cycling-zones | cycling | power/HR/RPE zones | v1 + script + tests |
| cycling-session | cycling | session library + progressions by phase and need | v1 written |
| local-scouting | core | athlete-defined terrain (both sports) + rep fitting + climb-time estimate | v1 + scripts + tests |
| outdoor-ride | cycling | rides it outdoors as written, or an alternative fitted to terrain with the same stimulus | v1 written |
| running-zones | running | Friel pace/HR zones, min/km or min/mile | v1 + script + tests |
| running-session | running | standard library, road/trail/mix, terrain-fitted | v1 written |

## Data sources
- intervals.icu — API via the plugin's MCP server (Claude Code), CSV export (first-class everywhere), or a browser tab.
- .FIT / .TCX / .GPX files — universal fallback, no account needed.
- Not supported: Strava API (terms prohibit use of API data in AI applications).

## Decisions
- 2026-11-30 — User is a self-coached athlete: one athlete per profile, no roster.
- 2026-11-30 — Profile lives in `athlete.yaml` kept by the user. Long term, data comes from intervals.icu (only platform planned).
- 2026-11-30 — Health gate is a single "cleared by a doctor?" question.
- 2026-11-30 — Sports in scope: cycling and running.
- 2026-11-30 — Weekly adaptive loop (review → plan) inside a periodised season.
- 2026-11-30 — fitness-assessment is on demand, triggered by intake gaps or training-review.
- 2026-11-30 — Local terrain lives in coach-core and covers cycling and running (e.g. trail hill repeats). The athlete defines it; no addresses or coordinates stored.
- 2026-11-30 — Outdoor sessions are always reshaped to terrain: keep time in zone within 10%, never add to it, recover on the descent; fall back to indoor when the terrain is too short for the session type.
- 2026-11-30 — training-review supports several inputs; CSV import is required.
- 2026-11-30 — CSV format pinned from a real intervals.icu export; parser is stdlib-only Python with tests.

- 2026-11-30 — Any number of A races; warn when two are < 6–8 weeks apart.
- 2026-11-30 — B-race taper 3–5 days by default; athlete can override; data can shorten/lengthen it.
- 2026-11-30 — Blocks default to 3 load + 1 recovery week, adapted from athlete data.
- 2026-11-30 — Principle: start from industry defaults, build an `adaptation` profile from data over time. Precedence: athlete override > data > default. Data changes need ≥2 blocks of evidence and move one step at a time.
- 2026-11-30 — Weekly check-in = next week's availability + how they feel (1–5 + notes) + anything coming up.
- 2026-11-30 — Cycling sessions always come as indoor + outdoor versions; running gets a single outdoor workout. (Refined below: an outdoor alternative only when needed, same stimulus.)
- 2026-11-30 — Default weekly table for everyone: Day | Indoor (+ file) | Outdoor | Coach notes.
- 2026-11-30 — Goal: a coach that adapts to life. Mid-week changes go through `plan-adjust`; it never makes up lost load and leaves a note for training-review.
- 2026-11-30 — Indoor Z2 style (intervals vs steady) is asked once and stored; every Z2 session also offers an open-ride option (e.g. Zwift free ride).
- 2026-11-30 — Medical disclaimer (not from a medical professional; always consult a doctor): shown in full at intake, on any health mention and before tests; one-line version on every plan. Also in README and DISCLAIMER.md.
- 2026-11-30 — Illness and red-flag rules live only in coaching-safety; other skills reference it.
- 2026-11-30 — Workout files: one canonical JSON per session rendered to Zwift .zwo, .erg, .mrc and Garmin .fit. Formats chosen per sport by the athlete (`preferences.workout_files`). Export lives in coach-core because Garmin serves running too; replaces `zwift-workout`.
- 2026-11-30 — Sweet spot = 84–97% FTP (Hunter Allen / FasCat); otherwise Coggan 7 zones.
- 2026-11-30 — Prescriptions follow industry standards and named experts, not the author's preferences. Interval progression follows Tim Cusick (time in zone first; advance only when the last rep holds the first rep's power).
- 2026-11-30 — Intensity distribution: pyramidal through base and build, polarized for the last 3–5 weeks before an A race (Cusick; Filipas et al. 2022).
- 2026-11-30 — Session library: endurance, tempo, sweet spot, threshold, VO2 (long and 30/15), over-unders, low-cadence strength (event-specific), openers. Ladder position per family stored in `progressions`.
- 2026-11-30 — Shared scripts: one source in the owning skill; generated copies in other skills via `build.py` + `shared-scripts.json`, so each skill zip and each plugin works alone. `build.py check` guards against drift.
- 2026-11-30 — Running: Friel pace and HR zones (consistent with cycling HR), paces in min/km or min/mile per `athlete.units`.
- 2026-11-30 — Multi-sport: athlete chooses a time split (e.g. 70/30), set at intake or in season-goals, optionally per phase; cross-training focus recorded.
- 2026-11-30 — Load is combined across sports; running also has a hard 10% weekly increase limit that only the athlete can override, after accepting a "strongly not recommended" waiver.
- 2026-11-30 — Running focus road / trail / mix; terrain handled dynamically (weekday alternatives: short hills, ramps, treadmill incline, stairs; trails at weekends).
- 2026-11-30 — Running session library is a standard v1 (Daniels, Friel), to be refined.
- 2026-11-30 — Agent layer, part 1: coach workspace + `/coach-setup`, `/coach-week`, `/coach-adjust`, `/coach-status` commands (Claude Code). Location: `CLAUDE_COACH_HOME`, else `%APPDATA%\claude-coach` (Windows) or `~/.claude-coach`; synced folders recommended. Entries are new dated files, the profile is written only if unchanged since read, history kept.
- 2026-11-30 — Activity store: imported activities kept in the workspace as one JSON file per activity (sync-safe), deduplicated by source + ID; fast SQLite index in a local non-synced cache, rebuilt from the files when they change. Reviews analyse from the store (`csv --since` → `intervals_csv.py`), so exports only need to cover new days.
- 2026-11-30 — `.fit` import into the activity store: stdlib decoder reads session summaries, plus timestamp and power from the records to work out NP when the device writes none (Zwift); cycling load from NP and the athlete's working FTP (profile; separate indoor FTP optional), device TSS/FTP kept for reference and a differing device FTP reported (athlete > data > default: device FTP settings are often stale); one record per session, `source_id` = hash of UTC start + device serial, original file kept beside the record. Duplicates across sources (or devices) = same sport, start within 2 min; resolved at index time, so both files stay and the result doesn't depend on import order. intervals.icu record wins (consistent platform load), then the recording with power, then the longer one.
- 2026-11-30 — Optional indoor FTP: `sports.cycling.metrics.indoor_ftp_w` (tested) and `working_threshold.cycling_indoor_ftp_w`; empty means one FTP for everything. Indoor rides resolve working indoor > tested indoor > outdoor FTP. Used for indoor zones, indoor workout files, `.fit` load (`--ftp-indoor`) and platform-FTP checks; an indoor test updates the indoor FTP only when the athlete keeps one. Rule lives in `profile-schema.md` ("Which cycling FTP").
- 2026-11-30 — intervals.icu connection: our own small MCP server in coach-core, Python stdlib only (hand-written stdio JSON-RPC layer; no install step, unittest like the rest of the repo). Calendar writes: once the athlete approves the week's shape, that week's planned workouts are pushed without asking again; anything else (other weeks, changing or deleting events not created by the coach) still asks. API key from an environment variable only.
- 2026-11-30 — intervals.icu MCP server built (`intervals-icu` skill, coach-core 0.4.0): tools athlete_settings, sync_activities, wellness, calendar, push_week, remove_coach_workouts. Coach events carry external_id `claude-coach:<week>:<file>` and tag `claude-coach` (live check: intervals.icu replaces client uids, and its upsert only matches OAuth apps), so the server upserts by external_id itself and refuses to change events without that prefix. API key in a sensitive plugin userConfig (OS credential store), shell variable as fallback. Strava-sourced activities aren't available over the API; sync reports them and points to direct device connections or the CSV export. Pushed files must be workout files (extension + content check) inside the workspace's `workouts/`. API records land on the same store records as the CSV import (same ID); extra fields from different exports merge instead of flipping. Wellness is returned, not stored, until the analysis subagent needs history.
- 2026-11-30 — Analysis subagent: `training-analyst` (plugin agent, Sonnet) is the coach's internal analysis step; its brief goes to the coach, who speaks to the athlete. Claude Code can't limit an agent's Bash to certain commands, so the agent has no Bash: it reads through a read-only `coach-data` MCP server (compliance, wellness trends, training summary, activities, workspace overview) and Read/Grep/Glob. Wellness is now stored in the workspace (`wellness/`, `sync_wellness`) for a 60-day baseline. HRV/RHR method: 7-day mean vs 60-day baseline, normal range ±0.5 SD (Plews et al.), runs of 3+ days flagged, never a diagnosis.
- 2026-11-30 — Weekly scheduled run (agent layer step 4, coach-core 0.6.0): `/coach-sunday`, an unattended command run by a local scheduled task in the Claude desktop app, Sunday 19:00 (cron `0 19 * * 0`; not a cloud routine, it needs the local workspace and key). It syncs activities and wellness, reviews the week with `training-analyst`, drafts next week from the profile's default availability and notifies the athlete; it asks nothing, never writes the profile (proposed changes go in the review), exports no workout files and never touches the intervals.icu calendar. Drafts are a separate workspace kind (`drafts/<week>.md`), so compliance, reviews and the calendar only ever see agreed plans; `/coach-week` starts from the draft and saves the agreed plan in `plans/`. Missed run (computer off, app closed): the app runs it at next launch; `coach_workspace.py weekly-run` works out the weeks (review = week ending on the latest Sunday, draft = the week after) and skips what's done (review saved; next week already planned or drafted); a late draft covers only the remaining days. The task is created only on the athlete's yes (`/coach-setup` offers it).
- 2026-11-30 — Indoor/outdoor (supersedes "cycling sessions always come as indoor + outdoor versions"): every ride can be done indoors or outdoors, the athlete choosing on the day (usually weather), with the same training effect. An outdoor alternative is written only when a session is hard to ride outside (long continuous tempo/sweet-spot/threshold blocks that traffic or terrain would break up); otherwise the same workout is ridden outdoors with outdoor targets. Alternatives must pass `workout-export/scripts/stimulus.py` against the indoor version: minutes in each work band (76–105%, >105% FTP) within 10% (or 1 min), work intensity within 3% FTP, load no more than 10% lower (endurance rides: within 10% either way; extra endurance riding around intervals is a note). Calendar: one event per session (two would double planned load), the indoor workout with the alternative in its notes (`other_version`); on the athlete's word ("riding outside today") the coach swaps that day's event (`push_week` with `replaces`, `replace: false`) without asking again, logs a one-line adjustment, no plan revision. Plans carry the alternative under `outdoor` in the Sessions block; the analyst compares against the version ridden. `/coach-adjust` now reads the current week's plan, not simply the newest one. Variants go both ways: long steady rides (e.g. 3h Z2) stay one steady ride outdoors and get an indoor variant broken into blocks (10'/1', or 20–30' blocks changing cadence or power within Z2) because hours at one power indoors is mentally draining; `preferences.indoor_z2_style: steady` opts out. The weekly table always shows the whole week with both Indoor and Outdoor columns, saying when no separate version is needed.
- 2026-11-30 — Outdoor decisions come from the athlete's own terrain (intake / `local-scouting`), never a fixed rep-length rule: `fit_reps.py --segment NAME=MIN[,RETURN]` (repeatable) checks a session against every segment reachable that day and decides `as_written` (a segment holds the planned reps, e.g. 2×20' SST on a 20' climb or a 20' uninterrupted flat), `alternative` (reshaped reps on the segment closest to the planned time in zone, e.g. 5×8' on an 8'30 climb) or `indoor` (nothing reachable keeps the time in zone; a set cut by the day's time doesn't count). Any stretch counts, not just climbs: flats, rolling roads and loops record `uninterrupted_min` (how long a steady effort holds without stopping). Reach depends on the day: each segment's `when` (any, weekday, weekend or specific days) is applied by the script (`@when` on `--segment`, `--day`), so e.g. an 8'30 weekday climb and a 30' weekend climb give different outdoor sessions on Tuesday and Saturday.
- 2026-12-01 — Fewer install steps (coach-core 0.11.0): no bundle plugin; the athlete installs coach-core only and `/coach-setup` offers to install the sport module(s) they need (`claude plugin install coach-<sport>@claude-coach`, run by Claude only on their yes; one restart, combined with the key setup when both are needed). Guided intervals.icu key setup lives in the `intervals-icu` skill (never the key in chat or a command Claude runs). The Sunday task's first run happens during setup (`run_scheduled_task`), with the tools to always allow listed; `push_week`/`remove_coach_workouts` are never always-allowed.
- 2026-12-01 — Season page (coach-core 0.12.0): `status-check/scripts/season_page.py` renders `pages/season.html` from the profile's season (as JSON, plus the check's headline, targets and flags) and `intervals_csv.py` weekly JSON; same rules as the week page (stdlib, self-contained, light/dark, phone-first, never published unless asked). The season spans its phases; events before the first phase are left out. On phones the timeline scrolls inside its card rather than shrinking.
- 2026-12-01 — Goals are open (Patrick; coach-core 0.13.0): `season-goals` starts from the athlete's own goal and horizon instead of a race calendar: event (backwards from the A race, as before), performance (forwards: optional short base, build blocks with a `focus` progressing e.g. sweet spot → threshold → VO2max, retest every 1–2 blocks, no peak/taper) or general (new `maintenance` phase: mostly Z2 + one quality session per week; comeback from 60–70% load). Without an event the horizon is what the athlete says, else 8–12 weeks, then review.
- 2026-12-01 — Z2 and recovery rides have no ramp warm-up or cool-down (Patrick, agreed; coach-cycling 0.3.5): start straight in Z2, first 5–10' at the low end (~56–65%). Warm-ups stay for tempo and harder sessions.
- 2026-12-01 — Pages are linked: the week and season pages are given as clickable `file://` markdown links (percent-encoded absolute path), with an offer to open them in the browser.
- 2026-12-01 — Claude.ai install: Claude.ai takes one skill per skill zip (help centre: "a ZIP file containing your skill folder"), but paid plans can upload a whole plugin (Customize → Plugins → Upload plugin; .zip with `.claude-plugin/plugin.json`, ≤ 200 MB / 5,000 files; chat loads skills, ignores agents, hooks and stdio MCP). So `build.py zip` makes three skills-only plugin bundles (cycling, running, all) plus a Coach Project template; single-skill zips stay for the Free plan. Profile-changing skills end with one save line on Claude.ai (`tools/test_skills.py`).
- 2026-12-01 — Outdoor Garmin files (Patrick): efforts stay timed so the athlete can't cut a 20' rep to 10'; warm-up, getting back to the start and the way home wait for the lap button; each rest is timed for the planned minimum, then open. Indoor files and Zwift/ERG/MRC stay fully timed. Every rideable-outside session gets an `_outdoor.fit` for Garmin users, not only those with an outdoor alternative.
- 2026-12-01 — Session review (Patrick; coach-core 0.16.0): `session-review` + `/coach-session` (and `/coach` on "how did today go?") compare one completed session with its workout JSON (now kept next to the rendered files in `workouts/<week>/`). Per-second streams come from intervals.icu (`activity_streams` tool: saved to the local cache, not the workspace; re-fetchable) or the `.fit` file (`fit_activity.py --streams`), so it works on Claude.ai too. `session_review.py` places the work steps in order where the recording matches them best (dynamic programming, at least a quarter of the planned rest between reps; scored by the share of the window that looks like the effort, half smoothed, half raw), so outdoor lap-button rests and pauses work. Verdicts: on target (mean in band ±2%, ±3 bpm), under, over, cut short (<85% held), not done (<30%). Set: fade last vs first rep (>3% = repeat the step, Cusick), HR drift; session: NP/IF/TSS, Friel decoupling for steady sessions ≥60'. Feedback is the coach's; the skill never changes the profile; notes go to `sessions/<date>.md` and `training-review` / the analyst use them as progression evidence.
- 2026-12-01 — Indoor ride cap (Patrick: 4h outdoors is fine, more than 3h indoors is very hard; coach-core 0.17.0, coach-cycling 0.3.6): optional `availability.indoor_max_minutes`, asked once by intake or `weekly-plan` when a ride is over ~2h30. A ride longer than the cap gets a capped indoor version: the outdoor ride stays as prescribed; indoors every work block is kept, Z2 is cut to fit and moved to its upper half (~70–75% FTP, never above Z2). Rationale (general practice): a long outdoor ride carries ~10–20% coasting, indoors none. `stimulus.py --indoor-max MIN` checks it: within the cap, work bands and intensity unchanged, load ≥ 85% of the outdoor ride (≤ +10%); load is never made up with tempo. If it can't pass: ride outdoors, move the long ride to an outdoor day, or accept less load (not made up later). In build/peak for a long A event, coach notes recommend the outdoor version (time in the saddle, fuelling).
- Principle (2026-11-30): Claude is the coach and the user is the athlete; the plugin is not a tool for human coaches.

## Open questions
- VO2max ladder is general practice; replace with a named-expert protocol if one is found.
- Garmin .fit workouts verified with Garmin's SDK decoder; still to test on a physical device.
- Load metric to standardise on.
