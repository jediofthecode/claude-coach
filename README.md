# claude-coach

**Claude as your cycling and running coach.** You set the goal; the coach
builds a periodised season around your events, then plans **one week at a
time** from what you actually did, how your body is responding and how much
time you have. Life gets in the way mid-week? It re-plans the rest.

> **Not medical advice.** These skills generate AI training guidance; nothing
> here comes from a doctor or medical professional. Always consult a doctor
> before starting or changing training and about any health concern.
> Use at your own risk — see [DISCLAIMER.md](DISCLAIMER.md).

## Quickstart (Claude Code or the Claude desktop app)

1. **Install** the core plugin and your sport(s):

   ```
   /plugin marketplace add jediofthecode/claude-coach
   /plugin install coach-core@claude-coach
   /plugin install coach-cycling@claude-coach     # if you ride
   /plugin install coach-running@claude-coach     # if you run
   ```

2. **Connect intervals.icu** (optional, recommended): create an API key in
   intervals.icu (Settings → Developer Settings) and enter it when asked for
   the plugin's settings, or later with `/plugin configure coach-core`
   (run `claude` in a terminal if your app has no plugin settings). Restart
   afterwards. Don't put it in `~/.zshrc`: the desktop app doesn't read it.

3. **Run `/coach`.** The first time, it sets you up: it reads your
   thresholds, usual training days and races from intervals.icu, asks you to
   confirm them, fills in only what's missing and plans your first week,
   usually within 10 minutes.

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
it. Prefer shortcuts? `/coach-week`, `/coach-adjust` and `/coach-status` go
straight there.

Optionally, a **Sunday scheduled run** reviews your week and drafts the next
one before you check in; `/coach-setup` offers to set it up.

## What makes it different

- **Season frame, weekly detail**: base → build → peak → taper around your
  A/B/C events, each week planned only when you get there.
- **Analytics, not guesses**: planned vs done, load and recovery weeks, interval
  progressions, HRV and resting HR against your own baseline, all from
  tested scripts.
- **Indoors or outdoors, decided on the day**: every ride has an indoor and an
  outdoor version with the same training effect, fitted to your own climbs
  and flats.
- **Workouts where you train**: Zwift, ERG/MRC and Garmin files; approved
  weeks on your intervals.icu calendar; each week as a page you can open on
  your phone.
- **Safety built in**: doctor clearance, load limits, illness and red-flag rules.

## More

- [How it works](docs/how-it-works.md): the weekly loop, features and every skill
- [Claude Code and desktop app guide](docs/claude-code.md): workspace, intervals.icu, the Sunday run, synced folders
- [Claude.ai guide](docs/claude-ai.md): skill zips, setup and the weekly routine
- [Development](docs/development.md): build, tests and authoring rules

## License

MIT — see [LICENSE](LICENSE). Training advice disclaimer: [DISCLAIMER.md](DISCLAIMER.md).
