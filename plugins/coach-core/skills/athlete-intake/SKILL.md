---
name: athlete-intake
description: Create or update the athlete's profile (athlete.yaml) for self-coaching in cycling and running. Use at the start of coaching, when no profile is available, or when goals, availability or fitness change.
---

# athlete-intake

Produces the athlete profile that every other coaching skill reads. The user
is an athlete coaching themselves: there is exactly one athlete per profile.

The profile format is defined in `references/profile-schema.md`. Follow it
exactly; other skills depend on the field names.

## 1. Find an existing profile

Before asking anything, look for a profile in this order:
0. The coach workspace (`coach-workspace`: `read-profile`), when local files
   are available.
1. A file the user attached or pasted (`athlete.yaml`, or any YAML matching the schema).
2. A profile already produced earlier in this conversation.

If one exists: summarise it in a few lines, flag stale fields (metrics tested
more than 8 weeks ago, goal date in the past), and ask only what changed. Then
go to step 4.

The profile is always the file; intervals.icu values are suggestions read in
step 3, never synced into it unasked.

## 2. Disclaimer and medical clearance

For a new athlete, start by showing the full disclaimer from
`coaching-safety`.


Ask one question before anything else:

> Have you been cleared by a doctor to do structured endurance training?

- **Yes** → set `health.cleared_by_doctor: true` and continue.
- **No / not sure** → set it to `false`. Say plainly that you can build the
  profile, but other skills will not prescribe training until they've seen a
  doctor. Recommend they do. Continue the intake if they want.

Do not ask about conditions, medications or injuries in detail. Clearance is
the only health gate.

## 3. Fast start: read before you ask

Most of the profile is already in the athlete's data. Read it first, then
ask the athlete to confirm, so setup takes a few minutes and the first week
can be planned today. Use whichever source is available:

- **intervals.icu tools** (Claude Code plugin, `intervals-icu`):
  `athlete_settings` for thresholds; `sync_activities` for the last 8 weeks
  (needs the workspace: `coach-workspace` `init` first); `calendar` from
  today to 12 months ahead, keeping entries whose category is `RACE_A`,
  `RACE_B` or `RACE_C` as candidate events with that priority.
- **Coach workspace with activities** (imported earlier, or an export in
  `data/` imported as in `coach-workspace`).
- **An attached intervals.icu CSV export** (Claude.ai): ask for one if the
  athlete has intervals.icu and none is attached; "no" is fine.

From activities, run `scripts/training_habits.py` (8 complete weeks):

```
python3 "<coach-workspace skill>/scripts/activity_store.py" list --since <8 weeks ago> --format json \
  | python3 scripts/training_habits.py --json -
python3 scripts/training_habits.py --csv activities.csv
```

It suggests hours per week, regular training days with their longest
session, indoor-only days, the cycling/running split and equipment hints
(power meter, trainer, HR, Zwift), and the FTP intervals.icu scored the
rides with (`ftp_on_rides`).

Show what you found in **one short block** and ask the athlete to confirm or
correct it in a single reply, e.g.:

> From your last 8 weeks and intervals.icu: cycling, about 6 h/week on Tue
> (1h, indoors), Thu (1h) and Sat (up to 3h30). FTP 265 W, threshold HR
> 168, max HR 186. Power meter, smart trainer, Zwift. On your calendar:
> Gran Fondo X on 13 June (A). Is that right, and is that the time you have
> going forward?

Rules:
- Everything read is a suggestion; write only what the athlete confirmed.
  History shows what they did, not what they have: ask whether the
  availability still holds.
- Confidence `low` (under 4 weeks with training): say how many weeks it's
  based on. Confidence `none` or no source: skip to step 4 and ask.
- intervals.icu has no test dates: ask roughly when the thresholds were
  last set; "don't know" leaves `*_tested_on` empty and in `gaps`.
