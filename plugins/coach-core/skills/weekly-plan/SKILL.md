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
long Z2 broken into blocks (e.g. 10' on / 1' easy, or 20–30' blocks that
change cadence or power), or steady?" and include the answer in the profile
update. Until they answer, break it up (section 5).

If a ride next week is longer than about 2h30 and
`availability.indoor_max_minutes` is not set, ask once: "What's the longest
you'll ride indoors?" ("no limit" is an answer: leave it empty).

## 2. Place the week

From `season` and `adaptation.block_pattern`, work out:
- the phase (base / build / peak / taper / transition / maintenance) and
  its `focus`, if set;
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
- Session content comes from the phase and its `focus`: base = aerobic
  volume + some tempo / sweet spot; build = threshold and VO2, or what the
  focus names (e.g. FTP: sweet spot → threshold → VO2max across blocks);
  peak = race-specific efforts; maintenance = mostly Z2 with one quality
  session (`season-goals` section 3).
- Fit every session into that day's minutes. Drop the lowest-priority session
  before shortening a key one.
- Hand each session to the sport module for the details:
  `cycling-session` → `outdoor-ride`; running → a single workout (running
  sessions are the same indoors and outdoors). Terrain-dependent sessions
  (cycling intervals outdoors, running hill repeats) are reshaped to the
  athlete's `terrain` with `local-scouting`'s `fit_reps.py`. Workout files for any sport
  come from `workout-export`, in the formats in `preferences.workout_files`.

## 5. Cycling: ride it indoors or outdoors, same training effect

Every cycling session can be ridden indoors or outdoors, and the athlete
chooses on the day, usually by the weather. Whichever they choose, they get
the same training effect: that's the promise. The table always shows both
columns; a session gets a separate variant only where one side needs it,
and the variant can go either way.

- **The athlete's terrain decides** (`terrain` from intake,
  `local-scouting`), never a fixed rule: `outdoor-ride` checks each
  interval session against every segment they can reach that day.
- **Same workout both ways** when their terrain holds it as written: the
  Outdoor column gives where and the outdoor targets (NP, zones, outdoor
  FTP) and says no separate outdoor version is needed. Don't invent one.
- **Outdoor alternative** when it doesn't, e.g. 2×20' sweet spot for an
  athlete whose longest stretch is an 8'30 climb becomes 5×8' on that
  climb. With a 20' climb, a flat or rolling road they can ride 20' without
  stopping, the same session rides as written. Which stretches they can
  reach depends on the day (`when`).
- **Indoor variant** when the session is hard to ride inside: long steady
  rides. Outdoors 3h of Z2 is fine as one ride, the terrain keeps it
  interesting; indoors, the same power for hours with no change is mentally
  draining. Break it up, shaped by `preferences.indoor_z2_style`:
  - `intervals` (default if unknown): 10' Z2 / 1' easy, or 20–30' blocks
    that change something each block (upper/lower Z2, cadence 85 → 95 →
    75, a few short tempo lifts only if the plan has them).
  - `steady`: continuous Z2, if the athlete asked for it.
  The outdoor version stays the steady ride (NP target, climb cap).
- **Capped indoor version** when a ride is longer than
  `availability.indoor_max_minutes` (e.g. 4h prescribed, 3h max indoors).
  The outdoor ride stays as prescribed; the indoor version fits the cap and
  aims for the same work, not the same hours. Outdoors a long ride carries
  roughly 10–20% coasting (descents, junctions, stops) and indoors there is
  none, so a shorter ride with no coasting gives about the same work
  (general practice). Build it in this order:
  1. Keep every work block (tempo, sweet spot, intervals) as prescribed.
  2. Cut Z2 time to fit the cap.
  3. Move the remaining Z2 to its upper half (about 70–75% FTP, never
     above Z2), still broken up per `indoor_z2_style`.
  Check it with `stimulus.py <outdoor.json> <indoor.json> --indoor-max
  <cap>`: work unchanged, at least 85% of the outdoor load, within the cap.
  Never add tempo or extra intensity to make up the load. If it doesn't
  pass (e.g. 5h prescribed, 3h cap), say so and offer, in this order: ride
  it outdoors; move the long ride to a day the athlete can ride outside; or
  accept the shorter indoor ride as less load this week (don't make it up
  later). Coach notes: a capped ride trains the aerobic work but less of
  the time-in-the-saddle and fuelling a long event needs, so in build and
  peak for a long A event recommend the outdoor version when weather
  allows.
