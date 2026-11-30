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

If `source.type` is `intervals.icu`, say that syncing from intervals.icu is
not supported yet and work from the fields in the file.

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

## 3. Interview in short rounds

Ask in rounds of 2–4 questions, never one long questionnaire. Skip anything
the user already said. Accept "don't know" for any metric; never invent or
estimate a number to fill a gap.

1. **Sports & goal**: which of cycling / running; experience level per sport;
   main goal (event name, date, distance/elevation, or a non-event goal such
   as "raise FTP"). Runners: road, trail or a mix (`sports.running.focus`).
   Both sports: the split of training time (e.g. 60/40, 70/30) and any
   cross-training focus (e.g. "running to stay fit through winter"); these
   can also be set later in `season-goals`.
2. **Availability**: hours per week; which days are available; longest
   session possible and on which day; days that must be indoor.
3. **Current metrics** (per sport, all optional). If the intervals.icu tools
   are available, read `athlete_settings` first and offer its values as
   suggestions; the athlete confirms each one:
   - cycling: FTP (W) and test date, max HR, threshold HR; then "Do you use
     a different FTP indoors?" Only record `indoor_ftp_w` if yes; otherwise
     one FTP covers both
   - running: threshold pace (min/km) or a recent race result, max HR, threshold HR
   - body weight (kg) only if the user offers it or wants W/kg
4. **Equipment & platforms**: power meter, smart trainer, HR strap, Zwift,
   watch brand. Then: which workout files they want per sport — Zwift
   (`zwo`), ERG/MRC for trainer apps, Garmin (`fit`) — stored in
   `preferences.workout_files`.
5. **Preferences**: units (default metric); cyclists: indoors, long Z2
   broken into intervals or steady blocks? Weekly table defaults to
   day / indoor / outdoor / coach notes; only ask if they want something else.

## 4. Validate

Before writing the profile:
- Goal date is in the future; at least 4 weeks away, otherwise flag that
  there is only time for a sharpen/taper, not a build.
- Weekly hours fit the available days (e.g. 15 h over 2 days → ask).
- Each listed sport has an experience level.
- Missing metrics are listed in `gaps`, never guessed.

## 5. Output

1. A short summary in prose: who, goal, weeks to go, availability, what is
   missing.
2. The complete profile as a single ```yaml block, ready to save as
   `athlete.yaml`. Always output the whole file, not a diff.
3. With a coach workspace: save it there (`write-profile`) and say where.
   Without one: one line telling the user to keep this file and attach it in
   future coaching chats.
4. If `gaps` lists missing metrics, suggest running `fitness-assessment` next.
   Otherwise suggest `season-plan`.

## Safety notes

- `health.cleared_by_doctor: false` must be preserved exactly. Never flip it to
  true without the user saying so.
- Don't comment on body weight unless asked.
