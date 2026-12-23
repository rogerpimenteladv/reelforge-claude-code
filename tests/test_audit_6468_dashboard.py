"""Guards v6.4.68: reconstrução visual total do dashboard (v91)."""
import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs/index.html").read_text(encoding="utf-8")

class DashboardV91Tests(unittest.TestCase):
    def test_cinematic_hero(self):
        for s in ['class="hero"', 'id="orbCanvas"', "orb-fallback",
                  "O vídeo nasce", "Não da timeline.",
                  "prefers-reduced-motion", 'id="progressBar"',
                  "dashboard v91", "6.4.68"]:
            self.assertIn(s, HTML)
    def test_chapters_and_step_by_step(self):
        self.assertLess(HTML.index('id="comecar"'), HTML.index('id="pipeline"'))
        for s in ["Capítulo 00", "Claude Code Desktop", "Codex Desktop",
                  "Terminal / CLI", "AGENTS.md + MCP",
                  "pip install reelforge-claude-code==6.4.68"]:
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
