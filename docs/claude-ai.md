# Claude.ai (web, desktop, mobile)

The same coaching as in Claude Code, with a bit more copy and paste: one
plugin upload, a "Coach" Project that holds your profile (`athlete.yaml`),
and your data attached each week.

## Install (once, about 5 minutes)

Get the files from the latest release, or build them from a clone with
`python3 build.py zip` (they land in `dist/claude-ai/` and `dist/skills/`).

1. **Upload one plugin.** In Claude.ai open **Customize → Plugins → Add →
   Upload plugin** and upload the bundle for your sport(s):

   | You do | Upload |
   |---|---|
   | cycling | `coach-cycling-bundle.zip` |
   | running | `coach-running-bundle.zip` |
   | both | `coach-all-bundle.zip` |

   Upload only one of them (they hold the same core skills). Each bundle is
   a plugin with the coach's skills only; the Claude Code extras
   (intervals.icu connection, workspace, Sunday run) don't run on Claude.ai.
2. **Create a "Coach" Project.** New project → paste
   `coach-project/project-instructions.md` into its instructions. Optional:
   add `athlete.example.yaml` to its files to see what a profile looks like
   (the coach knows it isn't you).
3. In that project, say **"Set me up for coaching"** (setup below), then
   add the `athlete.yaml` you get to the project's files.

Plugins need a paid plan. **On the Free plan**,
upload the single-skill zips instead (`dist/skills/*.zip`, **Settings →
Capabilities → Skills**, one zip at a time; Claude.ai takes one skill per
zip): every `coach-core` skill plus the skills for your sport(s). Each zip
is self-contained (shared scripts are bundled in).

**Keeping the profile current.** There is no workspace on Claude.ai, so the
coach can't save files for you. Whenever your profile changes, the reply
ends with *"⬇ Save this athlete.yaml; it replaces your old one"*: download
it and replace the file in the project (or keep it to attach next time).

**Updating.** Upload the new bundle the same way; if the old version is
still listed afterwards, remove it so only one coach plugin is on.

## Setup (once, 5–10 minutes)

Ask in plain language; the right skill loads on its own.

1. **Profile** — attach an intervals.icu activities CSV export (8+ weeks) if
   you have one, and say "Set me up for coaching." The coach shows the
   disclaimer and asks about doctor clearance, then reads your usual training
   days, hours and equipment from the export and asks you to confirm them,
   so it only asks what the data can't tell (goal, experience, thresholds).
   You get `athlete.yaml`: add it to the Coach project's files (or keep it
   and attach it to future coaching chats).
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
2. In the Coach project, attach the CSV (and `athlete.yaml` if it isn't in
   the project), and say how next week looks and how you
   feel, e.g. *"Here's my data. Next week: Tue/Wed 1h30, Fri 3h, Sat free.
   Feeling 3/5, slept badly."*
3. You get a short summary (phase, block week, load vs last week, what
   changed), the week as a table (**Day | Indoor | Outdoor | Coach notes**)
   and workout files for your platforms.
4. If the reply ends with ⬇ Save, replace `athlete.yaml` in the project.

**During the week:** "I woke up sick" / "Only 45 minutes today" re-plans the
remaining days.

**Any time:** "Where am I?" for a status overview.
