# claude-coach

**Claude as your cycling coach.** You set the goal; the coach builds a
periodised season around your events, then coaches you **one week at a time**:
it reads what you actually did, how your body is responding and how much
time you have next week, and plans accordingly. When life gets in the way
mid-week, it re-plans the rest of the week. Running (road and trail) works
the same way, on its own or alongside cycling.

It's meant to be easy: connect intervals.icu once, and each Sunday the coach
has already looked at your week and drafted the next one. You tell it how
you feel and when you can train, approve the week, and the workouts land on
your intervals.icu calendar and in your trainer app.

> **Not medical advice.** These skills generate AI training guidance; nothing
> here comes from a doctor or medical professional. Always consult a doctor
> before starting or changing training and about any health concern.
> Use at your own risk — see [DISCLAIMER.md](DISCLAIMER.md).

---

## The weekly loop

```mermaid
flowchart LR
    A["Sunday 19:00<br/>scheduled run"] --> B["Sync week<br/>(intervals.icu)"]
    B --> C["Analyse<br/>(training-analyst)"]
    C --> D["Review saved +<br/>next week drafted"]
    D --> E["Notification:<br/>run /coach-week"]
    E --> F["/coach-week<br/>availability + how you feel"]
    F --> G{"You approve<br/>the week?"}
    G -- "change it" --> F
    G -- yes --> H["Week on your<br/>intervals.icu calendar"]
    H --> I["Train"]
    I -- "ill, short on time,<br/>missed a session" --> J["/coach-adjust"]
    J --> I
    I --> A
```

1. **Sunday evening, automatically** (Claude desktop app): the coach pulls
   your activities and wellness from intervals.icu, analyses the week and
   saves a review, drafts next week from your usual availability, and sends
   you a notification. Nothing is sent anywhere yet.
2. **You check in** with `/coach-week`: which days you can train next week
   and how you feel. The coach adjusts the draft, explains what changed and
   writes the workout files for your platforms (Zwift, ERG/MRC, Garmin).
3. **You approve** (or ask for changes); only then does the week go on your
   intervals.icu calendar, one workout per session with any outdoor
   alternative written under it. On the day, ride it indoors or outdoors:
   for a session with an alternative, tell the coach "riding outside today"
   and it swaps the calendar.
4. **During the week**, `/coach-adjust` re-plans the remaining days when
   something comes up, without trying to make up lost training.
5. **Any time**, `/coach-status`: where you are in the season, countdowns,
   trends and flags.

No scheduled run or no intervals.icu? Run `/coach-week` yourself with an
export in the workspace; the loop is the same.

## What it does

- **Season frame, weekly detail.** A periodised season (base → build → peak →
  taper) around your A/B/C events, but each week is planned only when you get
  there, from last week's data and how you feel.
- **Analytics behind every week.** Planned vs done for each session; load
  and block position (when a recovery week is due, load spikes, a hard limit
  on running increases); interval progressions checked against your actual
  reps; HRV and resting HR against your own 60-day baseline (Plews et al.);
  a check that your platform FTP matches your working FTP. The analysis is
  done by tested scripts, not guessed.
- **Adapts to you over time.** Starts from industry defaults (3+1 blocks,
  3–5 day B-race taper) and learns from your data how you recover; your own
  stated preferences always win.
- **Adapts to life.** Ill on Wednesday, only 40 minutes on Thursday? The rest
  of the week is re-planned without trying to make up lost training.
- **Indoors or outdoors, decided on the day, same training effect.** Every
  ride can be done either way, so the weather decides, not the plan. Your
  week comes as one table with an Indoor and an Outdoor column for every
  day. Many sessions are the same both ways (the table says so); where one
  side needs its own version, the coach writes it:
  - **outdoors**, when your own terrain can't hold the session as written.
    That's decided from the stretches you described at setup (climbs, long
    flats, rolling roads, loops) and when you can reach them, not a fixed
    rule: with a 20' climb or a flat you can ride 20' without stopping,
    2×20' sweet spot rides as written; if your weekday climb takes 8'30, it becomes 5×8'
    on that climb on a Tuesday, and rides as written on Saturday when your
    30' weekend climb is in reach;
  - **indoors**, for sessions hard to sit through on a trainer: a 3-hour Z2
    ride stays one steady ride outdoors but is broken into 10' / 1' or
    30' blocks with cadence and power changes indoors.

  A script checks that each version gives the same stimulus: same time in
  zone, same intensity, same load. On your intervals.icu calendar an outdoor
  alternative is written under the workout; say "riding outside today" and
  the coach swaps it. Running hill sessions get the same terrain treatment.