- **FTP mismatch**: compare the `athlete_settings` FTP, the FTP the rides
  were scored with (`ftp_on_rides`) and the athlete's latest tested or
  working FTP (profile, or what they tell you). When the platform or ride
  FTP is **higher** than the tested or working one, flag it in the summary
  instead of only asking when it was set, e.g. "Your rides were scored
  with 308 W, but your last test says 288 W: your rides look easier and
  carry less load than they did." Ask which is current; if the lower one
  is, tell them to change it in intervals.icu (Settings → the sport's FTP)
  so load and IF are right from now on. A lower platform FTP is worth a
  mention too (it overstates load), but rarely matters as much. Rides keep
  the FTP they were scored with; only new rides change.
- Never mention body weight from the data. Use an indoor FTP only if the
  platform has one set and the athlete confirms it.
- Offer thresholds only for the athlete's own sports. intervals.icu fills
  every sport with the same LTHR and max HR by default: when running and
  cycling show identical values, say the running ones may be copied
  defaults and ask.
- Calendar races go into the profile's `goal` (the first A race) and on to
  `season-goals`; confirm names, dates and priorities there.

## 4. Ask only what's left, in short rounds

Ask in rounds of 2–4 questions, never one long questionnaire. Skip anything
the athlete already said or confirmed in step 3. Accept "don't know" for any
metric; never invent or estimate a number to fill a gap.

What the first week needs (always ask if still missing):
1. **Sports & goal**: which of cycling / running; experience level per sport;
   main goal (event name, date, distance/elevation, or a non-event goal such
   as "raise FTP"). Runners: road, trail or a mix (`sports.running.focus`).
   Both sports: the split of training time (e.g. 60/40, 70/30) and any
   cross-training focus (e.g. "running to stay fit through winter"); these
   can also be set later in `season-goals`.
2. **Availability**: hours per week; which days are available; longest
   session possible and on which day; days that must be indoor. Cyclists:
   "What's the longest you'll ride indoors?" (`availability.indoor_max_minutes`;
   only if lower than their longest day; "no limit" leaves it empty).
3. **Current metrics** (per sport, all optional):
   - cycling: FTP (W) and test date, max HR, threshold HR; then "Do you use
     a different FTP indoors?" Only record `indoor_ftp_w` if yes; otherwise
     one FTP covers both
   - running: threshold pace (min/km) or a recent race result, max HR, threshold HR
   - body weight (kg) only if the user offers it or wants W/kg

Can wait (ask only if not inferred, in one round, or leave for later):
4. **Equipment & platforms**: power meter, smart trainer, HR strap, Zwift,
   watch brand. Workout files per sport — Zwift (`zwo`), ERG/MRC for trainer
   apps, Garmin (`fit`) — in `preferences.workout_files`: default from the
   platforms (Zwift → `zwo`; a Garmin or other watch → `fit`) and say so;
   `workout-export` asks if it's unset.
5. **Preferences**: units (default metric). Leave
   `preferences.indoor_z2_style` unset: `weekly-plan` asks the first time
   it matters. Weekly table defaults to day / indoor / outdoor / coach
   notes; only ask if they want something else.

## 5. Validate

Before writing the profile:
- Goal date is in the future; at least 4 weeks away, otherwise flag that
  there is only time for a sharpen/taper, not a build.
- Weekly hours fit the available days (e.g. 15 h over 2 days → ask).
- Each listed sport has an experience level.
- Missing metrics are listed in `gaps`, never guessed.

## 6. Output

1. A short summary in prose: who, goal, weeks to go, availability, what is
   missing.
2. The profile, saved as in "Saving the profile" below (without a
   workspace: the whole file as one ```yaml block, never a diff). On
   Claude.ai, also say once: keep this file and attach it to future
   coaching chats, or put it in the files of a "Coach" Project.
3. Next: `season-goals` for the events (quick when step 3 found them), then
   the first week (`weekly-plan`). Terrain (`local-scouting`) and a test for
   missing thresholds (`fitness-assessment`) can come later: offer them once
   as follow-ups, don't hold up the first week for them.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).

## Safety notes

- `health.cleared_by_doctor: false` must be preserved exactly. Never flip it to
  true without the user saying so.
- Don't comment on body weight unless asked.
