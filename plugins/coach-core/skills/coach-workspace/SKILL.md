---
name: coach-workspace
description: Read and save the athlete's coaching data (profile, weekly plans, reviews, mid-week adjustments, data exports) in the coach workspace folder, so coaching continues across conversations. Use whenever a coaching skill needs the athlete's profile or history and the session can use local files (Claude Code, Claude desktop).
---

# coach-workspace

The workspace is the coach's memory between conversations. Every coaching
skill reads from it and saves to it when it's available. All file access goes
through `scripts/coach_workspace.py`; never write workspace files by hand.

```
python3 scripts/coach_workspace.py <command>
```

## Where it is

1. `CLAUDE_COACH_HOME` if set: recommended, pointing at a synced folder
   (iCloud Drive, OneDrive, Dropbox, Google Drive) so the data follows the
   athlete across machines and can be read on a phone.
2. Otherwise `%APPDATA%\claude-coach` on Windows, `~/.claude-coach` on
   macOS and Linux.

`path` prints the location and how it was chosen. If the workspace doesn't
exist, offer `init` (and suggest setting `CLAUDE_COACH_HOME` first if the
athlete wants syncing).

**No local files available** (e.g. Claude.ai without the desktop app): skip
this skill and use the attach-`athlete.yaml` workflow in the other skills.

## Rules

- **Profile** (`athlete.yaml`): read it with `read-profile`, which prints a
  fingerprint. Save changes with `write-profile <file> --expect <fingerprint>`.
  If it refuses because the profile changed (another session, or a sync),
  read it again, re-apply the change on top and retry; never overwrite.
  Every save keeps the previous version in `history/`.
- **Entries** (`plans`, `reviews`, `adjustments`) are new dated files, never
  edited: `new-entry plans <file> --week 2026-W49`. Saving a second plan for
  the same week creates `2026-W49.r2.md`; the newest revision counts.
- **Drafts** (`drafts/`): the scheduled weekly run's proposed next week,
  awaiting the athlete's check-in and approval. Never treat a draft as the
  agreed plan; only `plans/` counts. `weekly-run` prints which weeks the
  weekly run reviews and drafts and what's already done.
- **Sync conflicts**: `status` lists conflicted copies of the profile made by
  sync tools (e.g. `athlete (conflicted copy).yaml`, `athlete 2.yaml`). If
  any appear, stop and ask the athlete which version is right before writing.
- **Data**: the athlete drops exports (intervals.icu CSV, `.fit`) in `data/`.
  Import them into the activity store (below) rather than analysing a single
  export.
- **Workout files** go in `workouts/<week>/` (a revision in `workouts/<week>.r2/`).
- **Privacy**: never copy workspace contents into the repository or any
  public place.

## Activity store

Completed activities live in `activities/`, one JSON file per activity by
month, managed by `scripts/activity_store.py`:

```
python3 scripts/activity_store.py import-csv <workspace>/data/<export>.csv
python3 scripts/activity_store.py import-fit <workspace>/data/ --ftp <W> [--ftp-indoor <W>]   # or .fit / .fit.gz files
python3 scripts/activity_store.py csv --since <YYYY-MM-DD> > <tmp>.csv
python3 scripts/activity_store.py stats | list [--since --until --sport --all]
```

- **Import every new export** in `data/`. Importing is safe to repeat: known
  activities are recognised by source and ID, so overlapping exports only add
  what's new (and update an activity whose numbers changed upstream). An
  export only needs to cover the days since the last import.
- **`.fit` files**: one record per session (a multi-sport file gives several);
  the original file is kept next to its record. Non-activity files (workouts,
  courses) are skipped with a note.
- **FTP for `.fit` load**: always pass the athlete's cycling FTP from the
  profile: `--ftp` with the outdoor FTP and, if the profile has an indoor
  one, `--ftp-indoor` (resolution rules: "Which cycling FTP" in
  `athlete-intake/references/profile-schema.md`). Cycling load is then computed from NP and that FTP, because
  device FTP settings are often stale; the device's TSS, IF and FTP are kept
  in `extra`. Without `--ftp`, the device's TSS is used, or NP with the
  device's FTP. Runs never use the cycling FTP. NP is worked out from 1 s
  power when the device didn't write it (Zwift doesn't). `extra.load_basis`
  says how load was found. If the import reports a device FTP that differs
  from the profile, tell the athlete their device setting may need updating. If the file has no usable local time (Zwift
  writes none), the start is converted with the computer's time zone and the
  import says so; check it if the athlete travelled.
- **Same activity, two sources** (intervals.icu export and the device's
  `.fit`, or watch and head unit): same sport, start within 2 minutes. Both
  records stay; queries and `csv` count it once, preferring intervals.icu,
  then the recording with power, then the longer one. `list --all` shows the
  hidden ones. Don't delete duplicates by hand.
- **Analyse from the store**, not from a single export: `csv --since` writes
  the chosen window in intervals.icu format for `intervals_csv.py`
  (`training-review`), so reviews can use the whole history.
- The store keeps a fast index in a local, non-synced cache folder; it
  rebuilds itself when files change (`reindex` forces it). Never put the index
  in the workspace.
- With the intervals.icu tools (`intervals-icu`), `sync_activities` writes
  the same records as the CSV import, straight from the API.

## Wellness history

Daily wellness (HRV, resting HR, sleep, readiness) lives in `wellness/`, one
JSON file per month, written by the intervals.icu tools (`sync_wellness`)
and read with `scripts/wellness_store.py list --since <date>`. Without the
intervals.icu connection it stays empty; reviews then rely on what the
athlete reports.

## Setup check

`scripts/coach_doctor.py [--format json]` checks Python, the workspace,
the profile, sync conflicts, data freshness, the weekly state, and
environment variables set only in shell profiles (which the desktop app and
scheduled runs don't read). It never prints a secret. When something isn't
working, run it and give the athlete its fixes (`/coach-doctor`).

## Formats

Plans, reviews and adjustments: `references/entry-formats.md`.
