"""v6.4.20 docs guards: PATH, test command, honesty qualifiers, parity."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCOPE = [
    "README.md", "README.pt-BR.md", "AGENTS.md", "CLAUDE.md",
    "docs/ARCHITECTURE.md", "docs/BENCHMARK.md", "docs/BRAINSTORM.md",
    "docs/CINEMA.md", "docs/COMPARISON.md", "docs/ECOSYSTEM.md",
    "docs/FLOW.md", "docs/MOTION-BROLL-3D.md", "docs/ROADMAP.md",
    "docs/SCENE-LIBRARY.md", "docs/STUDIO.md", "docs/TRACKING-AUDIO.md",
    "docs/VOICE.md", "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md",
    "docs/WORKFLOWS.md",
]
DRY_RUN_LIST = "broll render"
CODEX_GLOBAL = "codex mcp add reelforge -- /absolute/path/reelforge mcp"


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


class Docs6420(unittest.TestCase):
    def test_setup_path_warning_in_three_files(self):
        # Setup-ReelForge.ps1 installs into the clone's .venv, which is
        # not on PATH while plugin/MCP call plain `reelforge`.
        for name in ("README.md", "README.pt-BR.md",
                     "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"):
            text = read(name)
            self.assertIn("Setup-ReelForge.ps1", text, name)
            self.assertIn(r".venv\Scripts", text, name)
            self.assertIn("PATH", text, name)
            self.assertIn("install.ps1", text, name)

    def test_unittest_discover_documented_no_bare(self):
        for name in ("README.md", "README.pt-BR.md", "CLAUDE.md"):
            # v6.4.45: python3 (Mac) / py (Windows), never bare python.
            self.assertIn("python3 -m unittest discover -s tests",
                          read(name), name)
            self.assertIn("py -m unittest discover -s tests",
                          read(name), name)
        bare = re.compile(r"(?<!py )(?<!python3 )python -m unittest(?!\s+discover)")
        for name in SCOPE:
            self.assertIsNone(bare.search(read(name)),
                              f"bare 'python -m unittest' in {name}")

    def test_supera_qualified(self):
        pt = flat(read("README.pt-BR.md"))
        self.assertNotIn("analisa, supera,", pt)
        self.assertIn("constrói para superar", pt)
        self.assertIn("medida no loop de QA, nunca garantida", pt)
        agents = flat(read("AGENTS.md"))
        self.assertIn("designed to surpass", agents)
        self.assertIn("measured in the QA loop, never guaranteed", agents)

    def test_privacy_by_default(self):
        self.assertIn("by default your media never leaves",
                      flat(read("README.md")))
        self.assertIn("por padrão sua mídia nunca sai",
                      flat(read("README.pt-BR.md")))
        comparison = flat(read("docs/COMPARISON.md"))
        self.assertIn("local by default", comparison)
        self.assertIn("no uploads by ReelForge by default", comparison)
        self.assertNotIn("fully local", comparison)
        self.assertIn("ReelForge itself uploads nothing",
                      flat(read("docs/TRACKING-AUDIO.md")))
        self.assertIn("ReelForge itself uploads nothing",
                      flat(read("docs/ARCHITECTURE.md")))
        self.assertIn("provider (Anthropic/OpenAI)",
                      flat(read("docs/ARCHITECTURE.md")))

    def test_dry_run_with_list(self):
        for name in ("README.md", "README.pt-BR.md", "CLAUDE.md",
                     "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md",
                     "docs/ARCHITECTURE.md", "docs/COMPARISON.md"):
            self.assertIn(DRY_RUN_LIST, flat(read(name)), name)

    def test_codex_global_route(self):
        for name in ("README.md", "AGENTS.md",
                     "docs/FLOW.md", "docs/ECOSYSTEM.md",
                     "docs/WORKFLOWS.md"):
            self.assertIn(CODEX_GLOBAL, read(name), name)
        self.assertIn("codex mcp add reelforge -- "
                      "/caminho/absoluto/reelforge mcp",
                      read("README.pt-BR.md"))

    def test_clean_machine_before_plugin(self):
        flow = read("docs/FLOW.md")
        self.assertLess(flow.index("Clean machine first"),
                        flow.index("/plugin marketplace add"))
        en = read("README.md")
        section = en[en.index("## Install inside"):]
        self.assertLess(section.index("Clean machine first"),
                        section.index("/plugin marketplace add"))
        pt = read("README.pt-BR.md")
        self.assertLess(pt.index("Máquina limpa primeiro"),
                        pt.index("/plugin marketplace add"))

    def test_no_two_minutes_claim(self):
        for name in SCOPE:
            self.assertNotIn("~2 minutes", read(name), name)
            self.assertNotIn("~2 minutos", read(name), name)

    def test_pt_br_parity(self):
        pt = read("README.pt-BR.md")
        for heading in ("## Motor cinema", "## Transcrição",
                        "## Layout do projeto", "## Contribuindo",
                        "## Status honesto"):
            self.assertIn(heading, pt)
        # one-command installers, manual pipeline, header links
        self.assertIn("irm https://raw.githubusercontent.com/", pt)
        self.assertIn("curl -fsSL https://raw.githubusercontent.com/", pt)
        self.assertIn(r".venv\Scripts\reelforge.exe plan", pt)
        self.assertIn("Render-Example.ps1", pt)
        for link in ("docs/STUDIO.md", "docs/BENCHMARK.md",
                     "docs/SCENE-LIBRARY.md", "docs/BRAINSTORM.md",
                     "docs/FLOW.md", "docs/ECOSYSTEM.md",
                     "docs/CINEMA.md", "CONTRIBUTING.md"):
            self.assertIn(link, pt)
        # honest status: no overall-surpass claim, niche stated
        self.assertIn("não alegamos tê-los superado no geral", flat(pt))

    def test_transcribe_fallback_en_and_pt(self):
        en = flat(read("README.md"))
        self.assertIn("[transcribe]", en)
        self.assertIn("falling back to the core package", en)
        self.assertIn("transcription stays unavailable", en)
        pt = flat(read("README.pt-BR.md"))
        self.assertIn("[transcribe]", pt)
        # Windows and Mac setup both carry the fallback detail
        self.assertGreaterEqual(pt.count("fallback"), 2)


if __name__ == "__main__":
    unittest.main()
