---
name: cycling-session
description: Choose and design cycling sessions from the session library, at the right step of each progression, for the current phase and the athlete's needs. Use when weekly-plan or plan-adjust needs the content of a cycling session.
---

# cycling-session

Sessions come from a library of session families, each with a progression
ladder (`references/session-library.md`). Prescriptions follow published
coaching practice, mainly Tim Cusick's time-in-zone progression, not the
preferences of whoever wrote this skill. Where a rule is general practice
rather than from a named source, the library says so.

Intensities use `cycling-zones` (Coggan levels, sweet spot 84–97% FTP).

## 1. Decide what the week needs

From `weekly-plan`: phase, block week, number of key sessions, minutes per day.
From the profile: A-race demands (`season.events`), `progressions`,
`terrain`, and limiters noted by `training-review`.

**Intensity distribution by phase** (by session count):

| Phase | Distribution | Key sessions |
|---|---|---|
| Early base | high volume, mostly easy | long ride + 1 tempo/sweet spot |
| Mid–late base | pyramidal: most sessions easy, ~25–35% tempo/sweet spot, rare Z4+ | 2 tempo/SS (+ threshold late base) |
| Build | pyramidal, adding threshold and VO2 | threshold + SS/VO2 + long ride |
| Peak (last 3–5 weeks before an A race) | polarized: ~80% easy, ~20% hard; hard = VO2 / race-specific | 1–2 hard + long easy ride |
| Taper | volume down, short sharp efforts kept | openers |

Pyramidal → polarized follows Tim Cusick ("high volume to pyramid, then
polarized to peak") and Filipas et al. 2022 (pyramidal followed by polarized
gave the largest improvements; well-trained runners). Polarized phases longer
than ~8–10 weeks risk stagnation (Cusick).

**Event-specific needs** (from the A race):
- Long climbs / gran fondo: sweet spot and threshold volume, long rides with
  climbing, low-cadence strength work on climbs in build.
- Punchy / short climbs / racing: VO2 and 30/15s, over-unders in build/peak.
- Very long events: long-ride progression and fuelling practice.

## 2. Pick the family and the step

- For each key session, pick a family (library) that fits the phase and need.
- Use the athlete's current step for that family from `progressions` in
  `athlete.yaml`. No entry yet: start at step 1, or step 2 for an
  advanced athlete.
- **Progress one step** only if the last session of that family was
  completed with the last interval at about the same power as the first
  (within ~3%) and RPE at or below the family's target. Otherwise repeat the
  step. Two failed attempts: drop one step and check fatigue.
- **Recovery weeks**: go back 1–2 steps and shorten; no new steps.
- **After a break of 2+ weeks**: drop 2 steps (see `coaching-safety`).
- Time in zone progresses first, intensity second (Cusick).

## 3. Fit it to the day

- Total duration must fit the day's minutes. Shorten warm-up, cool-down and
  Z2 filler first; never cut the main set below its step.
- If the step doesn't fit, use a lower step that does and keep the ladder
  position unchanged.

## 4. Write the session

For each session produce:
1. **Name and purpose** (one line), family and step (e.g. "Sweet spot, step 4: 3×15").
2. **Indoor version** as canonical workout JSON for `workout-export`
   (warm-up, main set, cool-down; % FTP targets; cadence where it matters).
   Endurance and recovery rides skip the warm-up and cool-down: they start
   in Z2, the first block at its low end (`references/session-library.md`).
   Long Z2 indoors is an indoor variant, broken up so hours on the trainer
   stay bearable (10' Z2 / 1' easy, or 20–30' blocks changing cadence or
   power within Z2), per `preferences.indoor_z2_style`; same stimulus as the
   steady ride (`stimulus.py`). A ride longer than
   `availability.indoor_max_minutes` gets a capped indoor version: same
   work, less Z2 at its upper end (`weekly-plan` section 5). Always add the
   open-ride option (`weekly-plan`).
3. **Outdoors** via `outdoor-ride`: the same workout with outdoor targets,
   the steady ride for long Z2 (the indoor side is the variant), or, for
   sessions hard to ride outside (long sweet-spot or threshold blocks), an
   alternative fitted to the terrain with the same training stimulus (e.g.
   3×12' → 4×8'30 on an 8'30 climb).
4. **Coach notes**: priority (key / supporting / optional), what to record
   (power of first and last rep, RPE), fuelling for sessions over 90 min.

After the session is done, `training-review` updates `progressions` with the
result (completed / repeated / failed).
