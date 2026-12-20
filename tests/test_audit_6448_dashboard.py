"""Guards for audit round 6.4.48 (dashboard front)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6448(unittest.TestCase):
    def test_print_hides_interactive_buttons_and_phone(self):
        match = re.search(r"@media print\{.*?\}\}", HTML)
        self.assertIsNotNone(match)
        block = match.group(0)
        # Copy/play buttons outside .btns, per-card chips and the
        # phone simulator (white/gold text on a gradient browsers
        # do not print) must not reach paper.
        for selector in ("button.act", ".promptCopy", ".sceneCopy",
                         ".capToggle", ".demoToggle", ".demoCopy",
                         "#sceneMore", ".phone"):
            self.assertIn(selector + ",", block.replace(
                "{display:none", ",{display:none"))

    def test_print_blackens_remaining_light_text(self):
        match = re.search(r"@media print\{.*?\}\}", HTML)
        block = match.group(0)
        # .stat label (muted), .kbd/.demoState/.scene .cat (cyan)
        # printed near-invisible on white.
        for selector in (".stat,", ".kbd", ".demoState",
                         ".scene .cat"):
            self.assertIn(selector, block)

    def test_scene_cat_shares_prompt_eyebrow_style(self):
        self.assertIn(".prompt .cat,.scene .cat{color:var(--cyan)",
                      HTML)


if __name__ == "__main__":
    unittest.main()