- **Same stimulus, checked.** A variant (either direction) must pass
  `workout-export`'s `stimulus.py` against the session as prescribed: same
  time in each work band (±10%), same intensity (±3% FTP), load within the
  limits (±10% for endurance rides). If it doesn't pass and can't be
  reworked, recommend the other side for that day and say why; never offer
  a variant that gives less (or more) than the plan.
- **Open-ride option for every Z2 session**: always add a line such as
  "or free ride in Zwift / outdoors: 2h at NP 200–215 W, HR under 145".
  Many athletes ride long Z2 as group or free rides in winter.
- **Files** via `workout-export` in the athlete's formats for the indoor
  workout; with Garmin (`fit` in their cycling formats), every session that
  can be ridden outside also gets `<indoor file name>_outdoor.fit`
  (`--outdoor`, outdoor FTP; the alternative if there is one, else the
  session itself): efforts timed, lap button for warm-up, getting back to
  the start and the way home (`workout-export` "Garmin outdoors").
- **Sessions block**: a session with an outdoor alternative carries it
  under `outdoor` (`main_set`, `minutes`, `files`), so the review compares
  against whichever version was ridden. An indoor variant of a steady ride
  is the indoor `main_set` (e.g. "18x10' Z2 / 1' easy"), with the outdoor
  `main_set` "3h Z2 steady". A capped indoor version is the same: indoor
  `main_set` and `minutes` (e.g. "3h upper Z2, 6x30'", 180), outdoor
  `main_set` and `minutes` ("4h Z2 steady", 240).
- **Coach notes** may say which version you'd pick if the weather allows;
  neither is required (except indoor-only days or no fitting terrain).
  Approving the week approves both.

On indoor-only days give only the indoor version (Outdoor column: "indoor
only" and why).

## Output

1. Two or three lines: phase and block week, planned load vs last week, and
   what changed because of the check-in or review.
2. The week as a table. **Default columns for every athlete:**

   | Day | Indoor workout (+ file) | Outdoor workout | Coach notes |
   |---|---|---|---|

   - **Day**: weekday and date. Rest days stay in the table.
   - **Indoor workout**: name, duration, structure with target watts/zones,
     and the file name if a file was made. Running: `—`.
   - **Outdoor workout**: always filled in. The outdoor alternative when
     the session has one; otherwise the outdoor targets with "same workout,
     no separate outdoor version needed" (or the steady outdoor ride when
     the indoor side is the variant). For running, the workout (paces in
     the athlete's unit: min/km or min/mile).
   - Show the whole week, every day, in this table: the athlete chooses
     from it during the week.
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
`push_week` without asking again, then say what was pushed. One event per
session, never two (two would double the planned load in intervals.icu):
cycling goes up as the indoor version (`.zwo` if exported, else
`.fit`/`.erg`/`.mrc`), with the outdoor alternative, when there is one, in
`other_version` so the athlete sees it on the calendar and can ask the
coach to swap on the day (`plan-adjust`); `.fit` for running.
5. The one-line disclaimer from `coaching-safety`.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).

## Week page

After saving a plan, a plan revision or a draft, render the week as a page
the athlete can look at on any device (`scripts/week_page.py`): each day with
its indoor and outdoor versions, priority and status (done, moved, missed,
today), planned vs done time, and a countdown to the next events.

```
python3 scripts/week_page.py --plan <plans/2026-W49.md> \
  --activities <week.json> --events <events.json> --out <pages/2026-W49.html>
```

- `--activities`: the week's activities (`activity_store.py list --since
  <monday> --until <sunday> --format json`); leave out when there are none.
- `--events`: the profile's `season.events` as a JSON list of `name`,
  `date`, `priority` (write it to a temporary file).
- With a coach workspace, write to `pages/<week>.html` in it (re-rendering
  overwrites it) and **link it** so the athlete can open it with one click:
  a markdown link to its absolute path as a `file://` URL, spaces and other
  special characters percent-encoded, e.g.
  `[Open your week](file:///Users/pat/Library/Mobile%20Documents/com~apple~CloudDocs/claude-coach/pages/2026-W49.html)`.
  Show the link, not only the path; in Claude Code, also offer to open it in
  their browser (`open` on macOS, `xdg-open` on Linux, `start` on Windows).
  Without a workspace (Claude.ai), write it to a file and
  give it to the athlete as a downloadable or viewable file.
- The page is a self-contained file: nothing is loaded from or sent to
  anywhere. Never publish it to a hosted or shared page unless the athlete
  asks: it holds their training and health-related data.
- The chat still gets the summary and the table; the page is for looking at
  later, not a replacement.
