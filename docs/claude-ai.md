# Claude.ai (web, desktop, mobile)

The same coaching as in Claude Code, with a bit more copy and paste: one
upload, your profile (`athlete.yaml`) kept as a file, and your data attached
each week. Works on every plan, Free included.

## Install (once, about 3 minutes)

Get `claude-coach.zip` from the latest release, or build it from a clone with
`python3 build.py zip` (it lands in `dist/claude-ai/`).

1. **Turn on code execution.** **Settings → Capabilities → Code execution and
   file creation** (on by default on Free and personal paid plans). The coach
   runs its scripts and makes your workout files with it.
2. **Upload the coach.** **Customize → Skills → + → Create skill → Upload a
   skill**, and upload `claude-coach.zip`. It is one skill that holds the
   whole coach (cycling and running).
3. **Start.** In a new chat, attach your intervals.icu activities CSV and say
   **"Set me up for coaching"** (setup below).

The Claude Code extras (intervals.icu connection, workspace, Sunday run)
don't run on Claude.ai.

**Optional: a "Coach" Project** (if your plan has Projects). New project →
paste `coach-project/project-instructions.md` into its instructions, and keep
your `athlete.yaml` in its files so you don't attach it every week.

**On a paid plan you can upload a plugin instead** of `claude-coach.zip`:
**Customize → Plugins → Add → Upload plugin**, with the bundle for your
sport(s): `coach-cycling-bundle.zip`, `coach-running-bundle.zip` or
`coach-all-bundle.zip`. Use one coach upload only: the plugin or the skill,
not both.

**Keeping the profile current.** There is no workspace on Claude.ai, so the
coach can't save files for you. Whenever your profile changes, the reply
ends with *"⬇ Save this athlete.yaml; it replaces your old one"*: download
it and keep it to attach next time (or replace the file in your Project).

**Updating.** Upload the new zip the same way; if the old version is still
listed afterwards, remove it so only one coach is on.

## Setup (once, 5–10 minutes)

Ask in plain language; the right skill loads on its own.

1. **Profile** — attach an intervals.icu activities CSV export (8+ weeks) if
   you have one, and say "Set me up for coaching." The coach shows the
   disclaimer and asks about doctor clearance, then reads your usual training
   days, hours and equipment from the export and asks you to confirm them,
   so it only asks what the data can't tell (goal, experience, thresholds).
   You get `athlete.yaml`: keep it and attach it to future coaching chats
   (or add it to your Coach Project's files).
2. **Season** — "Plan my season: Gran Fondo X on 13 June is my A race…"
   Then ask for your first week.

Later, when you like:
- **Terrain** — "Here are the climbs near me…" (names and durations only —
  never your address or GPS coordinates), so outdoor sessions fit your roads.
- **Thresholds** — if FTP, threshold pace or LTHR are missing or old,
  "Which test should I do?"

Each step updates `athlete.yaml`; when the reply ends with ⬇ Save, replace your copy.

## Every week

1. Export your recent activities from intervals.icu as CSV (8+ weeks is
   best), or attach `.fit` files.
2. In a new chat (or your Coach Project), attach the CSV and `athlete.yaml`
   (unless it's in the Project), and say how next week looks and how you
   feel, e.g. *"Here's my data. Next week: Tue/Wed 1h30, Fri 3h, Sat free.
   Feeling 3/5, slept badly."*
3. You get a short summary (phase, block week, load vs last week, what
   changed), the week as a table (**Day | Indoor | Outdoor | Coach notes**)
   and workout files for your platforms.
4. If the reply ends with ⬇ Save, replace your copy of `athlete.yaml`.

**During the week:** "I woke up sick" / "Only 45 minutes today" re-plans the
remaining days.

**Any time:** "Where am I?" for a status overview.
