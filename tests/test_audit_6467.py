"""Loop guards v6.4.68 (9-front fan-out over 6.4.66).

Dashboard v89 regressions: chapter-00 h2/copy buttons untranslated,
false copy feedback, Codex pin vs AGENTS.md unpinned (Claude route
unpinned in section 08), quick-search missing chapter 00, tabs
without ARIA wiring/keyboard, onboard example unlabeled.
Code: ecosystem git commands missed half the dangerous GIT_* vars
the installers clear. Security: HF env cleared after the
faster_whisper import (hub reads env at import) + XDG_CACHE_HOME/
tokens missing; hook ${CLAUDE_PLUGIN_ROOT} textual substitution
inside double quotes executes $(...) in the install path.
Docs/plugin/render clean; publication/CI/journey: main 6.4.66 vs
release/PyPI 6.4.63, CI #117 queued on macOS capacity.
"""
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


class Dashboard6467(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("docs", "index.html")

    def test_chapter00_i18n(self):
        self.assertIn(
            '"Use o ReelForge na sua IA, passo a passo":'
            '"Use ReelForge in your AI, step by step"', self.html)
        self.assertIn("#styleChips button,.copy-btn", self.html)

    def test_copy_feedback_uses_copytxt(self):
        self.assertIn("window.__rfCopyTxt=copyTxt;", self.html)
        self.assertIn("window.__rfCopyTxt(b.dataset.copy,b)", self.html)
        self.assertNotIn("then(done,done)", self.html)

    def test_pin_only_claude_route(self):
        codex = self.html.split('data-panel="codex"', 1)[1] \
            .split('data-panel="cli"', 1)[0]
        self.assertNotIn("reelforge-claude-code==", codex)
        self.assertIn("pip install reelforge-claude-code</code>", codex)
        self.assertIn(
            "pip install reelforge-claude-code==6.4.68</code> — "
            "o plugin sozinho", self.html)

    def test_quick_search_chapter00(self):
        self.assertIn('["Começar — passo a passo por IA","#comecar"',
                      self.html)

    def test_tabs_aria_and_keyboard(self):
        for ai in ("claude", "codex", "cli"):
            self.assertIn(f'id="tab-{ai}" aria-controls="panel-{ai}"',
                          self.html)
            self.assertIn(
                f'role="tabpanel" id="panel-{ai}" '
                f'aria-labelledby="tab-{ai}"', self.html)
        self.assertIn("ArrowRight", self.html)

    def test_onboard_example_labeled(self):
        self.assertIn("Exemplo abaixo: modo 1", self.html)


class CodeSecurity6467(unittest.TestCase):
    def test_ecosystem_git_vars_parity(self):
        from reelforge.ecosystem import catalog
        row = catalog()[0]
        cmds = " ".join(row["install_commands"]) \
            + " " + row["install_windows"]
        install = read("install.sh")
        block = install.split("for git_var in ", 1)[1] \
            .split("; do", 1)[0]
        for var in re.findall(r"\b(?:GIT_[A-Z0-9_]+|PAGER)\b", block):
            if var in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
                continue  # pointed at null device, not unset
            self.assertIn(var, cmds, var)

    def test_hf_env_cleared_before_import(self):
        cli = read("src", "reelforge", "cli.py")
        self.assertLess(cli.index('"XDG_CACHE_HOME"'),
                        cli.index("from faster_whisper import"))
        for var in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN",
                    "HF_TOKEN_PATH", "HF_XET_CACHE",
                    "HF_ASSETS_CACHE"):
            self.assertIn(f'"{var}"', cli)
        self.assertIn("already imported in this process", cli)

    def test_hook_no_textual_placeholder_in_dquotes(self):
        hooks = json.loads(read("hooks", "hooks.json"))
        cmd = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertNotIn('"${CLAUDE_PLUGIN_ROOT}/', cmd)
        self.assertIn('H="$CLAUDE_PLUGIN_ROOT/hooks/qa_reminder.py"',
                      cmd)
        self.assertIn('[ -n "$CLAUDE_PLUGIN_ROOT" ] || exit 0', cmd)


if __name__ == "__main__":
    unittest.main()
