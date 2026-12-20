"""Guards v6.4.40 docs: dry-run taxonomy includes mix sfx; --fit values."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAXONOMY = ["README.md", "README.pt-BR.md", "AGENTS.md", "CLAUDE.md",
            "docs/ARCHITECTURE.md", "docs/COMPARISON.md",
            "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Docs6440(unittest.TestCase):
    def test_dry_run_taxonomy_includes_mix_sfx(self):
        for rel in TAXONOMY:
            with self.subTest(rel=rel):
                self.assertIn("mix render/sfx", read(rel))

    def test_mix_sfx_documented_in_studio_and_tracking_audio(self):
        self.assertIn("mix render\\|sfx", read("docs/STUDIO.md"))
        self.assertIn("reelforge mix sfx", read("docs/TRACKING-AUDIO.md"))

    def test_fit_values_are_real_choices(self):
        readme = read("README.md")
        self.assertIn("cover / contain / blur", readme)
        self.assertNotIn("blur-fill", readme)


if __name__ == "__main__":
    unittest.main()