- **Workout files and calendar**: Zwift (`.zwo`), trainer apps (`.erg`,
  `.mrc`) and Garmin (`.fit`, cycling and running); approved weeks go on
  your intervals.icu calendar.
- **Evidence-based prescriptions.** Coggan power zones, Friel heart-rate and
  running pace zones, Tim Cusick's interval progressions, pyramidal-then-
  polarized intensity distribution. Sources are named in the skills.
- **Safety built in.** Doctor clearance gate, ~10% weekly load limit, a hard
  10% limit on running increases, illness and red-flag rules.

## Two ways to use it

| | Claude Code / Claude desktop app | Claude.ai (web, mobile) |
|---|---|---|
| Install | three plugins | skill zips |
| Memory | workspace folder: profile, plans, reviews, activity and wellness history | you keep `athlete.yaml` and attach it |
| Data | intervals.icu sync (activities, wellness, settings), CSV or `.fit` in a folder | attach a CSV export or `.fit` files |
| Analysis | `training-analyst` agent with your whole history | the same scripts on what you attach |
| Calendar | approved weeks pushed to intervals.icu | download the workout files |
| Sunday run | optional scheduled task | — |

The full ecosystem is in Claude Code and the desktop app; Claude.ai gives
you the same coaching with a bit more copy and paste.

## What's in the box

Three plugins. Install `coach-core` plus the sport(s) you do.

### `coach-core` — the coach

| Skill | What it does |
|---|---|
| `coaching-safety` | Disclaimer, doctor clearance, load limits, illness and red-flag rules. Used by every skill that prescribes training. |
| `athlete-intake` | Builds your profile (`athlete.yaml`): sports, goals, availability, metrics, equipment, preferences. |
| `season-goals` | A/B/C events and the phases between them; checks for calendar clashes; multi-sport time split. |
| `local-scouting` | Records the climbs, hills and flats near you, and how long they take you; reshapes sessions to fit them. |
| `fitness-assessment` | Picks and interprets a test (ramp, 20-min, 2×8, 30-min TT, race result) to set thresholds. |
| `training-review` | Weekly data review: intervals.icu CSV, `.fit` files or a summary. Block position, load spikes, progressions, what the coach has learned about you. |
| `weekly-plan` | Next week's plan from the review, your availability and how you feel. |
| `plan-adjust` | Mid-week changes: illness, less time, missed sessions, weather. |
| `status-check` | Read-only overview: where you are in the season, countdowns, trends, targets, flags. |
| `workout-export` | Writes `.zwo`, `.erg`, `.mrc` and Garmin `.fit` files from each session, and checks an outdoor alternative gives the same stimulus as the indoor session. |
| `intervals-icu` | Claude Code: syncs activities, wellness and settings from intervals.icu and puts approved weeks on its calendar. |

In Claude Code, `coach-core` also brings:
- **Commands**: `/coach-setup`, `/coach-week`, `/coach-adjust`,
  `/coach-status` and the unattended `/coach-sunday` (below).
- **`training-analyst` agent**: the coach's own behind-the-scenes step that
  crunches your activities, wellness trends and plan compliance before each
  weekly review. It's read-only: it can't change files or your calendar.
- **Two local MCP servers** (Python standard library, nothing to install):
  `intervals-icu` (sync and calendar) and `coach-data` (read-only analysis
  of your workspace).

### `coach-cycling`

| Skill | What it does |
|---|---|
| `cycling-zones` | Power zones from FTP (Coggan, sweet spot 84–97%), HR zones from LTHR (Friel). |
| `cycling-session` | Session library (endurance, tempo, sweet spot, threshold, VO2max, 30/15s, over-unders, low-cadence) with progression ladders. |
| `outdoor-ride` | Rides each session outdoors: as written, or an alternative fitted to your local terrain with the same training stimulus. |

### `coach-running`

| Skill | What it does |
|---|---|
| `running-zones` | Friel pace zones (min/km or min/mile) and HR zones. |
| `running-session` | Standard library (easy, long, strides, tempo, cruise intervals, VO2max, hills, trail) for road, trail or a mix. |

