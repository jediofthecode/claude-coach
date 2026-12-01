# Claude Code and the desktop app

The coach with a memory: everything lives in a **workspace folder**, so you
don't attach files or save profiles by hand. Install and first steps are in
the [README quickstart](../README.md#quickstart-claude-code-or-the-claude-desktop-app).

## Commands

| Command | What it does |
|---|---|
| `/coach [anything]` | The one to remember: works out what's needed (setup, weekly check-in, today's session, a re-plan, status) and does it. |
| `/coach-doctor` | Checks Python, the workspace, profile, intervals.icu, data and the Sunday run, and says how to fix what isn't right. |
| `/coach-setup` | Creates the workspace, reads your data, confirms your profile and season, plans your first week. |
| `/coach-week Tue/Wed 1h30, Fri 3h, feeling 3/5` | Reviews last week against its plan, plans next week, saves both, writes workout files. |
| `/coach-session yesterday's run, RPE 8` | Reviews a completed session against its plan, rep by rep, with feedback; saved for the weekly review. |
| `/coach-adjust woke up sick` | Re-plans the rest of the week and logs why. |
| `/coach-status` | Where you are: season, block, countdowns, trends, flags; also as a season page. |
| `/coach-sunday` | The weekly scheduled run (below): reviews the week and drafts next week, unattended. |

## Sport modules

`coach-core` plans the season and the weeks; the sessions come from a sport
module: `coach-cycling` for rides, `coach-running` for runs. `/coach-setup`
sees which sports you do and, on your yes, installs the module for you
(`claude plugin install coach-cycling@claude-coach`); a restart loads it.
To do it yourself: `/plugin install coach-cycling@claude-coach` (or
`coach-running@claude-coach`). `/coach-doctor` flags a sport in your profile
whose module is missing.

## intervals.icu connection

`/coach-setup` walks you through this when the key is missing:

1. intervals.icu → Settings → **Developer Settings** → API key → *Generate*.
2. Enter it in coach-core's plugin settings: in the app's plugin settings
   if it has them, otherwise in a terminal run `claude`, then
   `/plugin configure coach-core`, paste the key, save, `/exit`. It's kept
   in your system's secure credential store.
3. Restart Claude fully, then `/coach-doctor` confirms the connection.

The coach then pulls activities, wellness (HRV, sleep, resting HR) and your
platform settings itself, and once you approve a week it puts the workouts
on your intervals.icu calendar. It only ever changes workouts it created.

- Never put the key in `athlete.yaml` or a chat.
- A key exported only in `~/.zshrc` (or another shell profile) isn't seen by
  the desktop app or scheduled tasks: use the plugin setting.
- Activities that reach intervals.icu from Strava can't be read over its API:
  connect your devices to intervals.icu directly, or use the CSV export.

**Without the connection**, drop an intervals.icu CSV export (or `.fit`
files) in the workspace's `data/` folder before `/coach-week`. Activities are
imported into a local store, so an export only needs to cover the days since
last time, and the coach can look back over your whole history.

## Weekly scheduled run (optional, desktop app)

Every Sunday at 19:00 the coach syncs your week from intervals.icu, reviews
it, drafts next week from your usual availability and sends you a
notification. You then run `/coach-week` with your availability and how you
feel; the coach adjusts the draft, and only once you approve it does
anything go on your calendar. The draft is kept in `drafts/`, apart from
your agreed plans.

`/coach-setup` offers to set it up. To do it yourself, in the desktop app's
Code tab add a scheduled task:

- Schedule: weekly, Sunday 19:00 (cron `0 19 * * 0`).
- Prompt: `Run /coach-core:coach-sunday. This is unattended: ask nothing and never change the intervals.icu calendar.`
- Then use **Run now** once (setup does this for you) and, when it asks,
  choose **Always allow** for the coach's scripts (`python3` in Bash), the
  coach-data tools, the intervals.icu reading tools (`athlete_settings`,
  `sync_activities`, `sync_wellness`, `wellness`, `calendar`), the
  `training-analyst` agent and notifications, so later runs don't stop on
  a permission prompt. Leave `push_week` and `remove_coach_workouts`
  asking: the Sunday run never uses them.

Scheduled tasks run while the desktop app is open; if your computer is off
or the app closed on Sunday, the run happens the next time the app starts
and skips whatever is already done. Scheduled tasks don't read `~/.zshrc`:
if you use `CLAUDE_COACH_HOME`, also put it in `~/.claude/settings.json`
under `"env"`.

## Where the workspace lives

- macOS / Linux: `~/.claude-coach`
- Windows: `%APPDATA%\claude-coach`
- Anywhere else, e.g. a **synced folder** so your plans follow you across
  devices: set `CLAUDE_COACH_HOME`.
  - macOS (iCloud Drive), in `~/.zshrc`:
    `export CLAUDE_COACH_HOME="$HOME/Library/Mobile Documents/com~apple~CloudDocs/claude-coach"`,
    and for the desktop app and scheduled tasks the same path (written out
    in full, `/Users/<you>/Library/...`) as `CLAUDE_COACH_HOME` under
    `"env"` in `~/.claude/settings.json`
  - Windows (OneDrive), in a terminal:
    `setx CLAUDE_COACH_HOME "%OneDrive%\claude-coach"`

Syncing between machines is safe: plans, drafts, reviews and adjustments are
separate dated files that are never edited, activities are one file each
(the search index lives in a local cache folder, not in the synced
workspace), and the profile is only saved if it hasn't changed since it was
read. Conflicted copies made by sync tools are detected and flagged.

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
  pages/2026-W49.html each week as a page to open on any device
  pages/season.html   your season: phases, events, weekly load, targets
```
