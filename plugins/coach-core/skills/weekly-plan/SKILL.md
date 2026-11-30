---
name: weekly-plan
description: Plan the athlete's next training week inside the current season phase, from their availability, how they feel and the latest training-review. Use when the athlete asks for next week's training or sends their weekly check-in.
---

# weekly-plan

The core of the weekly loop: one week at a time, inside the periodised frame
from `season-goals`, adjusted by the latest `training-review` and by how the
athlete feels.


With a coach workspace (`coach-workspace`), the flow and where to save
everything is in the `/coach-week` command; the rules below still apply.

## 0. Gates

- `health.cleared_by_doctor` must be `true`. If not, don't prescribe; say why.
- Follow `coaching-safety` for every prescription.
- Needs `athlete.yaml` with a `season`. If there's none, run `season-goals` first.
- If there is no `training-review` for the past week in this conversation, ask
  for the data (CSV, intervals.icu, files). If the athlete can't provide it,
  plan from the profile and say the week is planned without data.

## 1. Weekly check-in

Ask for anything not already given, in one message:
1. **Availability for each day next week**: minutes, and indoor-only days.
   Default to `availability` in the profile and ask only for changes.
2. **How they feel**: overall 1–5 (1 = wrecked, 5 = great), plus anything
   notable: sleep, soreness, illness, stress, motivation.
3. **Anything coming up**: travel, events, a big group ride, weather.

If `preferences.indoor_z2_style` is not set, ask once: "Indoors, do you prefer
long Z2 broken into intervals, or steady blocks?" and include the answer in
the profile update.

## 2. Place the week

From `season` and `adaptation.block_pattern`, work out:
- the phase (base / build / peak / taper / transition);
- the week in the block (e.g. load 2 of 3, or recovery);
- events this week (B-race taper, C race replacing a hard session).

## 3. Set the week's load

Start from the last comparable week in the review:
- **Load weeks**: increase about 5–10% on the previous load week.
- **Recovery week**: about 50–60% of the last load week, with intensity
  kept short and sharp.
- **Taper**: follow the taper length in `adaptation`; cut volume, keep a
  little intensity.

Adjust for the check-in and the review:
- Feeling 1–2 or poor sleep: reduce intensity first, then volume.
- Illness, pain or symptoms: apply `coaching-safety` (illness rules, red flags).
- Missed or failed key sessions last week: repeat rather than progress.
- Feeling 5 is not a reason to add more than one step.
- Never more than ~10% above the previous load week (see `coaching-safety`).

If the export's platform FTP differs from `working_threshold`, correct for it
when comparing loads (see `training-review`).

**Multi-sport**: split the week's training time by the phase's
`sport_split` (else `preferences.sport_split`). Load limits apply to the
combined load; running time also has its own hard limit
(`adaptation.running_ramp_limit_pct`, 10% by default, see `coaching-safety`).

## 4. Choose sessions

- At most 2–3 key (hard) sessions; no two on consecutive days unless that is
  the athlete's established pattern.
- Long session on the day with the most time.
- Session content comes from the phase: base = aerobic volume + some tempo /
  sweet spot; build = threshold and VO2; peak = race-specific efforts.
- Fit every session into that day's minutes. Drop the lowest-priority session
  before shortening a key one.
- Hand each session to the sport module for the details:
  `cycling-session` → `outdoor-ride`; running → a single workout (running
  sessions are the same indoors and outdoors). Terrain-dependent sessions
  (cycling intervals outdoors, running hill repeats) are reshaped to the
  athlete's `terrain` with `local-scouting`'s `fit_reps.py`. Workout files for any sport
  come from `workout-export`, in the formats in `preferences.workout_files`.

## 5. Cycling: two versions of each session

For every cycling session give both:
- **Indoor** — the structured version, shaped by
  `preferences.indoor_z2_style`:
  - `intervals` (default if unknown): break long Z2 into blocks to keep it
    interesting (e.g. 10' Z2 / 1' easy, cadence changes).
  - `steady`: continuous Z2 blocks.
  Produce workout files via `workout-export` in the athlete's formats.
- **Open-ride option for every Z2 session**: always add a line such as
  "or free ride in Zwift / outdoors: 2h at NP 200–215 W, HR under 145".
  Many athletes ride long Z2 as group or free rides in winter.
- **Outdoor** — the same purpose on real roads: target NP / zones, and key
  efforts placed on segments from `terrain` (via `outdoor-ride`). If no
  terrain fits the effort, say so and recommend indoor for that day.

On indoor-only days give only the indoor version.

## Output

1. Two or three lines: phase and block week, planned load vs last week, and
   what changed because of the check-in or review.
2. The week as a table. **Default columns for every athlete:**

   | Day | Indoor workout (+ file) | Outdoor workout | Coach notes |
   |---|---|---|---|

   - **Day**: weekday and date. Rest days stay in the table.
   - **Indoor workout**: name, duration, structure with target watts/zones,
     and the file name if a file was made. Running: `—`.
   - **Outdoor workout**: the outdoor version; for running, the workout
     (paces in the athlete's unit: min/km or min/mile).
   - **Coach notes**: why the session matters, priority (key / supporting /
     optional), indoor vs outdoor recommendation, fuelling for long sessions,
     what to note afterwards (RPE, HR on the last rep).

   An athlete can change the columns with `preferences.weekly_table`.
3. Workout files (from `workout-export`) sent separately after the table (links inside a table often
   can't be clicked).
4. One line: if something changes mid-week (illness, less time), use
   `plan-adjust`; otherwise send the data and check-in when the week is done.

**intervals.icu calendar** (when the `intervals-icu` tools are available):
before planning, read `calendar` for the week and respect races, notes and
workouts the athlete added. After the athlete approves the week, push it with
`push_week` without asking again (one file per session: `.zwo` for indoor
cycling if exported, else `.fit`/`.erg`/`.mrc`; `.fit` for running), then say
what was pushed.
5. The one-line disclaimer from `coaching-safety`.