## Install

### Claude Code

```
/plugin marketplace add jediofthecode/claude-coach
/plugin install coach-core@claude-coach
/plugin install coach-cycling@claude-coach     # if you ride
/plugin install coach-running@claude-coach     # if you run
```

From a local clone: `/plugin marketplace add /path/to/claude-coach`.

### Claude.ai (web, desktop, mobile)

1. Download the skill zips from the latest release (`dist/skills/*.zip`).
2. In Claude.ai, open **Settings → Capabilities → Skills** and upload each zip
   you need: all `coach-core` skills plus the skills for your sport(s).
3. Optional but recommended: create a **Project** called "Coach", add your
   `athlete.yaml` to its files, so every coaching chat starts with your
   profile.

Each zip is self-contained (shared scripts are bundled in).

## Claude.ai: setup (once)

Ask in plain language; the right skill loads on its own. About 5–10
minutes, then your first week.

1. **Profile** — attach an intervals.icu activities CSV export (8+ weeks) if
   you have one, and say "Set me up for coaching."
   `athlete-intake` shows the disclaimer and asks about doctor clearance,
   then reads your usual training days, hours, equipment and the cycling /
   running split from the export and asks you to confirm them, so it only
   asks what the data can't tell (goal, experience, thresholds). No export?
   It asks a few questions at a time instead. You get `athlete.yaml`: **keep
   this file** and attach it to future coaching chats.
2. **Season** — "Plan my season: Gran Fondo X on 13 June is my A race…"
   `season-goals` builds the phases and flags clashes. Then ask for your
   first week (below).

Later, when you like:
- **Terrain** — "Here are the climbs near me…"
  `local-scouting` records them (names and durations only — never your
  address or GPS coordinates), so outdoor sessions fit your roads.
- **Thresholds** — if FTP, threshold pace or LTHR are missing or old,
  "Which test should I do?" → `fitness-assessment`.

Each step updates `athlete.yaml`; always save the latest version.

## Claude.ai: every week

**Every week (e.g. Sunday evening):**

1. Export your recent activities from intervals.icu as CSV (8+ weeks is
   best), or attach `.fit` files.
2. Attach the CSV and `athlete.yaml`, and say how next week looks and how you
   feel, e.g. *"Here's my data. Next week: Tue/Wed 1h30, Fri 3h, Sat free.
   Feeling 3/5, slept badly."*
3. Claude runs `training-review`, then `weekly-plan`, and returns:
   - a short summary (phase, block week, load vs last week, what changed);
   - the week as a table: **Day | Indoor workout (+ file) | Outdoor workout | Coach notes**;
   - workout files for your platforms.
4. Save the updated `athlete.yaml` if it changed (progressions, thresholds,
   what the coach has learned).

**During the week:** "I woke up sick" / "Only 45 minutes today" →
`plan-adjust` re-plans the remaining days.

**Any time:** "Where am I?" → `status-check`.

## Claude Code and the desktop app: the coach with a memory

Connect intervals.icu (below), then run `/coach-setup`: it reads your
thresholds, usual training days and hours, and the races on your calendar,
asks you to confirm them and fills in only what's missing, then plans your
first week, usually within 10 minutes. Terrain, fitness tests and the Sunday
run are offered as follow-ups. The coach keeps everything in a **workspace folder**, so you don't
attach files or save profiles by hand:

| Command | What it does |
|---|---|
| `/coach-setup` | Creates the workspace, reads your data, confirms your profile and season, plans your first week. |
| `/coach-week Tue/Wed 1h30, Fri 3h, feeling 3/5` | Reviews last week against its plan, plans next week, saves both, writes workout files. |
| `/coach-adjust woke up sick` | Re-plans the rest of the week and logs why. |
| `/coach-status` | Where you are: season, block, countdowns, trends, flags. |
| `/coach-sunday` | The weekly scheduled run (below): reviews the week and drafts next week, unattended. |

Without the intervals.icu connection, drop an intervals.icu CSV export (or
`.fit` files) in the workspace's `data/` folder before `/coach-week`. Activities are imported into
a local store, so an export only needs to cover the days since last time, and
the coach can look back over your whole history.

