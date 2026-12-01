# Output formats

## Zwift .zwo (cycling)
XML. Blocks used: `Warmup`/`Cooldown` (ramps), `SteadyState`, `Ramp`,
`IntervalsT` (repeat of two steady steps), `FreeRide` (open steps).
Power is a fraction of the FTP set in Zwift. Bands render as their midpoint.

## ERG / MRC (cycling)
Text "course" files: rows of `minutes <tab> value`.
- ERG: absolute watts, computed with `--ftp` at export time.
- MRC: percent of FTP; the app applies its own FTP.
Repeats are expanded; ramps are linear; steady bands use the midpoint.
Open/free steps are not allowed (every row needs a value).

## Garmin FIT workout (cycling, running)
Binary FIT file, type "workout": `file_id`, `workout`, then one
`workout_step` per step. Repeats become a "repeat until steps complete" step.
- Power: % FTP band (a single value gets ±2%); ramps become a band, since
  Garmin steps have no ramps. The device's FTP applies.
- Pace: speed band in m/s.
- HR: absolute bpm (stored as bpm + 100, per the FIT profile).
- `--outdoor`: efforts (`interval`, `steady`) keep a time duration; warm-up,
  cool-down and free steps are "open" (duration type 5: until the lap
  button); each recovery becomes a timed step for the planned rest plus an
  open "To start, lap when ready" step with the same target, inside the
  repeat. A file ending on a timed step gets an open "Ride/Run home" step.
  Step names carry the planned duration and the lap cue (31 bytes; the
  name is shortened, never the cue).
Checked with Garmin's official FIT SDK decoder (Python `garmin-fit-sdk`):
valid header/file CRCs, no decode errors (outdoor files: not yet run
through the SDK). Not yet tested on a physical device.
