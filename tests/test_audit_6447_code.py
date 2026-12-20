"""Guards for audit round 6.4.47 (code front)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.broll import build_broll_command
from reelforge.cinema import build_plan, ffmpeg_filtergraph, html_player
from reelforge.core import Word, to_ass, to_srt, to_title_ass
from reelforge.motion import callout_ass
from reelforge.qa import approval_sheet_html
from reelforge.tracking import callout_anchor


class Code6447(unittest.TestCase):
    def test_broll_sub_ms_slot_refused(self):
        # start/end formatted separately with :.3f collapsed to the
        # same ms: enable='gte(t,1.001)*lt(t,1.001)' never fired.
        with self.assertRaises(ValueError):
            build_broll_command(
                "base.mp4",
                {"slots": [{"asset": "a.mp4", "start": 1.00051,
                            "end": 1.00111}]},
                "out.mp4")

    def test_callout_anchor_wholly_outside_frame_refused(self):
        with self.assertRaises(ValueError):
            callout_anchor({"t": 0, "x": 10000, "y": 10000,
                            "w": 100, "h": 100},
                           source_width=1080, source_height=1920)
        # Partially outside still clamps.
        anchor = callout_anchor({"t": 0, "x": -50, "y": 100,
                                 "w": 100, "h": 100},
                                source_width=1080, source_height=1920)
        self.assertTrue(0.08 <= anchor["x"] <= 0.92)

    def test_blank_caption_cue_refused(self):
        for words in ([Word("", 0, 1)], [Word("\u200b", 0, 1)],
                      [Word("\u0301", 0, 1)]):
            with self.assertRaises(ValueError):
                to_srt(words)
            with self.assertRaises(ValueError):
                to_ass(words)

    def test_approval_title_controls_stripped(self):
        sheet = approval_sheet_html(
            {"segments": [{"start": 0, "end": 1}]}, ["f.jpg"],
            title="x\x1b[31mRED")
        self.assertNotIn("\x1b", sheet)
        with self.assertRaises(ValueError):
            approval_sheet_html(
                {"segments": [{"start": 0, "end": 1}]}, ["f.jpg"],
                title="\u200b")

    def test_callout_fades_fit_duration(self):
        ass = callout_ass("oi", duration=0.05)
        for fade_in, fade_out in re.findall(r"\\fad\((\d+),(\d+)\)", ass):
            self.assertLessEqual(int(fade_in) + int(fade_out), 50)

    def test_title_two_line_brand_reserved(self):
        with self.assertRaises(ValueError):
            to_title_ass(" ".join(["AAAA"] * 24),
                         subtitle=" ".join(["bbbbbbbb"] * 12),
                         brand=" ".join(["cccccccc"] * 6),
                         width=1080, height=480)

    def test_cinema_palette_exactly_three_both_routes(self):
        plan = build_plan("T", ["morph-blob-hero"])
        plan["scenes"][0]["palette"] += ["#123456"]
        with self.assertRaises(ValueError):
            ffmpeg_filtergraph(plan)
        with self.assertRaises(ValueError):
            html_player(plan)


if __name__ == "__main__":
    unittest.main()
