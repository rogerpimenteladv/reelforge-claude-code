"""Guards for audit round 6.4.46 (code front)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.broll import match_assets
from reelforge.cinema import ffmpeg_filtergraph, html_player
from reelforge.core import Segment, Word, remap_time, to_ass, to_title_ass
from reelforge.ffmpeg_tools import build_filter_graph
from reelforge.mcp_server import handle
from reelforge.motion import kinetic_typography_ass, progress_ring_ass
from reelforge.qa import approval_sheet_html
from reelforge.tracking import crop_path
from reelforge.voice import provider_plan


class Code6446(unittest.TestCase):
    def test_title_line_wider_than_fs18_floor_refused(self):
        with self.assertRaises(ValueError):
            to_title_ass("W" * 20, width=320, height=480)

    def test_internal_newlines_collapsed_in_captions_and_kinetic(self):
        word = Word("a\n" * 100, 0, 1)
        self.assertLess(to_ass([word]).count("\\N"), 10)
        self.assertLess(kinetic_typography_ass([word]).count("\\N"), 10)

    def test_progress_dots_above_safe_zone_at_floor(self):
        ass = progress_ring_ass(duration=10, width=320, height=240)
        self.assertIn("\\pos(44,174)", ass)  # 174+13 < 240*0.78

    def test_broll_whitelist_fields_validated(self):
        base = {"path": "a.mp4", "license": "MIT", "tokens": ["dinheiro"]}
        for bad in ({"kind": "x" * 10}, {"title": "x" * 2001},
                    {"tags": "dinheiro"}, {"tags": ["x" * 201]},
                    {"source": None}, {"credit": 3},
                    {"sidecar_error": {"e": 1}}):
            with self.assertRaises(ValueError, msg=str(bad)[:40]):
                match_assets("dinheiro", [{**base, **bad}])
        ok = match_assets("dinheiro", [{**base, "kind": "video",
                                        "title": "Dinheiro", "tags": ["x"]}])
        self.assertEqual(ok[0]["kind"], "video")

    def test_cinema_overlapping_scenes_refused(self):
        scene = {"template": "A", "title": "A", "start": 0, "duration": 10,
                 "palette": ["#000000", "#111111", "#222222"]}
        plan = {"title": "T", "duration": 10,
                "scenes": [scene, {**scene, "template": "B", "title": "B"}]}
        with self.assertRaises(ValueError):
            html_player(plan)
        with self.assertRaises(ValueError):
            ffmpeg_filtergraph(plan)
        good = {"title": "T", "duration": 19.5,
                "scenes": [scene, {**scene, "start": 9.5}]}
        self.assertIn("PLAN", html_player(good))
        self.assertIn("xfade", ffmpeg_filtergraph(good))

    def test_voice_output_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target.wav"
            target.write_bytes(b"RIFF")
            link = Path(tmp) / "out.wav"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                provider_plan("xtts", sample="sample.wav",
                              script="Ola mundo.", output=str(link))

    def test_tracking_detection_outside_frame_refused(self):
        with self.assertRaises(ValueError):
            crop_path([{"t": 0, "x": 10000, "y": 10000, "w": 100, "h": 100}],
                      source_width=1920, source_height=1080)
        partial = crop_path(
            [{"t": 0, "x": -50, "y": 100, "w": 100, "h": 100}],
            source_width=1920, source_height=1080)
        self.assertTrue(partial["keyframes"])

    def test_filter_graph_overlap_and_edited_duration(self):
        with self.assertRaises(ValueError):
            build_filter_graph(segments=[Segment(0, 10), Segment(5, 15)])
        with self.assertRaises(ValueError):
            build_filter_graph(segments=[Segment(0, 10)],
                               edited_duration=1, progress_bar=True)
        graph = build_filter_graph(segments=[Segment(0, 10)],
                                   edited_duration=10, progress_bar=True)
        self.assertIn("drawbox", graph)

    def test_remap_time_sorts_and_refuses_overlap(self):
        self.assertEqual(
            remap_time(0.5, [Segment(10, 11), Segment(0, 1)]), 0.5)
        with self.assertRaises(ValueError):
            remap_time(0.5, [Segment(0, 2), Segment(1, 3)])

    def test_mcp_notification_batch_is_silent(self):
        self.assertIsNone(handle([{"jsonrpc": "2.0", "method": "ping"}]))

    def test_approval_frame_directory_refused(self):
        edl = {"segments": [{"start": 0, "end": 1}], "source_duration": 1}
        for frame in (".", "a/", "a//b.jpg", "./a.jpg"):
            with self.assertRaises(ValueError, msg=frame):
                approval_sheet_html(edl, [frame])
        self.assertIn("a/b.jpg", approval_sheet_html(edl, ["a/b.jpg"]))


if __name__ == "__main__":
    unittest.main()
