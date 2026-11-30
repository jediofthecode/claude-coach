# Skill map — coaching from start to finish

Approach: periodised season as the frame, planned **week by week** from the
previous week's data and the athlete's availability (JOIN-style), with every
session offered in an indoor and an outdoor version.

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
| training-review | core | weekly data assessment (intervals.icu, CSV, .FIT) | outline + CSV import script |
| fitness-assessment | core | on-demand tests → thresholds → zones | v1 + script + tests |
| weekly-plan | core | next week inside current phase | v1 written |
| plan-adjust | core | mid-week changes when life gets in the way | v1 written |
| status-check | core | read-only overview of season, trends, targets, flags | v1 written |
| workout-export | core | canonical workout JSON → .zwo / .erg / .mrc / Garmin .fit | v1 + script + tests |
| cycling-zones | cycling | power/HR/RPE zones | v1 + script + tests |
| cycling-session | cycling | session library + progressions by phase and need | v1 written |
| local-scouting | core | athlete-defined terrain (both sports) + rep fitting + climb-time estimate | v1 + scripts + tests |
| outdoor-ride | cycling | outdoor version reshaped to terrain | v1 written |
| running-zones | running | Friel pace/HR zones, min/km or min/mile | v1 + script + tests |
| running-session | running | standard library, road/trail/mix, terrain-fitted | v1 written |

## Data sources
- intervals.icu — via browser tab, CSV export (first-class), API later (Claude Code only).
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
- 2026-11-30 — Cycling sessions always come as indoor + outdoor versions; running gets a single outdoor workout.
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

## Open questions
- VO2max ladder is general practice; replace with a named-expert protocol if one is found.
- Garmin .fit workouts verified with Garmin's SDK decoder; still to test on a physical device.
- Load metric to standardise on.
