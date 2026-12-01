---
name: session-review
description: Review one completed session against its prescribed workout, rep by rep, and give the athlete feedback. Use after a session ("how did today go?", "review my ride/run").
---

# session-review

How well was today's session done, and what should the athlete take from it?
The comparison is done by `scripts/session_review.py`. Don't guess it from
summary numbers. The coach turns the result into feedback. Sport detail
(zones, what a family is for) comes from the athlete's `coach-<sport>`
skills.

Feedback that changes training (repeat a step, back off, see a doctor)
follows `coaching-safety`.

With a coach workspace (`coach-workspace`), the plan, the workout JSON and
the activity are on disk, and the review is saved (section 6). Without one
(Claude.ai), work from what's attached or pasted.

## 1. The prescribed session

- **With a workspace**: take the latest plan revision of that day's week
  (`plans/`). In its `Sessions` block, find the entry for that date and
  sport. The workout JSON sits next to its files in `workouts/<week>/`, or
  in `workouts/<week>.rN/` after an adjustment, as `<file stem>.json`. If
  the athlete rode outside and the session has an `outdoor` version, use
  that version's JSON. The activity's `indoor` flag or a "riding outside"
  adjustment note tells you which one they rode. So does the recording
  itself: an outdoor ride has speed, coasting and stops, and the script flags
  an outdoor-looking ride compared with endurance blocks.
- **Outdoors, with no separate outdoor file**: compare with what the plan's
  Outdoor column says, not the indoor file. An indoor-only variant (long Z2
  in 10' blocks) becomes one `steady` step: the planned minutes at the
  plan's outdoor target (Z2 is 56–75% FTP, judged on NP). Comparing an
  outdoor ride with indoor blocks makes every block look "cut short".
- **No JSON** (weeks planned before JSONs were kept, or Claude.ai): write
  the canonical workout JSON (`workout-export` `references/workout-schema.md`)
  from the plan's row or the athlete's description, and say the comparison
  uses a rebuilt workout.
- **Not a planned session**: there's nothing to compare reps with. Describe
  what the ride or run was (time in zone from the summary), and stop.

## 2. The recording, second by second

Use the first source that works:
1. **intervals.icu** (Claude Code, tools available): run `activity_streams`
   with the date and sport. If it lists several activities, ask which one,
   or pick it by the activity store's `source_id`. It saves the streams to a
   local file and returns the path.
2. **A .fit file**: the original kept next to the activity record in
   `activities/`, a file in `data/`, or one attached on Claude.ai. Convert it
   with `python3 scripts/fit_activity.py <file.fit> --streams > streams.json`.
3. **Only summaries** (a CSV export, a Strava-sourced activity): compare
   time, average power or NP, IF and load with the plan, and tell the athlete
   that a rep-by-rep check needs the `.fit` file.

## 3. Run the comparison

```
python3 scripts/session_review.py --workout <workout.json> --streams <streams.json> \
    --ftp <FTP> [--format json]
```

- `--ftp`: use the FTP the session was meant for: the indoor or outdoor FTP,
  as in `workout-export`. If the activity was ridden in ERG with a platform
  FTP that differs (`ftp_setting` on the activity record, or
  `athlete_settings`), every rep reads as over or under by that ratio. Say
  so, rather than blaming the athlete. Running pace and HR targets don't
  need it.
- The script places each rep where the recording matches it best, in order,
  so it also works outdoors with long or uneven rests (the lap button,
  riding back down the climb). Check the reps' `start` times look plausible.
  If they don't (e.g. a rep matched to a sprint for a sign), say the
  rep-level detail is unreliable and use the session totals.

## 4. Read the result

Per rep: `verdict` is one of `on_target`, `under`, `over`, `cut_short` or
`not_done`, with `in_band_pct`, `held_pct`, HR, and the rest before it.
Per set: `fade_pct` (last rep vs first), `hr_drift_bpm` and
`progression_ready`. Per session: planned vs recorded time, work in band,
NP / IF / TSS, and `decoupling_pct` for steady sessions of 60' or more. The
`flags` are facts, not feedback.

How to interpret them:
- **Progression** (Cusick): `progression_ready` means every rep was on
  target and the last held about the same as the first. Next time in this
  family, the athlete moves up a step. A fade over 3% or an `under` rep means
  they repeat the step. `training-review` records progressions in the
  profile; this skill doesn't.
- **Over target in every rep, with RPE that felt easy**: the working
  threshold may be low. Mention it, and leave it to `training-review` and
  `fitness-assessment`. Don't change zones here.
- **Cut short or not done**: ask why before judging (legs, time, traffic,
  technical, motivation). Illness, pain or other symptoms go to
  `coaching-safety`.
- **HR drift / decoupling** (Friel; under 5% is good aerobic endurance):
  heat, fuelling, hydration, poor sleep and early-base fitness all raise it.
  It is context, never a diagnosis.
- **Outdoors**: power varies with terrain, so judge on the mean and time in
  band, not single seconds. A rest longer than planned is fine. A rest
  shorter than planned is only worth a word if the next reps suffered.
- **Running**: pace on hills, trails or with poor GPS misleads. Use HR and
  effort there.
- If the athlete hasn't said how it felt, ask for RPE (1–10) in one line. A
  session on target at RPE 9 means something different from one at RPE 6.

## 5. Feedback to the athlete

You are their coach talking to them, not a report:
1. **One line**: how it went ("Done as written, all three reps right on
   target.").
2. **What went well**, specific to the numbers (even pacing, the last rep as
   strong as the first, cadence held).
3. **At most two or three things to do differently**, each one concrete:
   "start rep 1 at 265 W, not 290", "take the full 5' rest", "eat 60 g/h on
   rides over 2 h". Nothing to change: say so.
4. **What it means next**: a progression step next time, the same step
   again, or nothing changes. If the session points to changing the rest of
   the week (very tired, something hurts), offer `plan-adjust`. Don't
   re-plan here, and never add missed reps elsewhere.

Show the script's table under the feedback when the athlete wants the
detail, or for interval sessions. Keep it to the feedback for an easy ride.

## 6. Save the review

**With a coach workspace**: save it with
`coach_workspace.py new-entry sessions --date <session date> <file>`. A
second session on the same day becomes `.r2`. Use the format in
`coach-workspace` `references/entry-formats.md`. `training-review` reads
these notes for the week. This skill never changes `athlete.yaml`.

**Without a workspace**: nothing to save. The feedback stays in the chat.
