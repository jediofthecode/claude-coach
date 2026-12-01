"""Repo-wide checks on SKILL.md text that more than one skill must agree on."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORE = ROOT / "plugins/coach-core/skills"

# Must match claude-ai/project-instructions.md (tools/test_build.py checks that side).
SAVE_LINE = "⬇ Save this athlete.yaml; it replaces your old one (in a Coach Project, replace the file there too)."

# Skills that can change athlete.yaml. Add a skill here when it starts changing the profile.
PROFILE_WRITERS = ["athlete-intake", "season-goals", "local-scouting", "training-review",
                   "fitness-assessment", "weekly-plan", "workout-export"]


class SaveProfileLineTest(unittest.TestCase):
    def test_every_profile_writer_ends_with_the_save_line(self):
        for name in PROFILE_WRITERS:
            text = (CORE / name / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn("## Saving the profile", text)
                section = text.split("## Saving the profile", 1)[1].split("\n## ", 1)[0]
                self.assertIn(SAVE_LINE, section)
                self.assertIn("With a coach workspace", section)  # saved automatically there
                self.assertIn("write-profile", section)

    def test_read_only_skills_do_not_ask_to_save(self):
        for name in ["status-check", "plan-adjust", "session-review"]:
            with self.subTest(skill=name):
                self.assertNotIn(SAVE_LINE, (CORE / name / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
