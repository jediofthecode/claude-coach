---
name: season-goals
description: Set the athlete's goal and periodise around it: an event, a target like FTP, or staying fit through winter. Use after intake, when goals or events change, or to re-plan.
---

# season-goals

Builds the periodised frame the weekly loop works inside. It is a frame, not a
fixed plan: `weekly-plan` plans one week at a time, and the frame is reshaped
as the athlete's `adaptation` profile learns how they respond to training.

**The athlete decides the goal and how far ahead to plan.** A season does not
have to be a full year of races: "a winter plan to stay in shape", "raise my
FTP", "get back into it after a break" or "ride 200 km in one go" are all
goals the coach periodises around. Never push for events or a season-long
calendar the athlete didn't ask for; offer to add them later.

Read `athlete.yaml` first. If `health.cleared_by_doctor` is not `true`, build
the calendar but do not set training targets; say why.

## 0. Start from the goal

Ask, in their words, what they want from this period, and for how long
(only if they haven't said). Then file it as one `goal.type`:

- **event**: a race or big ride on a date (step 1).
- **performance**: improve an ability, with or without a date: FTP or
  threshold pace, W/kg, climbing, sprint, a time on a known climb or course.
- **general**: fitness without a number: stay in shape over winter, build
  consistency, come back after a break, enjoy riding more.

Set the **horizon**: the end date of the last phase. Event goals end at the
event (plus a transition). Without an event, use what the athlete said
("until March"), else 8–12 weeks, then review and set the next goal. A
performance goal with no date ends in a test. Several goals can stack (a
winter maintenance block now, a spring event added later): plan the first,
leave room for the next.

## 1. Collect events (if any)

Only the events the athlete has or wants; none is fine. For each event get: name, date, sport, distance/elevation, and a target if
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

## 3. Build the phases

Periodise around the goal type. Every plan uses load/recovery **blocks**
(below); what changes is the order of phases and what each block trains.

### Event goal: backwards from each A race

Work backwards from the A race date:

| Phase | Typical length | Purpose |
|---|---|---|
| Taper | 1–2 weeks | shed fatigue, keep intensity |
| Peak / specific | 2–3 weeks | race-specific efforts |
| Build | 6–9 weeks | threshold, VO2, race demands |
| Base | remaining time | aerobic volume, strength |
| Transition | 1–2 weeks after an A race | recovery, unstructured |

### Performance goal (no event): forwards, ending in a test

- If the aerobic base is thin (little Z2 volume in the last 8 weeks, or back
  from a break): a short **base** first (3–6 weeks).
- Then **build** blocks aimed at the ability, progressing within and across
  blocks (`focus` on the phase), e.g. FTP: sweet spot → threshold → VO2max
  (Coggan, Allen; Rønnestad for VO2max intervals); threshold pace: tempo →
  threshold → VO2max (Daniels); climbing: long sweet spot/threshold climbs
  and low-cadence work.
- Retest at the end of every 1–2 blocks, in the recovery week
  (`fitness-assessment`), and set the next block from the result. No peak
  or taper: a short freshen-up (2–4 easier days) before the final test is
  enough.

### General goal: maintenance or comeback

- **Maintenance** ("stay in shape over winter"): `maintenance` phases in
  blocks (3+1, or 2+1 when time is short), mostly Z2 with one quality
  session a week to hold the top end (sweet spot or short VO2max), and
  room to move sessions around. Volume follows the athlete's time, not a
  ramp; no tests needed unless they want one.
- **Comeback** (after a break, illness or a busy period): `base` starting at
  60–70% of their usual load, building no faster than `coaching-safety`
  allows, intensity reintroduced after 2–3 weeks.
- **Consistency / enjoyment**: like maintenance, sessions they like, a
  target in sessions per week rather than load.

### Blocks

Inside every phase except taper and transition, use load/recovery **blocks**. The block pattern
and taper lengths come from `adaptation` (see below); with no data, use the
defaults: blocks of **3 load weeks + 1 recovery week**, A-race taper 10–14
days, B-race taper **3–5 days**.

Between two A races (event goals): transition → short rebuild → second peak. Fit as many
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
threshold pace, W/kg, long-ride duration, sessions per week). Base them on
the working threshold and the goal: a performance goal's own number (e.g.
"FTP 300 W by 14 Mar"), realistic for the time (as general practice, a few
percent of FTP per 8–12-week build for a trained athlete; more after a break
or for a newer one); a general goal may need none. Never set a weight target unless the athlete asks.

## Output

1. The goal in one line, and the horizon (when it ends or is reviewed).
2. A phase timeline table: phase, start, end, weeks, block pattern, focus,
   events in it.
3. Calendar warnings from step 2, with the suggested fix.
4. The updated `goal` and `season` sections of `athlete.yaml` (whole
   sections, not a diff), saved as in "Saving the profile" below.
5. One line: the weekly loop starts with `training-review` on the latest data,
   then `weekly-plan`.

## Saving the profile

When this changed `athlete.yaml` (do this last, after everything above):
- **With a coach workspace**: save it with `write-profile` (`coach-workspace`)
  and say so in one line. The athlete has nothing to save.
- **Without one** (Claude.ai, attached `athlete.yaml`): output the whole
  updated file as one ```yaml block, never just the changed sections, and
  make this the last line of the reply:
  ⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too).

## Re-planning

When an event is added, moved or dropped, or a constraint appears: keep
completed phases as they were, rebuild only from the current week forward,
and say what changed. When the horizon is reached (or a performance goal's
test is done), review it with the athlete and ask what's next: the same
goal again, a new one, or an event.
