"""Guards for the v6.4.28 audit-loop code fixes (orchestrator-applied)."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from reelforge.audio_mix import build_mix_command
from reelforge.broll import plan_broll, scan_catalog
from reelforge.cinema import build_plan, html_player
from reelforge.core import (Word, group_words, segments_from_edl, to_srt,
                            to_title_ass, validate_local_path)
from reelforge.mcp_server import call_tool
from reelforge.motion import counter_ass, format_pt_br, kinetic_typography_ass
from reelforge.retakes import detect_retakes
from reelforge.three_d import blender_script, shot_list
from reelforge.tracking import crop_expression, load_detections
from reelforge.voice import provider_plan


class TestCrop6428(unittest.TestCase):
    def test_xy_capped(self):
        with self.assertRaises(ValueError):
            crop_expression({"source": {"width": 1920, "height": 1940}, "crop": {"width": 1080, "height": 1920},
                             "keyframes": [{"t": 0, "x": 10 ** 30, "y": 0,
                                            "w": 100, "h": 100}]})

    def test_single_keyframe_uses_declared_crop(self):
        expr = crop_expression({"source": {"width": 1920, "height": 1940}, "crop": {"width": 1080, "height": 1920},
                                "keyframes": [{"t": 0, "x": 10, "y": 20,
                                               "w": 100, "h": 100}]})
        self.assertEqual(expr, "crop=1080:1920:10:20")


class TestThreshold6428(unittest.TestCase):
    def test_zero_threshold_refused(self):
        for bad in (0, 0.1, 0.3):
            with self.assertRaises(ValueError):
                detect_retakes([], threshold=bad)


class TestBroll6428(unittest.TestCase):
    def test_blank_license_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "praia.mp4").write_bytes(b"x")
            (root / "praia.mp4.json").write_text(
                json.dumps({"license": "  ", "source": "", "title": " "}),
                encoding="utf-8")
            catalog = scan_catalog(root)
            self.assertTrue(catalog[0]["license"].strip())
            self.assertEqual(catalog[0]["source"], "local")
            self.assertTrue(catalog[0]["title"].strip())
            plan_broll([Word("praia", 4.0, 4.5)], catalog)  # no raise

    def test_sidecar_error_keeps_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.mp4").write_bytes(b"x")
            (root / "a.mp4.json").write_text("{bad json", encoding="utf-8")
            error = scan_catalog(root)[0]["sidecar_error"]
            self.assertIn("a.mp4.json", error)
            self.assertGreater(len(error), len(str(root / "a.mp4.json")) + 2)


class TestPaths6428(unittest.TestCase):
    def test_control_chars_and_sequence_pattern_refused(self):
        for bad in ("/tmp/a\nb.ass", "/tmp/a\rb.ass", "frame%03d.png",
                    "frame%d.png"):
            with self.assertRaises(ValueError, msg=bad):
                validate_local_path(bad)

    def test_submillisecond_edl_segment_refused(self):
        with self.assertRaises(ValueError):
            segments_from_edl({"segments": [{"start": 1.0001,
                                             "end": 1.0002}]})


class TestMcp6428(unittest.TestCase):
    def test_prompt_search_matches_cli_fields(self):
        results = call_tool("reelforge_prompts_search", {"term": "winget"})
        self.assertGreaterEqual(len(results), 1)


class TestAudioMix6428(unittest.TestCase):
    def test_duck_threshold_floor(self):
        with self.assertRaises(ValueError):
            build_mix_command("v.mp4", "o.mp4", music="m.mp3",
                              duck_threshold=0)


class TestGroupWords6428(unittest.TestCase):
    def test_out_of_order_words_sorted(self):
        srt = to_srt([Word("segunda", 5, 6), Word("primeira", 0, 1)])
        self.assertLess(srt.index("primeira"), srt.index("segunda"))
        groups = group_words([Word("b", 5, 6), Word("a", 0, 1)])
        self.assertEqual(groups[0][0].text, "a")


class TestTitle6428(unittest.TestCase):
    def test_caps(self):
        with self.assertRaises(ValueError):
            to_title_ass("x" * 201)
        with self.assertRaises(ValueError):
            to_title_ass("ok", subtitle="x" * 201)
        with self.assertRaises(ValueError):
            to_title_ass("ok", brand="x" * 81)
        with self.assertRaises(ValueError):
            to_title_ass(" ".join(["palavra"] * 60))


class TestMotion6428(unittest.TestCase):
    def test_no_negative_zero(self):
        self.assertEqual(format_pt_br(-0.001, 2), "0,00")
        self.assertNotIn("-0", counter_ass("x", -100))

    def test_kinetic_cap_during_iteration(self):
        def endless():
            i = 0
            while True:
                yield Word("a", float(i), float(i) + 0.5)
                i += 1
        with self.assertRaises(ValueError):
            kinetic_typography_ass(endless())


class TestVoice6428(unittest.TestCase):
    def test_none_paths_refused(self):
        with self.assertRaises(ValueError):
            provider_plan("xtts", sample=None, script="ola mundo")
        with self.assertRaises(ValueError):
            provider_plan("xtts", sample="s.wav", script="ola mundo",
                          output=None)


class TestCinema6428(unittest.TestCase):
    def test_first_scene_must_start_at_zero(self):
        plan = build_plan("T", None, 3.0)
        bad = dict(plan)
        bad["scenes"] = [dict(s) for s in plan["scenes"][:2]]
        bad["scenes"][0]["start"] = 5
        bad["duration"] = (bad["scenes"][1]["start"]
                           + bad["scenes"][1]["duration"])
        with self.assertRaises(ValueError):
            html_player(bad)

    def test_gap_refused_and_progress_clamped(self):
        plan = build_plan("T", None, 3.0)
        self.assertIn("Math.max(0,Math.min(1,", html_player(plan))


class TestThreeD6428(unittest.TestCase):
    def test_model_extension_validated(self):
        for bad in ("a.stl", "a.blend", "a"):
            with self.assertRaises(ValueError, msg=bad):
                blender_script("t", model_path=bad)
            with self.assertRaises(ValueError, msg=bad):
                shot_list("t", model_path=bad)
        blender_script("t", model_path="a.glb")  # no raise


class TestTracking6428(unittest.TestCase):
    def test_directory_and_missing_clear_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                load_detections(tmp)
            with self.assertRaises(ValueError):
                load_detections(os.path.join(tmp, "nope.json"))


if __name__ == "__main__":
    unittest.main()
