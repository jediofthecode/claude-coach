# Athlete profile schema (v1)

One athlete, self-coached. Sports: `cycling`, `running`.
Fields marked (opt) may be omitted. Unknown values are left out and listed in
`gaps` — never filled with estimates.

```yaml
schema_version: 1
updated_on: 2026-11-30              # date this profile was last edited

source:
  type: file                        # file (the profile is always a file)
  intervals_icu_athlete_id:         # (opt) e.g. i12345, for future sync

athlete:
  name: Example Athlete             # (opt) first name or nickname
  units: metric                     # metric | imperial
  weight_kg:                        # (opt) only if the user offers it

health:
  cleared_by_doctor: true           # gate for every prescribing skill

goal:
  type: event                       # event | performance | general (season-goals, step 0)
  description: "Gran fondo 120 km / 2000 m"   # or e.g. "FTP to 300 W", "stay fit through winter"
  date: 2027-06-13                  # required for event; optional target/review date otherwise
  sport: cycling

sports:
  cycling:
    experience: intermediate        # beginner | intermediate | advanced
    metrics:
      ftp_w: 250                    # (opt)
      ftp_tested_on: 2026-11-15     # (opt)
      indoor_ftp_w:                 # (opt) only if different indoors (trainer / Zwift)
      indoor_ftp_tested_on:         # (opt)
      max_hr: 185                   # (opt)
      threshold_hr: 168             # (opt)
    equipment: [power_meter, smart_trainer, hr_strap]
    platforms: [zwift]
  running:
    experience: beginner
    focus: road                     # road | trail | mix
    metrics:
      threshold_pace_min_km: "4:50" # (opt) string mm:ss
      threshold_pace_tested_on:     # (opt)
      recent_race:                  # (opt) used to derive threshold pace
        distance_km: 10
        time: "48:30"
        date: 2026-10-05
      max_hr: 188                   # (opt)
      threshold_hr: 172             # (opt)
    equipment: [gps_watch]
    platforms: []

availability:
  hours_per_week: 8
  days:                             # mon..sun; omit days that are off
    tue: { max_minutes: 60, indoor_only: true }
    thu: { max_minutes: 60, indoor_only: true }
    sat: { max_minutes: 180 }
    sun: { max_minutes: 120 }
  indoor_max_minutes: 180           # (opt) longest ride the athlete will do indoors;
                                    # empty = no limit. Longer rides get a capped indoor version.

preferences:
  weekly_table: [day, indoor, outdoor, notes]   # default; athlete may change
  sport_split: { cycling: 70, running: 30 }     # % of training time; multi-sport only
  cross_training_focus:              # (opt) e.g. "running for winter while off the bike"
  indoor_z2_style: intervals        # intervals | steady (asked once)
  workout_files:                    # formats per sport (workout-export)
    cycling: [zwo]                  # any of: zwo, erg, mrc, fit
    running: [fit]                  # fit

season:                             # written by season-goals
  events:
    - name: "Gran fondo"
      date: 2027-06-13
      sport: cycling
      priority: A                   # A | B | C | constraint
      target: "under 4h30"
  phases:
    - name: base                    # base | build | peak | taper | transition | maintenance
      start: 2026-12-07
      end: 2027-02-28
      block_pattern: "3+1"          # from adaptation.block_pattern
      focus: "aerobic volume"       # (opt) what the blocks train, e.g. "FTP: sweet spot -> threshold"

adaptation:                         # learned over time; written by training-review
  # each setting: value, source (default | data | athlete), evidence, updated_on
  block_pattern:
    value: "3+1"                    # load weeks + recovery week
    source: default
  b_race_taper_days:
    value: 4                        # default range 3-5
    source: default
  a_race_taper_days:
    value: 12                       # default range 10-14
    source: default
  running_ramp_limit_pct:
    value: 10                       # hard limit; only the athlete can raise it (waiver)
    source: default
    waiver_accepted_on:             # date, when source is athlete
  recovery_response:
    value: unknown                  # faster | standard | slower | unknown
    source: default
    evidence: []                    # short dated notes from training-review

working_threshold:                  # written by training-review / fitness-assessment
  cycling_ftp_w:                    # may differ from last tested FTP
  cycling_indoor_ftp_w:             # empty = same as cycling_ftp_w
  running_threshold_pace_min_km:
  reason:

progressions:                       # current ladder step per session family (cycling-session)
  cycling:
    sweet_spot: { step: 4, last: 2026-11-25, result: completed }   # completed | repeated | failed
    threshold:  { step: 1, last: null, result: null }

terrain:                            # written by local-scouting; defined by the athlete
  # names, lengths and minutes from home only: never an address or coordinates
  - name: "Aqueduct climb"
    sport: cycling                  # cycling | running | both
    type: climb                     # climb | flat | rolling | loop | trail
    length_km: 3.0
    avg_gradient_pct: 5
    from_home_min: 15
    return_min: 6                   # descent / turnaround, used as recovery
    minutes_at:                     # ridden times preferred over estimates
      threshold: 8.5
      vo2max: 6
    source: ridden                  # ridden | estimated
    when: weekday                   # any | weekday | weekend | days, e.g. [sat, sun]: when it's
                                    # practical to reach (decides which sessions ride as written that day)
    notes: "no lights; descend to repeat"
  - name: "River road"
    sport: cycling
    type: flat
    uninterrupted_min: 22           # flats, rolling roads, loops: how long a steady effort holds without stopping
    from_home_min: 10
    when: any
  - name: "Park hill"
    sport: running
    type: climb
    minutes_at: { run_hill_repeats: 1.5 }
    return_min: 2.5
    when: any

gaps:                               # what intake could not fill
  - running.metrics.threshold_hr
```

## Which cycling FTP

Some athletes hold a different FTP indoors (trainer, Zwift) than outdoors;
it is commonly lower indoors (heat, fixed position, no coasting), but only
record one the athlete has measured or already uses. Every skill resolves FTP
the same way:

- **Outdoor ride**: `working_threshold.cycling_ftp_w`, else
  `sports.cycling.metrics.ftp_w`.
- **Indoor ride**: `working_threshold.cycling_indoor_ftp_w`, else
  `sports.cycling.metrics.indoor_ftp_w`, else the outdoor FTP above.
- No indoor FTP set means one FTP for everything: don't invent a split.

## intervals.icu values

The profile is never synced from intervals.icu. `athlete_settings`
(`intervals-icu`) maps the platform's per-sport settings onto these fields
(`ftp_w`, `indoor_ftp_w`, `threshold_hr` from LTHR, `max_hr`,
`threshold_pace_min_km`); intake offers them as suggestions and each weekly
review compares them. The athlete confirms any value before it is written.
