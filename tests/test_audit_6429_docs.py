"""Guards for the v6.4.29 docs fixes (orchestrator-applied)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Docs6429(unittest.TestCase):
    def test_render_smoke_three_oses_and_installer_limit(self):
        en, pt = read("README.md"), read("README.pt-BR.md")
        self.assertNotIn("on Ubuntu\nonly", en)
        self.assertNotIn("só no\nUbuntu", pt)
        self.assertIn("never executed on a clean machine", en)
        self.assertIn("nunca executados em máquina", pt)

    def test_claude_first_interaction_order(self):
        claude = read("CLAUDE.md")
        i = claude.index("First interaction:")
        seg = claude[i:i + 400]
        self.assertLess(seg.index("install first"),
                        seg.index("companion ecosystem"))
        self.assertLess(seg.index("companion ecosystem"),
                        seg.index("3 modes"))

    def test_pt_readme_structural_parity(self):
        pt = read("README.pt-BR.md")
        heads = [ln for ln in pt.splitlines() if ln.startswith("## ")]
        order = ["## Codex Desktop", "## Fluxo completo",
                 "## Primeira interação", "## Instalar dentro do Claude Code",
                 "## Motor cinema"]
        idx = [next(i for i, h in enumerate(heads) if h.startswith(o))
               for o in order]
        self.assertEqual(idx, sorted(idx))
        self.assertEqual(pt.count("## Fluxo completo"), 1)

    def test_pt_hero_absolute_and_punctuation(self):
        pt = read("README.pt-BR.md")
        self.assertIn(
            'src="https://raw.githubusercontent.com/rogerpimenteladv/'
            'reelforge-claude-code/main/assets/hero.webp"', pt)
        self.assertNotIn("da Apple.:", pt)

    def test_claude_installer_root_pin_and_allowed_tools(self):
        claude = read("CLAUDE.md")
        self.assertIn("one-command installer at the repo root", claude)
        self.assertRegex(claude, r"pip install reelforge-claude-code==\d+\.\d+\.\d+")
        self.assertIn("not a sandbox", claude)

    def test_pyproject_documentation_url(self):
        self.assertIn(
            'Documentation = "https://rogerpimenteladv.github.io/'
            'reelforge-claude-code/"', read("pyproject.toml"))

    def test_render_timeout_documented(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/ARCHITECTURE.md"):
            self.assertIn("--render-timeout", read(rel), rel)


if __name__ == "__main__":
    unittest.main()