**intervals.icu connection (optional)**: create an API key in intervals.icu
(Settings → Developer Settings) and enter it when Claude Code asks for the
plugin's settings (or later: `/plugin configure coach-core`); it's kept in
your system's secure credential store. The coach then pulls activities,
wellness (HRV, sleep, resting HR) and your platform settings itself, and once
you approve a week it puts the workouts on your intervals.icu calendar. It
only ever changes workouts it created. Never put the key in `athlete.yaml` or
a chat. Activities that reach intervals.icu from Strava can't be read over its
API: connect your devices to intervals.icu directly, or keep using the CSV
export.

**Weekly scheduled run (optional, Claude desktop app)**: every Sunday at
19:00 the coach syncs your week from intervals.icu, reviews it, drafts next
week from your usual availability and sends you a notification. You then run
`/coach-week` with your availability and how you feel; the coach adjusts the
draft, and only once you approve it does anything go on your intervals.icu
calendar. The draft is kept in `drafts/`, apart from your agreed plans.

To set it up, `/coach-setup` offers it at the end, or in the desktop app's
Code tab add a scheduled task yourself:

- Schedule: weekly, Sunday 19:00 (cron `0 19 * * 0`).
- Prompt: `Run /coach-core:coach-sunday. This is unattended: ask nothing and never change the intervals.icu calendar.`
- Then use **Run now** once and allow the coach's tools when asked
  (always allow), so later runs don't stop on a permission prompt.

Scheduled tasks run while the desktop app is open; if your computer is off or
the app closed on Sunday, the run happens the next time the app starts and
skips whatever is already done (a review you saved, a week you already
planned). Scheduled tasks don't read `~/.zshrc`: if you use
`CLAUDE_COACH_HOME`, also put it in `~/.claude/settings.json` under `"env"`
so the run finds your workspace, and keep the intervals.icu key in the
plugin settings rather than a shell variable.

**Where the workspace lives**

- macOS / Linux: `~/.claude-coach`
- Windows: `%APPDATA%\claude-coach`
- Anywhere else, e.g. a **synced folder** so your plans follow you across
  devices: set `CLAUDE_COACH_HOME`.
  - macOS (iCloud Drive), in `~/.zshrc`:
    `export CLAUDE_COACH_HOME="$HOME/Library/Mobile Documents/com~apple~CloudDocs/claude-coach"`
  - Windows (OneDrive), in a terminal:
    `setx CLAUDE_COACH_HOME "%OneDrive%\claude-coach"`

Plans, drafts, reviews and adjustments are separate dated files that are never
edited, activities are one file each (the fast search index lives in a local
cache folder, not in the synced workspace), and the profile is only saved if it hasn't changed since it was read,
so syncing between machines is safe. Conflicted copies made by sync tools are
detected and flagged.

```
claude-coach/
  athlete.yaml        your profile
  plans/2026-W49.md   weekly plans (revisions: 2026-W49.r2.md)
  drafts/             next week as drafted by the scheduled run, until you approve it
  reviews/            weekly reviews
  adjustments/        mid-week changes
  workouts/2026-W49/  workout files
  data/               your data exports
  activities/         imported activities, one small file each
  wellness/           daily HRV, resting HR and sleep, one file per month
  history/            previous profile versions
```

## Your data

- `athlete.yaml` is the coach's memory. It lives with you (in the workspace
  in Claude Code, or a file you keep on Claude.ai), never in this repo.
  See `profiles/examples/athlete.example.yaml` for the format.
- Data sources: intervals.icu (API connection in Claude Code, CSV export, or
  a browser tab where your Claude setup allows it) and `.fit` files. Strava's API is not supported: its terms prohibit use of API data
  in AI applications.

## Development

```
python3 build.py check        # shared scripts in sync?
python3 build.py sync         # regenerate copies after editing a shared script
python3 build.py zip          # dist/skills/<skill>.zip for a release
python3 -m unittest discover -s tools -p 'test_*.py'
for t in plugins/*/skills/*/tests; do python3 -m unittest discover -s "$t"; done
```

Authoring rules are in [CLAUDE.md](CLAUDE.md); design decisions and open
questions in [docs/skill-map.md](docs/skill-map.md).

## License

MIT — see [LICENSE](LICENSE). Training advice disclaimer: [DISCLAIMER.md](DISCLAIMER.md).
