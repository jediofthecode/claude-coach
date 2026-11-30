---
name: cycling-zones
description: Compute and explain cycling training zones: power from FTP (Coggan levels plus sweet spot), heart rate from LTHR or max HR, and RPE. Use when setting, converting or explaining cycling intensities, or when FTP or HR thresholds change.
---

# cycling-zones

Every cycling prescription is expressed through these zones. Compute them with
the script; never do the arithmetic by hand.

```
python3 scripts/zones.py --ftp <W> [--lthr <bpm>] [--max-hr <bpm>] [--weight <kg>] [--format json]
```

## Which numbers to use

- **FTP**: `working_threshold.cycling_ftp_w` if set, otherwise
  `sports.cycling.metrics.ftp_w`. Say which one and its date.
- **Indoor FTP**: if the profile has one (see "Which cycling FTP" in
  `athlete-intake/references/profile-schema.md`), run the script once per FTP
  and give two power tables, indoor and outdoor; HR zones are shared. Without
  one, a single table covers both.
- **Heart rate**: LTHR if known (Friel zones). If only max HR is known, the
  script gives approximate zones from % of max HR; label them approximate.
  Never estimate LTHR or max HR from age.
- **Nothing known**: use RPE only and suggest `fitness-assessment`.
- **W/kg**: only if the profile has a weight; don't comment on weight.

## Models

| Zone | Power (% FTP) | RPE | Typical use |
|---|---|---|---|
| Z1 | < 56 | 1–2 | recovery spins |
| Z2 | 56–75 | 2–3 | endurance base, long rides |
| Z3 | 76–90 | 4–5 | tempo, muscular endurance |
| SS | 84–97 | 5–6 | sweet spot (Hunter Allen / FasCat definition) |
| Z4 | 91–105 | 6–7 | threshold intervals |
| Z5 | 106–120 | 8–9 | VO2max intervals (3–8') |
| Z6 | 121–150 | 9–10 | anaerobic (30''–2') |
| Z7 | > 150 | 10 | sprints |

Zones are contiguous in watts (each starts 1 W above the previous top).
Sweet spot is a band across upper Z3 and lower Z4, not a separate zone.

## How zones are used in sessions

- **Indoor (ERG / structured)**: targets as % FTP or watts from the table
  (the indoor table when there is one).
- **Outdoor**: steady rides target **NP** within the zone, with a cap on
  climbs (e.g. Z2 ride: NP in upper Z2, climbs under the top of Z3). Intervals
  target average power for the rep.
- **No power meter**: HR zones, with a note that HR lags 1–3 minutes, so
  short intervals are paced by RPE and HR is only checked at the end.

## Output

When asked for zones: the script's markdown table(s), a one-line note on
which FTP/HR it used and when that was tested, and any approximation used.
