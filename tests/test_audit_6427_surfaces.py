import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Surfaces6427(unittest.TestCase):
    def test_builder_tracking_output_basename_matches_edl_source(self):
        html = read("docs/index.html")
        self.assertNotIn("work/tracked.mp4", html)
        self.assertIn("work/source.mp4", html)

    def test_safe_zone_wording_not_inverted(self):
        html = read("docs/index.html")
        self.assertNotIn("fora das zonas seguras", html)
        self.assertIn("dentro da zona segura", html)

    def test_en_builder_labels_reflect_qa_state(self):
        html = read("docs/index.html")
        # v6.4.28: build() reads qa state + current language itself.
        self.assertIn('const qa=$("#qaChk").checked', html)
        self.assertIn("window.__rfLang", html)
        self.assertIn("work/approval.html", html)
        self.assertIn("no approval/QA files are generated", html)

    def test_preview_comment_qualified(self):
        self.assertIn("menos de 0,5s", read("docs/index.html"))

    def test_readme_cinema_demos_qualified(self):
        self.assertIn("illustrative canvas previews", read("README.md"))
        self.assertIn("prévias ilustrativas em canvas", read("README.pt-BR.md"))

    def test_studio_subcommands_and_trademarks(self):
        studio = read("docs/STUDIO.md")
        self.assertIn("reelforge tracking detect", studio)
        self.assertIn("reelforge mix render", studio)
        self.assertIn("Codex is a trademark", read("README.md"))
        self.assertIn("Codex é marca da OpenAI", read("README.pt-BR.md"))

    def test_voice_consent_gate_explained(self):
        for rel in [
            ".claude/commands/voice.md",
            ".claude/commands/studio.md",
            ".claude/skills/voice-cloning/SKILL.md",
            ".claude/skills/video-editing/SKILL.md",
        ]:
            self.assertIn("deliberately not pre-approved", read(rel), rel)

    def test_installers_and_doctor_and_setup_honesty(self):
        for rel in ["install.sh", "install.ps1"]:
            self.assertIn("copy AGENTS.md and CLAUDE.md", read(rel), rel)
        self.assertIn("claude mcp add --scope user", read(".claude/commands/doctor.md"))
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("NOT fully working yet", setup)
        self.assertNotIn("ReelForge works, but", setup)


if __name__ == "__main__":
    unittest.main()
