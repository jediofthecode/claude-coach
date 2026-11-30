---
name: season-goals
description: Set the athlete's season: A/B/C races and other events, the training phases between them, and target metrics. Use after intake, when an event is added, moved or dropped, or when the season needs re-planning.
---

# season-goals

Builds the periodised frame the weekly loop works inside. It is a frame, not a
fixed plan: `weekly-plan` plans one week at a time, and the frame is reshaped
as the athlete's `adaptation` profile learns how they respond to training.

Read `athlete.yaml` first. If `health.cleared_by_doctor` is not `true`, build
the calendar but do not set training targets; say why.

## 1. Collect events

For each event get: name, date, sport, distance/elevation, and a target if
there is one (finish time, placing, "enjoy it"). Then ask the priority:

- **A** — the races the season is built around. Full taper and peak.
- **B** — important, trained through with a short taper.
- **C** — a training day with a number on. No taper; counts as a hard session.

Any number of A races is allowed. Non-race events (a big group ride, a
training camp, travel without a bike) go in as `constraint` entries.

## 2. Check the calendar

Warn, don't block:
- **Two A races less than 6–8 weeks apart**: there isn't time to recover,
  rebuild and peak again. Offer: downgrade one to B, or plan a "maintain
  peak" bridge between them (recovery week + short sharpening block).
- **B race inside an A taper** or within 10 days before an A race.
- **First A race less than 8 weeks away**: there's no room for a base phase;
  plan build → peak only and say so.
- **Constraints** (travel, illness, no-bike weeks) landing inside a peak or taper.

## 3. Build phases backwards from each A race

Work backwards from the A race date:

| Phase | Typical length | Purpose |
|---|---|---|
| Taper | 1–2 weeks | shed fatigue, keep intensity |
| Peak / specific | 2–3 weeks | race-specific efforts |
| Build | 6–9 weeks | threshold, VO2, race demands |
| Base | remaining time | aerobic volume, strength |
| Transition | 1–2 weeks after an A race | recovery, unstructured |

Inside base, build and peak, use load/recovery **blocks**. The block pattern
and taper lengths come from `adaptation` (see below); with no data, use the
defaults: blocks of **3 load weeks + 1 recovery week**, A-race taper 10–14
days, B-race taper **3–5 days**.

Between two A races: transition → short rebuild → second peak. Fit as many
3+1 blocks as the gap allows and say how many that is.

Place B races on the last day of a load week where possible, so the taper eats
into load days rather than recovery. C races replace a hard session that week.

## 4. Apply the athlete's adaptation profile

Read `adaptation` in `athlete.yaml`. For each setting use, in this order:
1. **athlete override** — the athlete's stated preference always wins;
   still mention it if the data disagrees.
2. **data** — a value `training-review` derived from the athlete's history.
3. **default** — the industry standard above.

Say which source each choice came from, e.g. "B-race taper 2 days (your
preference; your data suggests 3)".

## 5. Sport split (multi-sport athletes)

If the athlete does both sports, confirm `preferences.sport_split` (share of
training time, e.g. 70/30) and any cross-training focus. The split may differ
by phase (e.g. more running in winter base, mostly cycling before a cycling A
race); store per-phase splits on the phase (`sport_split`) when they differ.

## 6. Targets

Per phase, set at most two measurable targets where useful (e.g. FTP or
threshold pace, W/kg, long-ride duration). Base them on the working threshold
and the event demands. Never set a weight target unless the athlete asks.

## Output

1. A phase timeline table: phase, start, end, weeks, block pattern, events in it.
2. Calendar warnings from step 2, with the suggested fix.
3. The updated `season` section of `athlete.yaml` as a ```yaml block (whole
   section, not a diff).
4. One line: the weekly loop starts with `training-review` on the latest data,
   then `weekly-plan`.

## Re-planning

When an event is added, moved or dropped, or a constraint appears: keep
completed phases as they were, rebuild only from the current week forward,
and say what changed.
