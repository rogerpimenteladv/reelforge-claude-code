"""Guards for audit round 6.4.47 (dashboard front)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6447(unittest.TestCase):
    def test_print_block_covers_light_text_selectors(self):
        match = re.search(r"@media print\{.*?\}\}", HTML)
        self.assertIsNotNone(match)
        block = match.group(0)
        for selector in (".badge b", ".kicker", "h2 .n", "summary",
                         ".stat b", ".install code", ".prompt .cat",
                         "button.chip", ".step", "select",
                         "input[type=search]"):
            self.assertIn(selector, block)
        self.assertIn("#styleChips", block)
        self.assertIn("#cats", block)

    def test_scene_canvas_preserves_aspect(self):
        match = re.search(r'id="sceneCanvas"[^>]*style="([^"]*)"', HTML)
        self.assertIsNotNone(match)
        style = match.group(1)
        # width:auto + both clamps keeps the intrinsic ratio; a
        # max-height clamp alone squashed 9:16 scenes vertically.
        self.assertIn("width:auto", style)
        self.assertIn("height:auto", style)
        self.assertIn("max-width:92vw", style)
        self.assertIn("max-height:72vh", style)


if __name__ == "__main__":
    unittest.main()
