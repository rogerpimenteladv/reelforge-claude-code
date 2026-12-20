"""Guards v6.4.45 (docs/dashboard): python3/py test command, Codex
route qualifier, caption-margin troubleshooting, clean-Mac wording,
demo aria-label uses the visible (translated) title."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(rel):
    return re.sub(r"\s+", " ", read(rel))


class TestPythonCommand(unittest.TestCase):
    def test_no_bare_python_anywhere(self):
        for rel in ("README.md", "README.pt-BR.md", "CLAUDE.md",
                    "docs/PROMPT-BANK.md", "docs/VOICE.md",
                    "docs/index.html", "src/reelforge/prompts.py"):
            text = read(rel)
            self.assertNotIn(" python -m unittest", text, rel)
            self.assertNotIn("python --version", text, rel)
            self.assertNotIn("python openvoice_convert.py", text, rel)

    def test_os_specific_forms_present(self):
        for rel in ("README.md", "README.pt-BR.md", "CLAUDE.md"):
            self.assertIn("python3 -m unittest discover -s tests",
                          flat(rel), rel)
            self.assertIn("py -m unittest discover -s tests",
                          flat(rel), rel)


class TestCodexRouteQualifier(unittest.TestCase):
    def test_config_toml_qualified_as_clone_route(self):
        for rel in ("README.md", "README.pt-BR.md",
                    "docs/ECOSYSTEM.md", "docs/WORKFLOWS.md"):
            text = flat(rel)
            self.assertIn(".codex/config.toml", text, rel)
            self.assertTrue(
                "global" in text.lower() and "own project" in text
                or "globalmente" in text or "registro" in text, rel)


class TestCaptionMargin(unittest.TestCase):
    def test_no_nonexistent_margin_control(self):
        text = read("docs/WINDOWS-CLAUDE-CODE-DESKTOP.md")
        self.assertNotIn("raise the caption margin", text)
        self.assertIn("MarginV", text)


class TestCleanMacWording(unittest.TestCase):
    def test_both_antecedent_explicit(self):
        for rel in ("README.md", "docs/FLOW.md", "CLAUDE.md"):
            text = flat(rel)
            self.assertNotIn("on a clean Mac both are missing", text,
                             rel)
            self.assertIn("Python 3.11+ and FFmpeg are missing", text,
                          rel)


class TestDemoAriaVisibleTitle(unittest.TestCase):
    def test_sync_demo_aria_uses_visible_title(self):
        html = read("docs/index.html")
        start = html.index("const syncDemo=")
        segment = html[start:html.index("syncDemo();", start)]
        self.assertIn('el.querySelector(".demoTitle").textContent',
                      segment)
        self.assertIn('dataset.ptAria', segment)
        # aria-label must use the visible title var, not raw PT title
        aria = segment[segment.index('setAttribute("aria-label"'):]
        self.assertIn("+vt)", aria)
        self.assertNotIn("+title)", aria)


if __name__ == "__main__":
    unittest.main()
