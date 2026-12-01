# Authoring guide for this repo

Start each session with `docs/handoff.md`: where things stand and the ordered roadmap of upcoming changes. Update it when you finish a roadmap item or learn something the next session needs.

- Every skill lives at `plugins/<plugin>/skills/<name>/SKILL.md` with `name` and `description` frontmatter; `name` matches the folder.
- Descriptions say *when* to use the skill; keep them under ~200 characters.
- Core skills never hard-code a sport. Sport detail belongs in `coach-<sport>`.
- Every skill that prescribes training defers to `coaching-safety`.
- No personal athlete data in the repo; examples go in `profiles/examples/`.
- Deterministic work (file formats, zone maths) goes in `scripts/` next to the skill, with tests.
- Bump the plugin version in `plugin.json` on every change that ships.
- A script used by more than one skill has one source (in the skill that owns it). Other skills get a generated copy: list it in `shared-scripts.json` and run `python3 build.py sync`. Never edit a file marked GENERATED.
- Before committing: `python3 build.py check`, the repo tests (`python3 -m unittest discover -s tools -p 'test_*.py'`), each skill's tests (`python3 -m unittest discover -s <skill>/tests`) and `claude plugin validate` on changed plugins.
- A skill that changes `athlete.yaml` has a "Saving the profile" section (workspace: `write-profile`; Claude.ai: the whole file and the ⬇ Save line) and is listed in `tools/test_skills.py`.
- Skills must work in two modes: with a coach workspace (local files via `coach-workspace`) and without one (attached `athlete.yaml`, e.g. Claude.ai). Never assume the workspace exists.
- Commands in `plugins/coach-core/commands/` orchestrate skills for Claude Code; keep coaching rules in the skills, not the commands.
