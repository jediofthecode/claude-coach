---
description: Check the coach is set up right — workspace, profile, intervals.icu, data, Sunday run — and how to fix what isn't
---

Check this athlete's coaching setup and explain how to fix anything wrong.
Read-only: change nothing unless the athlete says yes to a specific fix.

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/coach-workspace/scripts/coach_doctor.py" --format json`.
   If `python3` itself fails to run (not found, or macOS asks to install the
   command line developer tools), that is the first fix: install Python 3.9+
   (on a Mac, accept the tools install or `xcode-select --install`), then
   restart Claude.
2. **intervals.icu**: if the intervals.icu tools are available, call
   `athlete_settings`:
   - works: connected. If the script warned that the key is also exported
     in a shell profile, say the export can now be removed.
   - "No intervals.icu API key": not connected; give the fix from the
     script's `intervals_key_env` warning if there is one, else offer the
     `intervals-icu` skill's **Guided key setup** and walk them through it.
   - key refused: revoke it in intervals.icu, create a new one, enter it with
     `/plugin configure coach-core`.
   - tools not available at all: the plugin's servers didn't start. Usually
     Python (step 1) or the plugin being disabled; suggest restarting Claude
     after fixing that. Without intervals.icu at all, that's fine: say the
     coach works from CSV exports in `data/`.
   Never ask for, print or store the key.
3. **coach-data**: if its tools are available, call `workspace_overview`;
   an error there means the analysis server can't read the workspace (give
   the error). Not available: same as the intervals.icu servers.
4. **Sport plugins**: for each sport in the profile, check its plugin is
   there (`coach-cycling` for cycling, `coach-running` for running: its
   skills are available, or `claude plugin list --json`). Missing: fail,
   fix "install it" — offer to run `claude plugin install
   coach-<sport>@claude-coach` on their yes (step 7), then restart.
5. **Sunday run**: if the desktop app's scheduled-task tools are available,
   list the scheduled tasks and look for one whose prompt runs
   `coach-sunday`. Found: say when it next runs; if it has never run
   (`list_task_runs`), offer a **Run now** as in `/coach-setup`. Not found: info only, it's
   optional (`/coach-setup` or `docs/claude-code.md` sets it up). No tools:
   skip and say it can't be checked from here.
6. Report briefly, most important first:
   - **To fix** (fail), then **Worth fixing** (warn), each with its fix as a
     concrete step;
   - **All good**: one line listing the checks that passed;
   - one line on where the weekly loop stands (`weekly` check).
   If everything passes: "All set." and the next useful command.
7. Offer only fixes Claude can safely make, one at a time, and only on the
   athlete's yes: e.g. adding `CLAUDE_COACH_HOME` under `"env"` in
   `~/.claude/settings.json`, or installing a missing sport plugin. Never
   write or move the API key: the athlete
   enters it in the plugin settings themselves.

$ARGUMENTS
