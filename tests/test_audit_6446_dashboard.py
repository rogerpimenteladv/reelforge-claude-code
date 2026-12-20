"""Guards for audit round 6.4.46 (dashboard front)."""
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "docs" / "index.html"
        ).read_text(encoding="utf-8")


class Dashboard6446(unittest.TestCase):
    def test_scene_canvas_initial_aria_translates(self):
        self.assertIn(
            '"Preview genérico em canvas da cena":'
            '"Generic canvas preview of scene"', HTML)

    def test_scene_search_keeps_failure_fallback(self):
        self.assertIn('let scenesState="loading"', HTML)
        self.assertIn('scenesState="failed"', HTML)
        self.assertIn('scenesState="ready"', HTML)
        self.assertIn('if(scenesState!=="ready")', HTML)

    def test_tracking_prompt_fixes_approval_source(self):
        self.assertIn(
            "approval usa --source work/source.mp4 "
            "(frames já reenquadrados pelo tracking", HTML)

    def test_palette_empty_state(self):
        self.assertIn("Nenhum destino encontrado", HTML)
        self.assertIn("No destinations found", HTML)
        # keyboard nav only over real items (empty state has no id)
        self.assertIn('pl.querySelectorAll(".item[id]")', HTML)

    def test_cinema_verified_in_block2_and_prompt(self):
        self.assertIn(
            "reelforge preview output/cinema.mp4 --times 0.5 "
            "--out-dir work/preview-cinema", HTML)
        self.assertIn("reelforge probe output/cinema.mp4", HTML)
        self.assertIn(
            "confira output/cinema.mp4 com preview e probe", HTML)


if __name__ == "__main__":
    unittest.main()
