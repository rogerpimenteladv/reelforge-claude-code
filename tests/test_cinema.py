import unittest
from reelforge.cinema import TEMPLATES, EASINGS, build_plan, ffmpeg_filtergraph, html_player, render_command

class CinemaTests(unittest.TestCase):
    def test_twenty_templates(self): self.assertEqual(len(TEMPLATES), 52)
    def test_easings_bounded(self):
        for f in EASINGS.values():
            self.assertAlmostEqual(f(0), 0, places=6); self.assertAlmostEqual(f(1), 1, places=6)
    def test_plan_timing(self):
        p = build_plan("X", ["morph-blob-hero", "logo-resolve"], 2.5)
        # 2 scenes x 2.5s with a 0.5s crossfade overlap = 4.5s film.
        self.assertEqual(p["duration"], 4.5); self.assertEqual(p["scenes"][1]["start"], 2.0)
    def test_unknown_template_rejected(self):
        with self.assertRaises(ValueError): build_plan("X", ["nope"])
    def test_filtergraph_xfade(self):
        g = ffmpeg_filtergraph(build_plan("X", ["morph-blob-hero", "neon-finance"], 2))
        self.assertIn("xfade", g); self.assertIn("[out]", g)
    def test_player_and_command(self):
        p = build_plan("X", ["prompt-to-product"], 3)
        self.assertIn("PLAN=", html_player(p))
        # v6.4.29: resolved via shutil.which (Windows shim safety).
        self.assertTrue(render_command(p, "o.mp4")[0].endswith("ffmpeg"))
if __name__ == "__main__": unittest.main()
