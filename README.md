# claude-coach

**Claude as your cycling and running coach.** You set the goal (a race,
a higher FTP, or just staying fit through winter); the coach periodises
around it, then plans **one week at a
time** from what you actually did, how your body is responding and how much
time you have. Life gets in the way mid-week? It re-plans the rest.

> **Not medical advice.** These skills generate AI training guidance; nothing
> here comes from a doctor or medical professional. Always consult a doctor
> before starting or changing training and about any health concern.
> Use at your own risk — see [DISCLAIMER.md](DISCLAIMER.md).

## Quickstart (Claude Code or the Claude desktop app)

1. **Install** the coach:

   ```
   /plugin marketplace add jediofthecode/claude-coach
   /plugin install coach-core@claude-coach
   ```

2. **Run `/coach`.** The first time, it sets you up: it offers to install
   the cycling and/or running module you need, walks you through
   connecting intervals.icu (optional, recommended; one restart), reads
   your thresholds, usual training days and races, asks you to confirm
   them, fills in only what's missing and plans your first week, usually
   within 10 minutes. It can also set up a Sunday run that reviews your
   week and drafts the next one.

Using Claude.ai (web or mobile) instead? See [docs/claude-ai.md](docs/claude-ai.md).

## Every week

Just run **`/coach`**, with or without a few words. It works out what's
needed: your weekly check-in when next week isn't planned yet, today's
session otherwise, a re-plan when you say what came up.

```
/coach
/coach next week Tue/Wed 1h30, Fri 3h, feeling 3/5
/coach woke up sick
/coach where am I?
```

Once you approve a week it goes on your intervals.icu calendar. Something
not working? **`/coach-doctor`** checks your setup and tells you how to fix
it. After a session, `/coach how did today go?` reviews it rep by rep
against the plan. Prefer shortcuts? `/coach-week`, `/coach-session`,
`/coach-adjust` and `/coach-status` go straight there.

Optionally, a **Sunday scheduled run** reviews your week and drafts the next
one before you check in; setup offers it and does the first run with you.

## What makes it different

- **Season frame, weekly detail**: phases and recovery weeks built around
  your goal (base → build → peak → taper for a race, build blocks ending in
  a test for an FTP goal, maintenance blocks for winter), each week planned
  only when you get there.
- **Analytics, not guesses**: planned vs done, load and recovery weeks, interval
  progressions, HRV and resting HR against your own baseline, all from
  tested scripts.
- **Indoors or outdoors, decided on the day**: every ride has an indoor and an
  outdoor version with the same training effect, fitted to your own climbs
  and flats.
- **Workouts where you train**: Zwift, ERG/MRC and Garmin files; approved
  weeks on your intervals.icu calendar; each week and your whole season as
  pages you can open on your phone.
- **Safety built in**: doctor clearance, load limits, illness and red-flag rules.

## More

- [How it works](docs/how-it-works.md): the weekly loop, features and every skill
- [Claude Code and desktop app guide](docs/claude-code.md): workspace, intervals.icu, the Sunday run, synced folders
- [Claude.ai guide](docs/claude-ai.md): one plugin upload, a Coach Project, setup and the weekly routine
- [Development](docs/development.md): build, tests and authoring rules

## License

MIT — see [LICENSE](LICENSE). Training advice disclaimer: [DISCLAIMER.md](DISCLAIMER.md).
