"""Guards for the v6.4.50 audit round (dashboard/docs/plugin)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("docs/index.html")

    def test_print_selector_exists(self):
        self.assertIn("#sceneHint,.scenePreviewHint{display:none!important}", self.html)
        self.assertNotIn(".sceneHintLine", self.html)

    def test_md_links_are_blob_urls(self):
        for name in ("PROMPT-BANK.md", "BENCHMARK.md", "COMPARISON.md"):
            self.assertIn(f"blob/main/docs/{name}", self.html)
            self.assertNotIn(f'href="{name}"', self.html)

    def test_placeholder_and_stats_locale(self):
        self.assertIn("::placeholder{color:var(--muted);opacity:1}", self.html)
        self.assertIn("toLocaleString", self.html)
        self.assertIn("dataset.n", self.html)

    def test_palette_hover_and_empty_role(self):
        self.assertIn("onmouseenter", self.html)
        self.assertIn('none.setAttribute("role","option")', self.html)

    def test_raf_loops_stop(self):
        self.assertEqual(self.html.count("let rafOn=false"), 2)
        self.assertIn("cards.some(s=>s.onScreen&&(s.playing||!s.drawn))",
                      self.html)

    def test_copy_fallback_fixed_and_mono(self):
        self.assertIn("position:fixed;opacity:0;pointer-events:none",
                      self.html)
        self.assertIn("mono:true", self.html)
        self.assertIn("Courier New", self.html)


class DocsTests(unittest.TestCase):
    def test_benchmark_approximations_marked(self):
        bench = read("docs/BENCHMARK.md")
        for approx in ("~0 |", "~1,403", "~10,821", "~1,581"):
            self.assertIn(approx, bench)

    def test_unpinned_qualifier_everywhere(self):
        for rel in ("docs/ECOSYSTEM.md", "docs/WORKFLOWS.md", "AGENTS.md"):
            self.assertIn("unpinned on purpose", read(rel), rel)
        self.assertNotIn("reelforge-claude-code==", read("AGENTS.md"))

    def test_studio_motion_timing(self):
        studio = read("docs/STUDIO.md")
        self.assertIn("--start <tempo-da-frase-de-apresentação>", studio)
        self.assertIn("--start <tempo-da-frase-do-número>", studio)

    def test_flow_ai_label_all_modes(self):
        self.assertEqual(
            read("docs/FLOW.md").count("AI label reminder"), 3)

    def test_readme_mcp_and_links(self):
        self.assertIn("9 MCP tools", read("README.md"))
        self.assertIn("9 tools do MCP", read("README.pt-BR.md"))
        for rel in ("README.md", "README.pt-BR.md"):
            text = read(rel)
            for doc in ("VOICE.md", "MOTION-BROLL-3D.md",
                        "WORKFLOWS.md", "ROADMAP.md"):
                self.assertIn(doc, text, f"{rel} {doc}")


class PluginTests(unittest.TestCase):
    def test_powershell_application_only(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1",
                    "scripts/windows/Render-Example.ps1"):
            text = read(rel)
            self.assertIn("-CommandType Application", text, rel)
            self.assertNotIn("& py ", text, rel)
            self.assertNotIn("\n    winget @", text, rel)
            self.assertNotIn("\n        winget @", text, rel)

    def test_hook_sanitizes_path_and_python_env(self):
        cmd = json.loads(read("hooks/hooks.json"))[
            "hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        # Builtin-only PATH cleaning (6.4.64): tr/grep/paste would
        # resolve through the inherited PATH being cleaned.
        self.assertIn("for _e in $PATH", cmd)
        self.assertNotIn("grep", cmd.split("unset DYLD")[0])
        self.assertIn("PYTHONSAFEPATH=1", cmd)
        self.assertIn("LD_PRELOAD PYTHONHOME PYTHONPATH", cmd)

    def test_install_sh_git_dyld_pip_cert(self):
        text = read("install.sh")
        for var in ("GIT_EXEC_PATH", "GIT_SSH_COMMAND", "GIT_ASKPASS",
                    "GIT_CONFIG_COUNT", "DYLD_INSERT_LIBRARIES",
                    "PIP_CERT", "PIP_CLIENT_CERT"):
            self.assertIn(var, text, var)

    def test_render_examples_full_python_env(self):
        for rel in ("scripts/macos/render-example.sh",
                    "scripts/windows/Render-Example.ps1"):
            text = read(rel)
            for var in ("PYTHONINSPECT", "PYTHONHASHSEED",
                        "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC"):
                self.assertIn(var, text, f"{rel} {var}")


if __name__ == "__main__":
    unittest.main()
