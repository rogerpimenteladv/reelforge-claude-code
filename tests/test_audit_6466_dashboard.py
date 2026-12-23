"""Guards v6.4.66: dashboard reconstruído, passo a passo por IA de cara."""
import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs/index.html").read_text(encoding="utf-8")

class DashboardRebuildTests(unittest.TestCase):
    def test_step_by_step_first(self):
        self.assertLess(HTML.index('id="comecar"'), HTML.index('id="pipeline"'))
        for s in ["Claude Code Desktop", "Codex Desktop", "Terminal / CLI",
                  "/plugin marketplace add rogerpimenteladv/reelforge-claude-code",
                  "/plugin install reelforge-claude-code@reelforge",
                  "/reelforge-claude-code:doctor", "AGENTS.md + MCP",
                  "pip install reelforge-claude-code==6.4.66", "dashboard v89"]:
            self.assertIn(s, HTML)
    def test_features_preserved(self):
        for s in ['id="builder"', 'id="demos"', 'id="prompts"', 'id="scenes"',
                  'id="captions"', 'id="benchmark"', 'id="ecosystem"',
                  'id="flow"', 'id="faq"', 'id="langBtn"', 'id="paletteBtn"']:
            self.assertIn(s, HTML)
    def test_no_virality_promise(self):
        self.assertIn("Sem promessa de viralização", HTML)

if __name__ == "__main__":
    unittest.main()
