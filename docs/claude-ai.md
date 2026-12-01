# Claude.ai (web, desktop, mobile)

The same coaching as in Claude Code, with a bit more copy and paste: you
keep your profile (`athlete.yaml`) and attach it, and you attach your data
each week.

## Install

1. Download the skill zips from the latest release (`dist/skills/*.zip`).
2. In Claude.ai, open **Settings → Capabilities → Skills** and upload each zip
   you need: all `coach-core` skills plus the skills for your sport(s).
3. Optional but recommended: create a **Project** called "Coach" and add your
   `athlete.yaml` to its files, so every coaching chat starts with your
   profile.

Each zip is self-contained (shared scripts are bundled in).

## Setup (once, 5–10 minutes)

Ask in plain language; the right skill loads on its own.

1. **Profile** — attach an intervals.icu activities CSV export (8+ weeks) if
   you have one, and say "Set me up for coaching." The coach shows the
   disclaimer and asks about doctor clearance, then reads your usual training
   days, hours and equipment from the export and asks you to confirm them,
   so it only asks what the data can't tell (goal, experience, thresholds).
   You get `athlete.yaml`: **keep this file** and attach it to future
   coaching chats.
2. **Season** — "Plan my season: Gran Fondo X on 13 June is my A race…"
   Then ask for your first week.

Later, when you like:
- **Terrain** — "Here are the climbs near me…" (names and durations only —
  never your address or GPS coordinates), so outdoor sessions fit your roads.
- **Thresholds** — if FTP, threshold pace or LTHR are missing or old,
  "Which test should I do?"

Each step updates `athlete.yaml`; always save the latest version.

## Every week

1. Export your recent activities from intervals.icu as CSV (8+ weeks is
   best), or attach `.fit` files.
2. Attach the CSV and `athlete.yaml`, and say how next week looks and how you
   feel, e.g. *"Here's my data. Next week: Tue/Wed 1h30, Fri 3h, Sat free.
   Feeling 3/5, slept badly."*
3. You get a short summary (phase, block week, load vs last week, what
   changed), the week as a table (**Day | Indoor | Outdoor | Coach notes**)
   and workout files for your platforms.
4. Save the updated `athlete.yaml` if it changed.

**During the week:** "I woke up sick" / "Only 45 minutes today" re-plans the
remaining days.

**Any time:** "Where am I?" for a status overview.
