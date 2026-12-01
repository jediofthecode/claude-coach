---
description: Where am I? Season, block, countdowns, trends, targets and flags
---

Give the athlete a status check. Workspace commands use
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_workspace.py"`.

1. `status` and `read-profile`. No workspace or profile: suggest `/coach-setup`.
2. If the intervals.icu tools are available, `sync_activities` since the
   last stored activity (`intervals-icu`). Import any new export in `data/` (`activity_store.py import-csv` for
   CSV, `import-fit` with the profile's FTPs for `.fit`, as in
   `coach-workspace`; this only adds activities, so it's fine in a read-only
   check), then follow
   `status-check` on `activity_store.py csv --since <12 weeks ago>`, the
   latest reviews and plans, and this week's adjustments. For season-long
   trends, `stats` and a wider `--since` are available.
3. If `status` shows a draft for a week that has no plan yet, tell the
   athlete next week is drafted and waiting for `/coach-week`.
4. Render the season page (`status-check`, "Season page") to
   `pages/season.html` and link it (a clickable `file://` link, as the
   skill says), and this week's page too if it exists.
5. Read-only: don't change the profile or save entries. Re-rendering the
   season page and this week's page (`weekly-plan`, "Week page") is fine:
   they're derived, not entries.

$ARGUMENTS
