"""Guards for the v6.4.31 code-front audit findings."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.benchmark import benchmark_report
from reelforge.broll import plan_broll
from reelforge.core import Word, load_words, to_title_ass, validate_windows_output_path
from reelforge.distribute import cover_ass
from reelforge.ffmpeg_tools import atomic_media_output, build_filter_graph, run_render
from reelforge.mcp_server import call_tool, handle
from reelforge.motion import callout_ass, lower_third_ass
from reelforge.retakes import apply_retakes_to_edl
from reelforge.three_d import blender_script
from reelforge.tracking import crop_expression
from reelforge.voice import provider_plan


class RetakesBrollTest(unittest.TestCase):
    def test_intact_short_segment_survives_no_removals(self):
        out = apply_retakes_to_edl(
            {"segments": [{"start": 0, "end": 0.1},
                          {"start": 1, "end": 5}],
             "source_duration": 10},
            {"removals": []})
        self.assertEqual(len(out["segments"]), 2)
        self.assertEqual(out["retakes_applied"], 0)

    def test_broll_slots_never_overlap(self):
        words = [Word(f"palavra{i}", 3 + i * 0.5, 3 + i * 0.5 + 2.6)
                 for i in range(40)]
        plan = plan_broll(words, [], every_seconds=1)
        slots = plan["slots"]
        for a, b in zip(slots, slots[1:]):
            self.assertGreaterEqual(b["start"], a["end"])

    def test_broll_plan_caps_at_512(self):
        words = [Word(f"w{i}", 3 + i * 3.0, 3 + i * 3.0 + 1.0)
                 for i in range(1400)]
        with self.assertRaises(ValueError):
            plan_broll(words, [], every_seconds=1)


class TextFitTest(unittest.TestCase):
    def test_subtitle_and_brand_wrap(self):
        ass = to_title_ass("Oi", subtitle="palavra " * 15,
                           brand="marca " * 12)
        sub = next(l for l in ass.splitlines() if ",Subtitle,," in l)
        self.assertIn("\\N", sub)
        for line in sub.split(",,")[-1].split("\\N"):
            self.assertLessEqual(len(line), 38)

    def test_cover_subtitle_wraps(self):
        ass = cover_ass("Titulo", "palavra " * 12)
        sub = next(l for l in ass.splitlines() if ",Sub,," in l)
        self.assertIn("\\N", sub)

    def test_lower_third_shrinks_to_plate(self):
        ass = lower_third_ass("N" * 60, "R" * 80)
        self.assertIn("\\fs18", ass)

    def test_callout_wraps(self):
        self.assertIn("\\N", callout_ass("palavra " * 9))


class ThreeDTest(unittest.TestCase):
    def test_obj_import_blender4(self):
        script = blender_script("x", model_path="a.obj")
        self.assertIn("wm", script)
        self.assertIn("obj_import", script)

    def test_hdri_extension_validated(self):
        with self.assertRaises(ValueError):
            blender_script("x", hdri_path="a.mp4")


class FfmpegToolsTest(unittest.TestCase):
    def test_atomic_media_preserves_mode(self):
        if os.name != "posix":
            self.skipTest("POSIX modes only")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.mp4"
            target.write_bytes(b"old")
            os.chmod(target, 0o600)
            with atomic_media_output(target) as staging:
                Path(staging).write_bytes(b"new-content")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_progress_bar_requires_duration(self):
        with self.assertRaises(ValueError):
            build_filter_graph(progress_bar=True)
        with self.assertRaises(ValueError):
            build_filter_graph(progress_bar=True,
                              edited_duration=1e12)

    def test_run_render_refuses_non_ffmpeg(self):
        with self.assertRaises(ValueError):
            run_render([sys.executable, "-c", "pass"])


class ValidationTest(unittest.TestCase):
    def test_crop_outside_source_refused(self):
        with self.assertRaises(ValueError):
            crop_expression({
                "source": {"width": 1920, "height": 1080},
                "crop": {"width": 608, "height": 1080},
                "keyframes": [{"t": 0, "x": 5000, "y": 0,
                               "w": 608, "h": 1080}]})

    def test_malformed_words_segment_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.json"
            path.write_text(
                '{"segments": [{"start": 0, "end": 1, "words": "BAD"}]}',
                encoding="utf-8")
            with self.assertRaises(ValueError):
                load_words(path)

    def test_word_and_font_caps(self):
        with self.assertRaises(ValueError):
            Word("x" * 1001, 0, 1)
        with self.assertRaises(ValueError):
            to_title_ass("Oi", font="A" * 129)

    def test_windows_reserved_superscripts(self):
        for name in ("CONIN$.mp4", "CONOUT$.mp4", "COM¹.mp4", "LPT³.mp4"):
            with self.assertRaises(ValueError, msg=name):
                validate_windows_output_path(name, label="output")

    def test_voice_language(self):
        with self.assertRaises(ValueError):
            provider_plan("f5", sample="v.wav", script="Oi.",
                          language="en")
        with self.assertRaises(ValueError):
            provider_plan("xtts", sample="v.wav", script="Oi.",
                          language="xx-YY-invalid!")
        plan = provider_plan("xtts", sample="v.wav", script="Oi.",
                             language="en")
        self.assertEqual(plan["language"], "en")

    def test_registries_do_not_leak(self):
        templates = call_tool("reelforge_cinema_templates", {})
        templates[0]["palette"].append("LEAK")
        again = call_tool("reelforge_cinema_templates", {})
        self.assertNotIn("LEAK", again[0]["palette"])
        report = benchmark_report()
        report["checklist"].append("LEAK")
        self.assertNotIn("LEAK", benchmark_report()["checklist"])

    def test_mcp_arguments_null_is_invalid_params(self):
        response = handle({"jsonrpc": "2.0", "id": 1,
                           "method": "tools/call",
                           "params": {"name": "reelforge_stats",
                                      "arguments": None}})
        self.assertEqual(response["error"]["code"], -32602)


if __name__ == "__main__":
    unittest.main()
