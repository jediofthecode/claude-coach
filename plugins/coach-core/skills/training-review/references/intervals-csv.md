# intervals.icu activities CSV

Checked against a real export (Nov 2026, 13 columns):

| Header | Unit / format | Notes |
|---|---|---|
| id | string | intervals.icu activity id |
| Type | `Ride`, `VirtualRide`, `Run`, `WeightTraining`, … | `Virtual*` = indoor |
| Date | `YYYY-MM-DDTHH:MM:SS`, local time | |
| Distance | metres (float) | empty for strength sessions |
| Moving Time | seconds | |
| Name | text | may contain quotes and emoji |
| Avg HR | bpm | |
| Norm Power | W | cycling only |
| Intensity | **percent** (75.6 = IF 0.756) | relative to the platform FTP below |
| Load | intervals.icu training load | |
| FTP | W | the FTP *set in intervals.icu* at the time, not necessarily a test |
| Weight | kg | |
| W' | J | often empty |

The column set can differ between exports, so `scripts/intervals_csv.py`
matches headers by name and reports any it ignores.

## Gotcha: platform FTP vs working FTP

Intensity and Load are computed from the FTP set in intervals.icu. If that
differs from the athlete's working threshold in `athlete.yaml`, IF and load are
off by the same ratio. Always compare the two and say so in the review
(e.g. platform 308 W vs working 295 W → IF understated by ~4%). Compare
indoor rides (`VirtualRide`) with the indoor working FTP when the athlete has
one.

## Derived fields (from `scripts/intervals_csv.py`)

| Field | Meaning |
|---|---|
| `weeks[].kind` | `load`, `recovery` (complete week < 80% of the window's median week), `in_progress`, or null if fewer than 3 complete weeks |
| `weeks[].vs_previous_load_week_pct` | change vs the previous **load** week; recovery weeks are skipped |
| `weeks[].spike` / `load_spikes` | load week > 10% above the previous load week |
| `block` | pattern, last recovery week, load weeks since, `recovery_due` |
| `load_trend` | last load week vs the one before |

The recovery-week threshold is a heuristic. A planned recovery week that wasn't
actually lighter will be read as a load week, which is the point: the data
shows what happened, not what was planned.
