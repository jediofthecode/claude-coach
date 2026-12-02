# How it works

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
4. **After a session**, `/coach-session` (or `/coach how did today go?`)
   compares it with the plan rep by rep and gives you feedback; the weekly
   review uses those notes.
5. **During the week**, `/coach-adjust` re-plans the remaining days when
   something comes up, without trying to make up lost training.
6. **Any time**, `/coach-status`: where you are in the season, countdowns,
   trends and flags.

No scheduled run or no intervals.icu? Run `/coach-week` yourself with an
export in the workspace; the loop is the same.

## What it does

- **Season frame, weekly detail.** Periodised around the goal you choose, for
  as long as you choose: a race (base → build → peak → taper around your
  A/B/C events), a performance target such as FTP (build blocks ending in a
  retest) or fitness without a number (maintenance or comeback blocks). Each
  week is planned only when you get there, from last week's data and how
  you feel.
- **Feedback on every session.** Each rep of the day's session is found in
  your recording (indoors on a timed file, or outdoors with the lap button
  and uneven rests) and checked against its target: time in band, how long
  you held it, the last rep against the first (Cusick's rule for moving up
  a step), rests, HR drift, and aerobic decoupling on long steady rides
  (Friel). The coach tells you what went well, at most a few things to do
  differently, and what it means for next time.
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
    That's decided from the stretches you described (climbs, long flats,
    rolling roads, loops) and when you can reach them, not a fixed rule:
    with a 20' climb or a flat you can ride 20' without stopping, 2×20'
    sweet spot rides as written; if your weekday climb takes 8'30, it
    becomes 5×8' on that climb on a Tuesday, and rides as written on
    Saturday when your 30' weekend climb is in reach;
  - **indoors**, for sessions hard to sit through on a trainer: a 3-hour Z2
    ride stays one steady ride outdoors but is broken into 10' / 1' or
    30' blocks with cadence and power changes indoors.

  A script checks that each version gives the same stimulus: same time in
  zone, same intensity, same load. Running hill sessions get the same
  terrain treatment.
- **Workout files and calendar**: Zwift (`.zwo`), trainer apps (`.erg`,
  `.mrc`) and Garmin (`.fit`, cycling and running); approved weeks go on
  your intervals.icu calendar. Garmin files for riding or running outside
  don't march on by the clock: each effort is timed, but the device waits
  for the lap button after the warm-up and between efforts, so you start
  every rep at the bottom of the climb, after a guaranteed minimum rest.
- **A page for your week**: each week also comes as one self-contained page
  (light and dark, phone-friendly): every day's indoor and outdoor version,
  what's done, missed or moved, planned vs done time and a countdown to your
  events. It's a local file; nothing is uploaded.
- **A page for your season**: the status check renders the season the same
  way: a timeline of phases with your events and today, weekly load and
  hours with recovery weeks and load spikes marked, countdowns, targets and
  flags.
- **Evidence-based prescriptions.** Coggan power zones, Friel heart-rate and
  running pace zones, Tim Cusick's interval progressions, pyramidal-then-
  polarized intensity distribution. Sources are named in the skills.
- **Safety built in.** Doctor clearance gate, ~10% weekly load limit, a hard
  10% limit on running increases, illness and red-flag rules.

## Two ways to use it

| | Claude Code / Claude desktop app | Claude.ai (web, mobile) |
|---|---|---|
| Install | `coach-core` + your sport plugin(s) | one skill zip, any plan (or a plugin bundle on paid plans); a Coach Project optional |
| Memory | workspace folder: profile, plans, reviews, activity and wellness history | `athlete.yaml` in a Coach Project; you replace it when the coach says ⬇ Save |
| Data | intervals.icu sync (activities, wellness, settings), CSV or `.fit` in a folder | attach a CSV export or `.fit` files |
| Analysis | `training-analyst` agent with your whole history | the same scripts on what you attach |
| Calendar | approved weeks pushed to intervals.icu | download the workout files |
| Sunday run | optional scheduled task | — |

## What's in the box

Three plugins. Install `coach-core` plus the sport(s) you do.

### `coach-core` — the coach

| Skill | What it does |
|---|---|
| `coaching-safety` | Disclaimer, doctor clearance, load limits, illness and red-flag rules. Used by every skill that prescribes training. |
| `athlete-intake` | Builds your profile (`athlete.yaml`), reading what it can from your data first: sports, goals, availability, metrics, equipment, preferences. |
| `season-goals` | Your goal (event, performance target or general fitness) and the phases that serve it; A/B/C events and calendar clashes; multi-sport time split. |
| `local-scouting` | Records the climbs, hills and flats near you, and how long they take you; reshapes sessions to fit them. |
| `fitness-assessment` | Picks and interprets a test (ramp, 20-min, 2×8, 30-min TT, race result) to set thresholds. |
| `training-review` | Weekly data review: intervals.icu CSV, `.fit` files or a summary. Block position, load spikes, progressions, what the coach has learned about you. |
| `weekly-plan` | Next week's plan from the review, your availability and how you feel. |
| `session-review` | One session against its plan, rep by rep: on target, under, over, cut short; fade from first to last rep, rests, HR drift and decoupling; then feedback and what it means for your next session. |
| `plan-adjust` | Mid-week changes: illness, less time, missed sessions, weather. |
| `status-check` | Read-only overview: where you are in the season, countdowns, trends, targets, flags; and the season page. |
| `workout-export` | Writes `.zwo`, `.erg`, `.mrc` and Garmin `.fit` files from each session, and checks an outdoor alternative gives the same stimulus as the indoor session. |
| `coach-workspace` | Claude Code: the coach's memory on disk (profile, plans, reviews, adjustments, activity and wellness history), safe in a synced folder. |
| `intervals-icu` | Claude Code: syncs activities, wellness and settings from intervals.icu and puts approved weeks on its calendar. |

In Claude Code, `coach-core` also brings:
- **Commands**: `/coach` (the entry point: picks the right one for you),
  `/coach-setup`, `/coach-week`, `/coach-session`, `/coach-adjust`, `/coach-status`,
  `/coach-doctor` (setup check) and the unattended `/coach-sunday`.
- **`training-analyst` agent**: the coach's own behind-the-scenes step that
  crunches your activities, wellness trends and plan compliance before each
  weekly review. It's read-only: it can't change files or your calendar.
- **Two local MCP servers** (Python standard library, nothing to install):
  `intervals-icu` (sync, per-second activity streams and calendar) and `coach-data` (read-only analysis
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

## Your data

- `athlete.yaml` is the coach's memory. It lives with you (in the workspace
  in Claude Code, or a file you keep on Claude.ai), never in this repo.
  See [`profiles/examples/athlete.example.yaml`](../profiles/examples/athlete.example.yaml) for the format.
- Data sources: intervals.icu (API connection in Claude Code, CSV export, or
  a browser tab where your Claude setup allows it) and `.fit` files.
  Strava's API is not supported: its terms prohibit use of API data in AI
  applications.
