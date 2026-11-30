---
name: running-zones
description: Compute and explain running training zones (Joe Friel): pace zones from threshold pace in min/km or min/mile, and heart-rate zones from LTHR. Use when setting, converting or explaining running intensities, or when running thresholds change.
---

# running-zones

Running intensities use Joe Friel's zones, the same family as the cycling HR
zones. Compute them with the script; never by hand.

```
python3 scripts/run_zones.py --threshold-pace <m:ss per km> [--units metric|imperial] [--lthr <bpm>] [--format json]
```

## Which numbers to use

- **Threshold pace** (per km): `working_threshold.running_threshold_pace_min_km`
  if set, otherwise `sports.running.metrics.threshold_pace_min_km`. Say which
  and when it was tested. Always pass it per km; `--units imperial` converts.
- **Units**: `athlete.units`: metric → min/km, imperial → min/mile. Every
  running pace shown to the athlete uses their unit.
- **LTHR**: `sports.running.metrics.threshold_hr` (running LTHR is usually
  higher than cycling LTHR; don't reuse the cycling one).
- **Nothing known**: RPE only, and suggest `fitness-assessment`.

## Zones (Friel)

| Zone | Pace (% of threshold pace time) | HR (% LTHR) | Use |
|---|---|---|---|
| Z1 | slower than 129% | < 85% | recovery |
| Z2 | 114–129% | 85–89% | easy and long runs |
| Z3 | 106–113% | 90–94% | tempo |
| Z4 | 99–105% | 95–99% | sub-threshold |
| Z5a | 97–100% | 100–102% | threshold |
| Z5b | 90–96% | 103–106% | VO2max intervals |
| Z5c | faster than 90% | > 106% | short fast reps, strides |

Zones are made contiguous (each starts 1 second faster than the previous
one); threshold pace itself is the slow end of Z5a.

## Trail and hills

Pace zones don't work on climbs, descents or technical trail. There, use HR
zones (or RPE when HR lags on short efforts) and say so in the session.
