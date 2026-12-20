"""Traps for the v6.4.31 docs fixes.

Classes: (1) cinema easing claims carry the plan/player-metadata
qualifier (the FFmpeg render is gradient + kinetic title); (2) every
"QA loop until pass" states the ceiling — pass, max iterations, or
the user stops; (3) docs/FLOW.md installer wording matches the
installers (check/install Git via winget/brew; Mac Git may come with
Apple's Command Line Tools); (4) PT/EN README parity — same Features/
Recursos bullet count and order (3-modes + companion-ecosystem
bullets present in EN, zero-dependencies last in both) and the
[transcribe] extra in the EN Codex route B; (5) the documented test
command sets PYTHONPATH=src (POSIX and PowerShell forms).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DOCS = [
    "README.md", "README.pt-BR.md", "AGENTS.md", "CLAUDE.md",
    "docs/ARCHITECTURE.md", "docs/BENCHMARK.md", "docs/BRAINSTORM.md",
    "docs/CINEMA.md", "docs/COMPARISON.md", "docs/ECOSYSTEM.md",
    "docs/FLOW.md", "docs/MOTION-BROLL-3D.md", "docs/PROMPT-BANK.md",
    "docs/ROADMAP.md", "docs/SCENE-LIBRARY.md", "docs/STUDIO.md",
    "docs/TRACKING-AUDIO.md", "docs/VOICE.md",
    "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md", "docs/WORKFLOWS.md",
]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _flat(text):
    return re.sub(r"\s+", " ", text)


def _section(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class EasingQualifierTest(unittest.TestCase):
    def test_claude_md_easing_qualified(self):
        flat = _flat(_read("CLAUDE.md"))
        self.assertIn("easing on every movement in the plan/player "
                      "metadata", flat)
        self.assertIn("animated gradient + kinetic title per scene",
                      flat)
        self.assertNotIn("easing on every movement, original", flat)

    def test_studio_cinema_row_qualified(self):
        flat = _flat(_read("docs/STUDIO.md"))
        self.assertIn("easing/camera live in the plan/player metadata",
                      flat)
        self.assertIn("animated gradient + kinetic title per scene",
                      flat)
        self.assertNotIn("eased scenes", flat)


class QaLoopCeilingTest(unittest.TestCase):
    def test_no_unbounded_until_pass_anywhere(self):
        # Every "until pass(es)" / "até passar" must carry the ceiling
        # (max iterations + user stop) in the same breath.
        for rel in DOCS:
            flat = _flat(_read(rel))
            for m in re.finditer(r"until (?:QA )?passes?\b|até passar\b",
                                 flat):
                window = flat[m.start():m.start() + 140]
                self.assertRegex(
                    window,
                    r"max iterations|máximo de iterações",
                    f"{rel}: unbounded QA loop near {window!r}")
                self.assertRegex(
                    window,
                    r"user stops|usuário parar",
                    f"{rel}: QA loop without user stop near {window!r}")

    def test_named_spots_carry_ceiling(self):
        self.assertIn("loop de QA até passar, atingir o máximo de "
                      "iterações ou o usuário parar",
                      _flat(_read("README.pt-BR.md")))
        self.assertIn("QA-loops (until pass, max iterations reached, "
                      "or the user stops)", _flat(_read("README.md")))
        flow = _flat(_read("docs/FLOW.md"))
        self.assertEqual(flow.count("until pass, max iterations "
                                    "reached, or the user stops"), 2)
        agents = _flat(_read("AGENTS.md"))
        self.assertIn("QA-loop until pass, max iterations reached, "
                      "or the user stops", agents)
        self.assertIn("until QA passes, max iterations are reached, "
                      "or the user stops", agents)


class FlowInstallerGitTest(unittest.TestCase):
    def test_flow_git_check_install_wording(self):
        flat = _flat(_read("docs/FLOW.md"))
        self.assertIn("each checks/installs Git, Python 3.11+ and "
                      "FFmpeg (winget on Windows, brew on Mac; on Mac "
                      "Git may already come with Apple's Command Line "
                      "Tools)", flat)
        self.assertNotIn("each checks Git (on Mac it may come", flat)


class ReadmeParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.en = _read("README.md")
        cls.pt = _read("README.pt-BR.md")
        cls.en_feat = _section(cls.en, "## Features", "## Quick start")
        cls.pt_feat = _section(cls.pt, "## Recursos",
                               "## Começo rápido")

    def test_feature_bullet_counts_match(self):
        en = [l for l in self.en_feat.splitlines()
              if l.startswith("- ")]
        pt = [l for l in self.pt_feat.splitlines()
              if l.startswith("- ")]
        self.assertEqual(len(en), len(pt))

    def test_en_has_modes_and_ecosystem_bullets_in_pt_order(self):
        titles = re.findall(r"^- \*\*(.+?)\*\*", self.en_feat, re.M)
        i = titles.index("Claude Code + Codex native")
        self.assertEqual(titles[i + 1], "First interaction in 3 modes")
        self.assertEqual(titles[i + 2], "Companion ecosystem")
        self.assertEqual(titles[i + 3], "Desktop setup (Windows + Mac)")
        pt_titles = re.findall(r"^- \*\*(.+?)\*\*", self.pt_feat, re.M)
        j = pt_titles.index("Nativo para Claude Code e Codex Desktop")
        self.assertEqual(pt_titles[j + 1],
                         "Primeira interação em 3 modos")
        self.assertEqual(pt_titles[j + 2], "Ecossistema companheiro")

    def test_zero_dependencies_last_in_both(self):
        en_titles = re.findall(r"^- \*\*(.+?)\*\*", self.en_feat, re.M)
        pt_titles = re.findall(r"^- \*\*(.+?)\*\*", self.pt_feat, re.M)
        self.assertEqual(en_titles[-1], "Zero dependencies in the core")
        self.assertEqual(pt_titles[-1], "Zero dependências no core")
        self.assertEqual(en_titles[-2], "Interactive dashboard")
        self.assertEqual(pt_titles[-2], "Dashboard interativo")

    def test_en_codex_route_b_transcribe_extra(self):
        route_b = _section(self.en, "**Route B, your own project",
                           "## The complete flow")
        self.assertIn('pip install "reelforge-claude-code[transcribe]"',
                      route_b)
        self.assertIn("9 tools", route_b)
        pt_route_b = _section(self.pt, "**Rota B, seu próprio projeto",
                              "## Fluxo completo")
        self.assertIn('pip install "reelforge-claude-code[transcribe]"',
                      pt_route_b)


class TestCommandPythonpathTest(unittest.TestCase):
    def test_documented_test_command_sets_pythonpath(self):
        for rel in ("README.md", "README.pt-BR.md", "CLAUDE.md"):
            flat = _flat(_read(rel))
            # v6.4.45: python3 (Mac) / py (Windows) -- bare `python`
            # is missing on a clean Mac and may be the Store stub.
            self.assertIn("PYTHONPATH=src python3 -m unittest discover "
                          "-s tests", flat, rel)
            self.assertIn("$env:PYTHONPATH='src'; py -m unittest "
                          "discover -s tests", flat, rel)

    def test_no_bare_discover_command_left(self):
        # A bare `python -m unittest discover` not preceded by a
        # PYTHONPATH assignment (POSIX prefix or PowerShell $env:)
        # fails on the src/ layout.
        for rel in DOCS:
            flat = _flat(_read(rel))
            self.assertNotIn(" python -m unittest", flat, rel)
            for m in re.finditer(r"(?:python3|py) -m unittest discover", flat):
                before = flat[max(0, m.start() - 40):m.start()]
                self.assertTrue(
                    "PYTHONPATH=src " in before
                    or "$env:PYTHONPATH='src'; " in before,
                    f"{rel}: bare test command near "
                    f"{flat[m.start() - 40:m.start() + 40]!r}")


if __name__ == "__main__":
    unittest.main()
