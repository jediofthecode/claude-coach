---
name: local-scouting
description: Build the athlete's local terrain profile (climbs, hills, flats, loops near home) so outdoor sessions are shaped to real roads and trails, for cycling and running. Use when setting up outdoor training, when the athlete describes their local routes, or when an outdoor session doesn't fit the terrain.
---

# local-scouting

Outdoor sessions only work where the terrain allows them: a rep can't be
longer than the climb, and a tempo block needs road without lights or
roundabouts. This skill records what the athlete has near them, so every
outdoor session can be reshaped to fit (`scripts/fit_reps.py`).

The athlete defines their terrain. Claude helps fill in numbers, never
invents segments.

## 1. Ask what they have

In short rounds, per sport they do outdoors:
- **Climbs / hills**: name (their own label is fine), length, average
  gradient, how long it takes them at a given effort if they know it
  (e.g. "8'30 at threshold", "about 6' all out"), how they get back down.
- **Flats**: stretches with no lights or junctions, and for how long they can
  ride/run uninterrupted.
- **Rolling roads / loops / trails**: what kind of efforts fit, and for how
  long a steady effort holds without stopping (`uninterrupted_min`).

Climbs, flats, rolling roads and loops all count as places for intervals;
record whatever the athlete has (some live where it's all rolling, others
on long flats).
- **Reach**: minutes from home, and when it's practical (`when`: any day,
  weekdays, weekends, or specific days). This sets the longest interval the
  athlete can ride outdoors on each day, e.g. 8'30 climb repeats on
  weekdays but 30' climbs or a long flat at weekends.
- **Limits**: traffic, lights, unsafe descents, surfaces.

For a named public climb, a web search can fill in length and gradient;
say where the numbers came from.

## 2. Estimate durations (cycling)

When the athlete doesn't know how long a climb takes at a target power:

```
python3 scripts/climb_time.py --length-km <km> --gradient <%> --rider-kg <kg> --power <W> [--power <W> ...]
```

Use target powers from `cycling-zones` (sweet spot, threshold, VO2). It is a
physics estimate: label it, and replace it with ridden times as soon as the
athlete reports them. For running hills, ask for or measure actual times;
don't estimate.

## 3. Classify what each segment can host

From the duration at each effort (for flats, rolling roads and loops,
`uninterrupted_min`), list the
families it suits, using the minimum useful rep lengths in `fit_reps.py`
(e.g. sweet spot and threshold ≥ 8', VO2 ≥ 3', tempo ≥ 10', running hill
repeats ≥ 30"), and the longest rep it holds as written. This is what
decides, session by session, whether the athlete rides a workout outdoors
as written or gets an outdoor alternative (`outdoor-ride`).

## Privacy

The profile is a file people keep and may share. Store segment names,
lengths, gradients and "minutes from home" only. **Never store a home
address, GPS coordinates or exact routes.**

## Output

1. Table: segment, type, length / gradient, duration at key efforts
   (ridden or estimated), suits, when reachable.
2. The updated `terrain` section of `athlete.yaml`, saved as in "Saving
   the profile" below.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).
