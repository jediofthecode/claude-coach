---
name: workout-export
description: Turn a planned session into workout files for the athlete's platforms: Zwift (.zwo), ERG/MRC for trainer apps, and Garmin (.fit) for cycling and running. Use whenever a plan or session needs downloadable workout files.
---

# workout-export

One workout description, several file formats. Sessions are written once in
the canonical JSON format (`references/workout-schema.md`), then rendered by
`scripts/workout_export.py`. Never hand-write workout files.

## 1. Pick the formats

Use `preferences.workout_files` from `athlete.yaml`, per sport. If it isn't
set, ask once and include the answer in the profile update:

| Format | Sports | Used by | Notes |
|---|---|---|---|
| `zwo` | cycling | Zwift | % FTP; Zwift uses the FTP set in Zwift |
| `erg` | cycling | TrainerDay, Golden Cheetah, many trainer apps | absolute watts; needs the working FTP |
| `mrc` | cycling | same apps as ERG | % FTP; the app applies its own FTP |
| `fit` | cycling, running | Garmin devices | power as % FTP; running pace or HR |

Details and limits of each format: `references/formats.md`.

## 2. Write the workout JSON

- One JSON per session. Keep it next to the rendered files as
  `<file_name>.json` (in a workspace: `workouts/<week>/`): `session-review`
  compares the recording with it.
- Name files `W<week>_<Day>_<Short_name>` via
  `file_name` (e.g. `W49_Tue_Z2_6x10`) so they match the weekly table.
- Cycling targets: `power_pct` (fraction of FTP). Running targets: `pace`
  (s/km range) or `hr` (bpm range). Open steps have no target.
- Use `repeat` for interval sets; a repeat of exactly two steady steps
  becomes one compact `IntervalsT` block in Zwift.
- Ramps use `from`/`to`; steady efforts use `value` or a `low`/`high` band.

## 3. Render

```
python3 scripts/workout_export.py <workout.json> --format zwo --format fit --ftp <working FTP> --out <dir>
```

- Pass `--ftp` with the working FTP whenever `erg` is requested. Indoor
  sessions (everything in the indoor column, and always `zwo` / `erg` /
  `mrc`) use the indoor FTP if the profile has one; outdoor sessions use the
  outdoor FTP ("Which cycling FTP" in
  `athlete-intake/references/profile-schema.md`).
- **Variants** of a cycling session (an outdoor alternative from
  `outdoor-ride`, or an indoor variant such as long Z2 in blocks): first
  check the variant gives the same stimulus as the session as prescribed,
  `python3 scripts/stimulus.py <prescribed.json> <variant.json>` (time in
  each work band within 10%, intensity within 3% FTP, load within limits).
  A capped indoor version of a ride longer than the athlete's indoor cap
  (`weekly-plan` section 5) is checked with the outdoor ride as reference
  and `--indoor-max <availability.indoor_max_minutes>`: same work, at least
  85% of the load, within the cap.
  Zwift/ERG/MRC are indoor only.
- **Garmin outdoors** (`--outdoor`): outside, the athlete can't be at the
  start of the climb when a warm-up timer runs out, so for Garmin users
  every cycling session that can be ridden outside also gets
  `<indoor file name>_outdoor.fit`, rendered with `--outdoor` and the
  outdoor FTP: from the outdoor alternative when there is one, otherwise
  from the session as prescribed (a long Z2 ride: the steady outdoor ride,
  not the indoor blocks). Running `.fit` files always use `--outdoor`,
  except treadmill sessions. In these files the efforts stay timed (they
  are the training) and the steps around them wait for the lap button:
  warm-up until the start ("Warm up ~15', lap at start"), each rest timed
  for the planned minimum then "To start, lap when ready", cool-down / home.
  A file that ends on a timed step gets "Ride home, lap to end". Indoor
  `.fit` files stay fully timed.
- On error, fix the JSON. Don't switch to writing the file by hand.
- Send the files to the athlete after the weekly table, not inside it.

## 4. Tell the athlete what to check

One line per format they use, only the first time or when it matters:
- **Zwift / MRC / Garmin power**: the file uses % of FTP, so the FTP set in
  that app or device must match the working FTP (say the number; the indoor
  FTP for Zwift and trainer apps when the athlete has one).
- **ERG**: watts are fixed at export time for FTP = N; re-export if FTP changes.
- **Garmin**: the file is a standard FIT workout. How to load it depends on
  the device (e.g. copying to the device over USB); point them to their
  device's manual rather than guessing.
- **Garmin outdoors** (first time): press lap to start each effort when
  you're at the start of the climb or stretch; efforts and the minimum rest
  run on their own, and the device waits for lap before the next one.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).
