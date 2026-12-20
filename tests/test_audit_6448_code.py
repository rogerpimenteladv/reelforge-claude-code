"""Guards for audit round 6.4.48 (code front, 30 findings)."""
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (audio_mix, broll, cinema, distribute,
                       ffmpeg_tools, mcp_server, motion, qa, retakes,
                       scenes, studio, tracking, voice)
from reelforge.core import (Segment, Word, _text_units,
                            analyze_transcript, group_words, remap_time,
                            strip_c0, validate_local_path,
                            words_from_data)


class Code6448(unittest.TestCase):
    def test_wide_glyph_width_model(self):  # 1
        self.assertGreater(_text_units("m" * 20), 17)
        plan = cinema.build_plan("m" * 20, ["morph-blob-hero"], 2)
        graph = cinema.ffmpeg_filtergraph(plan)
        size = int(re.search(r"fontsize=(\d+)", graph).group(1))
        self.assertLessEqual(size, 56)

    def test_tracking_crop_aspect_and_sar_floor(self):  # 2, 12
        path = {"source": {"width": 1000, "height": 1000},
                "crop": {"width": 1000, "height": 1000},
                "keyframes": [{"t": 0, "x": 0, "y": 0,
                               "w": 100, "h": 100}]}
        with self.assertRaisesRegex(ValueError, "stretch"):
            tracking.build_tracked_render_command(
                "in.mp4", "out.mp4", path)
        with self.assertRaises(ValueError):
            tracking._check_sar(0.001)
        self.assertEqual(tracking._check_sar(1 / 16), 1 / 16)

    def test_whoosh_recipe_audible_band(self):  # 3
        self.assertIn("width_type=o:w=2",
                      audio_mix.SFX_RECIPES["whoosh"])

    def test_broll_unknown_base_duration_not_refused(self):  # 4
        # Exercised through the CLI slot check with a mocked probe
        # reporting duration 0 (unknown).
        from reelforge import cli
        plan = {"slots": [{"asset": "a.mp4", "start": 0, "end": 1}]}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base.mp4"
            base.write_bytes(b"x")
            plan_path = Path(tmp) / "plan.json"
            plan_path.write_text(
                '{"slots": [{"asset": "a.mp4", "start": 0,'
                ' "end": 1}]}', encoding="utf-8")
            args = type("A", (), {
                "action": "render", "plan": str(plan_path),
                "base": str(base), "output": str(Path(tmp) / "o.mp4"),
                "dry_run": True, "preset": "reels", "mode": "pip",
                "render_timeout": None})()
            info = {"duration": 0, "has_video": True,
                    "has_audio": True, "width": 1080, "height": 1920}
            with mock.patch.object(cli, "probe", return_value=info), \
                    mock.patch.object(cli, "_video_duration",
                                      return_value=0), \
                    mock.patch.object(cli, "_require_video"), \
                    mock.patch.object(
                        cli.broll_mod, "build_broll_command",
                        return_value=["ffmpeg", "-y", "o.mp4"]):
                self.assertEqual(cli.cmd_broll(args), 0)

    def test_joiners_preserved_next_to_visible(self):  # 5
        self.assertEqual(strip_c0("👨‍👩‍👧"), "👨‍👩‍👧")
        self.assertEqual(strip_c0("❤️"), "❤️")
        self.assertEqual(strip_c0("\ufe0f"), "")
        self.assertEqual(strip_c0("\u200d"), "")

    def test_studio_br_number_and_invisible(self):  # 6, 9
        job = studio._phrase_job(
            "o resultado foi R$ 1.234,56 no mês", 1, 5)
        self.assertEqual(job["visual"], "counter card: R$ 1.234,56")
        job = studio._phrase_job("cresceu 1.234.567 reais", 1, 5)
        self.assertIn("1.234.567", job["visual"])
        with self.assertRaises(ValueError):
            studio.studio_plan([Word(" ", 0, 1)])
        with self.assertRaises(ValueError):
            distribute.seo_pack([Word("\u0301", 0, 1)])

    def test_voice_symlink_and_blockers(self):  # 7, 21
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.wav"
            real.write_bytes(b"RIFF")
            link = Path(tmp) / "link.wav"
            try:
                link.symlink_to(real)
            except OSError:
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "symlink"):
                voice.analyze_wav_sample(link)
            blocker = Path(tmp) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not a directory"):
                voice.provider_plan(
                    "f5", sample="s.wav", script="olá mundo teste",
                    output=str(blocker / "voice.wav"))

    def test_falsy_captions_and_music_refused(self):  # 8
        for bad in (False, 0, [], b"", Path("")):
            with self.assertRaises(ValueError):
                ffmpeg_tools.build_filter_graph(captions=bad)
            with self.assertRaises(ValueError):
                audio_mix.build_mix_command(
                    "v.mp4", "out.mp4", music=bad)

    def test_broll_catalog_forged_asset_refused(self):  # 10
        for path in ("http://evil.example/x.mp4", "notes.txt",
                     "frame%03d.mp4", "a\nb.mp4"):
            with self.assertRaises(ValueError):
                broll._validate_catalog_asset(
                    {"path": path, "license": "x"})
        with self.assertRaises(ValueError):
            broll._validate_catalog_asset(
                {"path": "a.mp4", "license": "x", "kind": "image"})

    def test_cinema_timeline_drift_and_plan_fields(self):  # 11
        plan = cinema.build_plan("X", list(cinema.TEMPLATES)[:10], 1.0)
        for i, scene in enumerate(plan["scenes"]):
            scene["start"] = round(i * 0.549, 3)
        plan["duration"] = round(9 * 0.549 + 1.0, 3)
        with self.assertRaises(ValueError):
            cinema.html_player(plan)
        with self.assertRaises(ValueError):
            cinema.ffmpeg_filtergraph(plan)
        good = cinema.build_plan("X", ["morph-blob-hero"], 2)
        with self.assertRaises(ValueError):
            cinema.ffmpeg_filtergraph({**good, "title": "\ud800"})
        with self.assertRaises(ValueError):
            cinema.ffmpeg_filtergraph({**good, "duration": 999})

    def test_segments_type_and_edited_duration(self):  # 13, 17
        with self.assertRaises(ValueError):
            ffmpeg_tools.build_filter_graph(
                segments={Segment(0, 1)})
        with self.assertRaisesRegex(ValueError, "finite and > 0"):
            ffmpeg_tools.build_filter_graph(edited_duration=-5)

    def test_nostdin_filename_and_verify_output(self):  # 14, 15
        cmd = ffmpeg_tools._with_nostdin(
            ["ffmpeg", "-i", "-nostdin", "out.mp4"])
        self.assertEqual(cmd[1], "-nostdin")
        with self.assertRaisesRegex(ValueError, "verify"):
            ffmpeg_tools.run_render(
                ["ffmpeg", "-y", "out.mp4"], verify=lambda p: None)

    def test_retarget_backslash_posix(self):  # 16
        if os.name == "nt":
            self.skipTest("POSIX-only semantics")
        with self.assertRaisesRegex(ValueError, "does not write"):
            ffmpeg_tools._retarget_output(
                ["ffmpeg", "-y", "a/b.mp4"],
                Path("a\\b.mp4"), Path("tmp.mp4"))

    def test_long_component_named_truncated(self):  # 18, 28
        with self.assertRaises(ValueError) as ctx:
            validate_local_path("a" * 300 + ".mp4")
        self.assertLess(len(str(ctx.exception)), 200)
        with self.assertRaises(ValueError) as ctx:
            words_from_data([{"text": "x" * 5000}])
        self.assertLess(len(str(ctx.exception)), 300)

    def test_atomic_parent_is_file_named(self):  # 19
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "file"
            blocker.write_text("x", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "parent"):
                with ffmpeg_tools.atomic_media_output(
                        blocker / "out.mp4"):
                    pass

    def test_quote_cmd_path(self):  # 20
        from reelforge.cli import _quote_cmd
        self.assertIn("ffmpeg", _quote_cmd([Path("ffmpeg"), "a b"]))

    def test_retakes_kept_chain_final_survivor(self):  # 22
        words = []
        for base in (0, 5, 10):
            words += [Word("repete", base, base + 0.4),
                      Word("isso", base + 0.4, base + 0.8),
                      Word("agora", base + 0.8, base + 1.2)]
        report = retakes.detect_retakes(words)
        removed = {r["remove_index"] for r in report["removals"]}
        for removal in report["removals"]:
            self.assertNotIn(removal["kept_index"], removed)

    def test_mcp_protocol_errors_uniform(self):  # 23
        for params in ({"name": "nope", "arguments": {}},
                       {"name": "reelforge_stats", "arguments": []},
                       {"name": 42, "arguments": {}},
                       {"arguments": {}}):
            resp = mcp_server.handle(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                 "params": params})
            self.assertEqual(resp["error"]["code"], -32602, params)

    def test_mcp_oversized_utf8_line_too_large(self):  # 24
        line = ("x" + "é" * (mcp_server.MAX_LINE_BYTES // 2 + 10)
                + "\n").encode("utf-8")
        out = io.StringIO()
        fake_in = io.TextIOWrapper(io.BytesIO(line),
                                   encoding="utf-8")
        with mock.patch.object(sys, "stdin", fake_in), \
                mock.patch.object(sys, "stdout", out):
            mcp_server.serve()
        self.assertIn("-32600", out.getvalue())
        self.assertNotIn("not UTF-8", out.getvalue())

    def test_motion_fades_scale(self):  # 25
        chart = motion.bar_chart_ass("T", [("a", 1)], duration=0.1)
        for fade_in, fade_out in re.findall(
                r"\\fad\((\d+),(\d+)\)", chart):
            self.assertLessEqual(int(fade_in) + int(fade_out), 100)
        kinetic = motion.kinetic_typography_ass(
            [Word("oi", 0, 0.01), Word("tchau", 0.01, 1)])
        first = [line for line in kinetic.splitlines()
                 if "Dialogue" in line][0]
        fade_in, fade_out = re.search(
            r"\\fad\((\d+),(\d+)\)", first).groups()
        self.assertLessEqual(int(fade_in) + int(fade_out), 10)

    def test_filler_bigram_and_wrapping(self):  # 26
        result = analyze_transcript([
            Word("you", 0, 0.3), Word("know", 0.3, 0.6),
            Word("(tipo)", 0.6, 0.9), Word("oi", 0.9, 1.5)])
        self.assertEqual(result["filler_words"].get("you know"), 1)
        self.assertEqual(result["filler_words"].get("tipo"), 1)

    def test_same_start_word_order_preserved(self):  # 27
        words = [Word("primeiro", 0, 2), Word("segundo", 0, 1),
                 Word("terceiro", 1, 2)]
        groups = group_words(words)
        flat = [w.text for group in groups for w in group]
        self.assertEqual(flat, ["primeiro", "segundo", "terceiro"])

    def test_forged_segment_named_error(self):  # 29
        with self.assertRaises(ValueError):
            remap_time(0.5, [Segment.__new__(Segment)])

    def test_cmx_invisible_title_and_approval_body(self):  # 30
        edl = {"source": "in.mp4",
               "segments": [{"start": 0, "end": 2}]}
        with self.assertRaises(ValueError):
            qa.export_cmx3600(edl, title="\u200b")
        sheet = qa.approval_sheet_html(
            edl, ["frame.jpg"], title="Meu título")
        self.assertIn("<h2>Meu título</h2>", sheet)

    def test_echo_caps_qa_scenes(self):  # 28
        with self.assertRaises(ValueError) as ctx:
            qa.self_check(analysis={
                "hook_first_3s": "oi", "words_per_minute": 150,
                "filler_words": {"x" * 5000: "bad"}})
        self.assertLess(len(str(ctx.exception)), 400)
        with self.assertRaises(ValueError) as ctx:
            scenes.scene_preview_html({"title": "x" * 5000})
        self.assertLess(len(str(ctx.exception)), 300)


if __name__ == "__main__":
    unittest.main()
