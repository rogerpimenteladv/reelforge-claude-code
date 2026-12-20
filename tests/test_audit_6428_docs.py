# -*- coding: utf-8 -*-
"""Audit v6.4.28 docs locks: brew/winget prerequisites, engine-first
own-project route, PT route B order, STUDIO analyze/qa sequence,
plugin-without-installer, ecosystem-before-mode order."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(rel):
    return re.sub(r"\s+", " ", read(rel))


class TestMacBrewQualified(unittest.TestCase):
    def test_brew_truth_in_readmes_flow_claude(self):
        for rel in ("README.md", "docs/FLOW.md", "CLAUDE.md"):
            t = flat(rel)
            self.assertIn("only needed if usable Git", t, rel)
            # v6.4.45: antecedent explicit (was ambiguous "both")
            self.assertIn("on a clean Mac Python 3.11+ and FFmpeg "
                          "are missing", t, rel)
            self.assertIn("https://brew.sh", t, rel)
            self.assertIn("does not install Homebrew itself", t, rel)
            self.assertIn("Command Line Tools", t, rel)
        pt = flat("README.pt-BR.md")
        self.assertIn("só é necessário se faltar Git utilizável", pt)
        self.assertIn("num Mac limpo faltam", pt)
        self.assertIn("https://brew.sh", pt)
        self.assertIn("não o instala", pt)
        self.assertIn("Command Line Tools", pt)


class TestWindowsWinget(unittest.TestCase):
    def test_winget_requirement(self):
        for rel in ("README.md", "docs/FLOW.md",
                    "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"):
            t = flat(rel)
            self.assertIn("Requires winget (App Installer from the Microsoft "
                          "Store, standard on Windows 11); without it, install "
                          "Git, Python 3.11+ and FFmpeg manually first", t, rel)
        pt = flat("README.pt-BR.md")
        self.assertIn("Requer winget (App Installer da Microsoft Store, padrão "
                      "no Windows 11); sem ele, instale Git, Python 3.11+ e FFmpeg "
                      "manualmente antes", pt)


class TestEngineBeforeMcp(unittest.TestCase):
    def test_own_project_route_installs_engine_first(self):
        for rel in ("AGENTS.md", "docs/ECOSYSTEM.md", "docs/WORKFLOWS.md"):
            t = flat(rel)
            self.assertIn("install the engine first", t, rel)
            self.assertIn("pip install reelforge-claude-code", t, rel)
            self.assertIn("before registering the MCP server", t, rel)
            self.assertIn("need the `reelforge` binary", t, rel)
            self.assertLess(t.index("install the engine first"),
                            t.index("codex mcp add"), rel)


class TestPtRouteBOrder(unittest.TestCase):
    def test_pip_install_starts_route_b(self):
        t = flat("README.pt-BR.md")
        route_b = t[t.index("Rota B, seu próprio projeto"):]
        self.assertLess(route_b.index("pip install reelforge-claude-code"),
                        route_b.index("codex mcp add"))
        self.assertIn("instala o motor primeiro", route_b[:200])


class TestStudioSequence(unittest.TestCase):
    def test_analyze_before_render_and_qa_analysis(self):
        t = read("docs/STUDIO.md")
        self.assertIn("reelforge analyze work/transcript.json "
                      "-o work/analysis.json", t)
        self.assertLess(t.index("reelforge analyze"),
                        t.index("reelforge render"))
        self.assertIn("reelforge qa --edl work/edl.json "
                      "--analysis work/analysis.json", t)
        f = flat("docs/STUDIO.md")
        self.assertIn("`reelforge qa` validates the plan", f)
        self.assertIn("not the MP4", f)
        self.assertIn("reelforge probe", f)
        self.assertIn("reelforge preview", f)


class TestPluginWithoutInstaller(unittest.TestCase):
    def test_plugin_route_needs_pip_install(self):
        t = flat("docs/WINDOWS-CLAUDE-CODE-DESKTOP.md")
        self.assertIn("plugin does not embed the CLI/MCP engine", t)
        self.assertIn("if you did not run the one-command installer above, "
                      "also run `pip install reelforge-claude-code==", t)


class TestEcosystemBeforeMode(unittest.TestCase):
    def test_order_aligned_with_flow(self):
        for rel in ("AGENTS.md", "docs/ECOSYSTEM.md"):
            t = flat(rel)
            self.assertIn("install first", t, rel)
            self.assertIn("offer the 13 companion", t, rel)
            self.assertIn("only what the user approves (consent)", t, rel)
            self.assertLess(t.index("install first"),
                            t.index("offer the 13 companion"), rel)
            self.assertLess(t.index("offer the 13 companion"),
                            t.index("choose 1 of the 3 modes"), rel)
        agents = read("AGENTS.md")
        self.assertLess(agents.index("## Ecosystem"),
                        agents.index("## First interaction"))
        eco = read("docs/ECOSYSTEM.md")
        self.assertLess(eco.index("## Companion ecosystem"),
                        eco.index("## First interaction"))


if __name__ == "__main__":
    unittest.main()
