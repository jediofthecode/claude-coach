# claude-coach

An adaptive endurance coach for Claude, built as a set of skills.
It plans your season, then coaches you **one week at a time** from your
training data and availability, and adjusts mid-week when life gets in the
way. Cycling and running (road and trail), separately or together.

> **Not medical advice.** These skills generate AI training guidance; nothing
> here comes from a doctor or medical professional. Always consult a doctor
> before starting or changing training and about any health concern.
> Use at your own risk — see [DISCLAIMER.md](DISCLAIMER.md).

---

## What it does

- **Season frame, weekly detail.** A periodised season (base → build → peak →
  taper) around your A/B/C events, but each week is planned only when you get
  there, from last week's data and how you feel.
- **Adapts to you over time.** Starts from industry defaults (3+1 blocks,
  3–5 day B-race taper) and learns from your data how you recover; your own
  stated preferences always win.
- **Adapts to life.** Ill on Wednesday, only 40 minutes on Thursday? The rest
  of the week is re-planned without trying to make up lost training.
- **Indoor and outdoor versions of every ride**, with the outdoor version
  reshaped to the climbs and roads near you (e.g. 3×12' sweet spot becomes
  4×8'30 on an 8'30 climb). Running hill sessions get the same treatment.
- **Workout files** for Zwift (`.zwo`), trainer apps (`.erg`, `.mrc`) and
  Garmin (`.fit`, cycling and running).
- **Evidence-based prescriptions.** Coggan power zones, Friel heart-rate and
  running pace zones, Tim Cusick's interval progressions, pyramidal-then-
  polarized intensity distribution. Sources are named in the skills.
- **Safety built in.** Doctor clearance gate, ~10% weekly load limit, a hard
  10% limit on running increases, illness and red-flag rules.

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
| `workout-export` | Writes `.zwo`, `.erg`, `.mrc` and Garmin `.fit` files from each session. |

### `coach-cycling`

| Skill | What it does |
|---|---|
| `cycling-zones` | Power zones from FTP (Coggan, sweet spot 84–97%), HR zones from LTHR (Friel). |
| `cycling-session` | Session library (endurance, tempo, sweet spot, threshold, VO2max, 30/15s, over-unders, low-cadence) with progression ladders. |
| `outdoor-ride` | The outdoor version of each session, fitted to your local terrain. |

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

## Setup (once)

Ask in plain language; the right skill loads on its own. Roughly 20–30 minutes.

1. **Profile** — "Set me up for coaching."
   `athlete-intake` shows the disclaimer, asks about doctor clearance, then
   your sports, goal, availability, current numbers and equipment, a few
   questions at a time. You get `athlete.yaml`: **keep this file** and attach
   it to future coaching chats.
2. **Season** — "Plan my season: Gran Fondo X on 13 June is my A race…"
   `season-goals` builds the phases and flags clashes.
3. **Terrain** — "Here are the climbs near me…"
   `local-scouting` records them (names and durations only — never your
   address or GPS coordinates).
4. **Thresholds** — if FTP, threshold pace or LTHR are missing or old,
   "Which test should I do?" → `fitness-assessment`.

Each step updates `athlete.yaml`; always save the latest version.

## Weekly workflow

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

## Your data

- `athlete.yaml` is the coach's memory. It lives with you, not in this repo.
  See `profiles/examples/athlete.example.yaml` for the format.
- Data sources: intervals.icu (CSV export, or a browser tab where your Claude
  setup allows it) and `.fit`/`.gpx` files. Direct intervals.icu API sync is
  planned. Strava's API is not supported: its terms prohibit use of API data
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
