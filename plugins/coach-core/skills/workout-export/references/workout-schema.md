# Canonical workout JSON

```json
{
  "name": "Z2 6x10",
  "file_name": "W49_Tue_Z2_6x10",
  "sport": "cycling",
  "description": "Endurance broken into 10-minute blocks.",
  "steps": [
    {"type": "warmup", "duration_s": 720, "target": {"type": "power_pct", "from": 0.45, "to": 0.68}},
    {"type": "repeat", "count": 6, "steps": [
      {"type": "interval", "duration_s": 600, "target": {"type": "power_pct", "value": 0.72}, "cadence": 90},
      {"type": "recovery", "duration_s": 60, "target": {"type": "power_pct", "value": 0.52}}
    ]},
    {"type": "cooldown", "duration_s": 720, "target": {"type": "power_pct", "from": 0.6, "to": 0.4}}
  ]
}
```

| Field | Values |
|---|---|
| `sport` | `cycling` or `running` |
| `name` | shown in the app/device (FIT keeps the first 31 bytes) |
| `file_name` | optional; output file name without extension |
| `steps[].type` | `warmup`, `steady`, `interval`, `recovery`, `cooldown`, `free`, `repeat` |
| `steps[].duration_s` | seconds (all steps except `repeat`) |
| `steps[].target` | optional; omit for an open step |
| `steps[].cadence` | optional rpm (Zwift only) |
| `steps[].note` | optional on-screen message (Zwift only) |
| `steps[].name` | optional step name (Garmin); keep it short, e.g. `SST`: outdoor files add the duration and the lap cue |
| `repeat` | `count` + `steps`; no nesting |

Targets:

| `target.type` | Fields | Sports |
|---|---|---|
| `power_pct` | `value`, or `low`/`high` band, or `from`/`to` ramp (fractions of FTP) | cycling |
| `pace` | `low_s_per_km`, `high_s_per_km` (e.g. 300 and 290 = 5:00–4:50/km) | running (FIT) |
| `hr` | `low_bpm`, `high_bpm` | both (FIT) |
