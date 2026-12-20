"""Guards for the v6.4.50 audit round (modules A+B findings)."""
import os
import tempfile
import unittest
from pathlib import Path

from reelforge import (audio_mix, broll, cinema, distribute, motion,
                       mcp_server, qa, retakes, studio, three_d,
                       tracking, voice)
from reelforge.core import Word


class SymlinkOutputTests(unittest.TestCase):
    def test_cinema_render_refuses_symlink_output(self):
        with tempfile.TemporaryDirectory() as td:
            victim = Path(td) / "victim.mp4"; victim.write_text("x", encoding="utf-8")
            link = Path(td) / "out.mp4"; link.symlink_to(victim)
            plan = {"title": "t", "duration": 2, "scenes": [
                {"template": "a", "title": "t", "start": 0, "duration": 2,
                 "palette": ["#000000", "#111111", "#222222"]}]}
            with self.assertRaises(ValueError):
                cinema.render_command(plan, str(link))

    def test_sfx_refuses_symlink_output(self):
        with tempfile.TemporaryDirectory() as td:
            victim = Path(td) / "v.wav"; victim.write_text("x", encoding="utf-8")
            link = Path(td) / "o.wav"; link.symlink_to(victim)
            with self.assertRaises(ValueError):
                audio_mix.synth_sfx_command("hit", str(link))


class MetadataStripTests(unittest.TestCase):
    def test_tracking_and_broll_strip_metadata(self):
        self.assertIn("-map_metadata", Path(tracking.__file__).read_text(encoding="utf-8"))
        src = Path(broll.__file__).read_text(encoding="utf-8")
        self.assertIn('"-map_metadata", "-1", "-map_chapters", "-1"', src)
        self.assertIn("setpts=PTS-STARTPTS", src)  # base start_time


class MixMapTests(unittest.TestCase):
    def test_mix_maps_first_streams_only(self):
        src = Path(audio_mix.__file__).read_text(encoding="utf-8")
        self.assertIn('"-map", "0:v:0"', src)
        self.assertIn("[0:a:0]aresample", src)

    def test_cue_sheet_hit_and_multi_kind(self):
        cues = audio_mix.cue_sheet_from_studio({"scenes": [
            {"index": 0, "start": 0, "sfx": "whoosh + sub hit"},
            {"index": 1, "start": 2, "sfx": "hit"}]})
        self.assertEqual([c["kind"] for c in cues], ["whoosh", "hit", "hit"])


class VoiceTests(unittest.TestCase):
    def test_f5_license_disclosed(self):
        self.assertIn("CC-BY-NC", voice.PROVIDERS["f5"]["notes"])

    def test_invisible_chunk_dropped(self):
        chunks = voice.segment_script("Ola mundo. !!! Tudo bem?")
        self.assertEqual(len(chunks), 1)
        self.assertNotIn("!!!", chunks[0]["text"])


class MotionTests(unittest.TestCase):
    def test_grapheme_hard_break(self):
        src = Path(motion.__file__).read_text(encoding="utf-8")
        self.assertIn("_grapheme_clusters(text)", src)
        self.assertIn("_grapheme_clusters(display)", src)


class RetakesTests(unittest.TestCase):
    def test_union_seconds(self):
        removals = [{"remove_start": 0, "remove_end": 2},
                    {"remove_start": 1, "remove_end": 2.5},
                    {"remove_start": 5, "remove_end": 6}]
        self.assertEqual(retakes._union_seconds(removals), 3.5)

    def test_title_nan_refused(self):
        edl = {"title": float("nan"), "segments": [
            {"start": 0, "end": 2}]}
        with self.assertRaises(ValueError):
            retakes.apply_retakes_to_edl(edl, {"removals": []})


class QaTests(unittest.TestCase):
    def test_fcpxml_no_absolute_path(self):
        out = qa.export_fcpxml({"source": "clips/a.mp4", "segments": [
            {"index": 0, "start": 0, "end": 2,
             "timeline_start": 0, "timeline_end": 2}]})
        self.assertIn('src="clips/a.mp4"', out)
        self.assertNotIn("file:///", out)

    def test_cmx_frame_mismatch_refused(self):
        edl = {"source": "a.mp4", "segments": [
            {"index": 0, "start": 0.016, "end": 0.056,
             "timeline_start": 0, "timeline_end": 0.04}]}
        with self.assertRaises(ValueError):
            qa.export_cmx3600(edl)


class StudioTests(unittest.TestCase):
    def test_number_re_no_truncation(self):
        self.assertIsNone(studio.NUMBER_RE.search("versao 2.0.1 saiu"))
        self.assertEqual(
            studio.NUMBER_RE.search("R$ 1.234,56 reais").group(0),
            "R$ 1.234,56")

    def test_plan_always_has_cta(self):
        words = [Word("ola", 0, 0.4), Word("mundo", 0.5, 0.9),
                 Word("fim", 5.0, 5.4)]
        plan = studio.studio_plan(words)
        self.assertTrue(any(s["job"] == "cta" for s in plan["scenes"]))


class MiscTests(unittest.TestCase):
    def test_sanitize_fullwidth_and_port(self):
        out = distribute._sanitize_text(
            "visite exemplo.com:8080/x e ＃promo ＠loja fim", cap=200)
        self.assertNotIn("exemplo", out)
        self.assertNotIn("#", out)
        self.assertNotIn("@", out)

    def test_three_d_title_strip_c0(self):
        script = three_d.blender_script("Titulo\x1b[31m")
        self.assertNotIn("\x1b", script)
        self.assertNotIn("\x1b", three_d.shot_list("Titulo\x1b")["title"])

    def test_mcp_mode_schema_allows_null(self):
        tool = [t for t in mcp_server.TOOLS
                if t["name"] == "reelforge_ecosystem"][0]
        self.assertIn("null", tool["inputSchema"]["properties"]["mode"]["type"])

    def test_tracking_tiny_source_refused(self):
        with self.assertRaises(ValueError):
            tracking.crop_path([], source_width=2, source_height=2)


if __name__ == "__main__":
    unittest.main()
