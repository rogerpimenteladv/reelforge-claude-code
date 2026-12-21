"""Audit loop v6.4.20 (code front): one lock per finding class."""
import io
import json
import os
import stat
import struct
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (audio_mix, broll, cinema, cli, distribute,  # noqa: E402
                       ffmpeg_tools, mcp_server, motion, qa, retakes,
                       tracking, voice)
from reelforge.core import (CAPTION_STYLES, Word, analyze_transcript,  # noqa: E402
                            atomic_write_text, load_words,
                            plan_keep_segments, segments_from_edl, to_ass,
                            to_title_ass, validate_local_path)


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def words(text, start=0.0, step=0.4):
    return [Word(t, start + i * step, start + i * step + step - 0.05)
            for i, t in enumerate(text.split())]


class VoiceStereoTests(unittest.TestCase):
    def test_stereo_ratios_use_sample_denominator(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.wav"
            with wave.open(str(path), "wb") as handle:
                handle.setnchannels(2)
                handle.setsampwidth(2)
                handle.setframerate(16000)
                handle.writeframes(b"".join(
                    struct.pack("<hh", 16384, 0) for _ in range(16000 * 7)))
            report = voice.analyze_wav_sample(path)
        self.assertEqual(report["duration"], 7.0)
        self.assertAlmostEqual(report["rms"], 0.3536, places=3)
        self.assertEqual(report["silence_ratio"], 0.5)
        self.assertLessEqual(report["clipped_ratio"], 1.0)


class RetakesThresholdTests(unittest.TestCase):
    def test_threshold_and_window_validated(self):
        sample = words("o banco cobrou taxa indevida hoje cedo")
        for kwargs in ({"threshold": 1.5}, {"threshold": float("nan")},
                       {"window_seconds": -1}, {"window_seconds": 99999}):
            with self.assertRaises(ValueError):
                retakes.detect_retakes(sample, **kwargs)

    def test_prefix_match_respects_high_threshold(self):
        sample = (words("o banco cobrou taxa indevida hoje")
                  + words("o banco cobrou taxa indevida hoje e depois "
                          "bloqueou minha conta inteira sem avisar "
                          "ninguem ontem a noite", start=10.0))
        self.assertEqual(
            retakes.detect_retakes(sample, threshold=0.95)["retakes_found"], 0)
        self.assertEqual(
            retakes.detect_retakes(sample, threshold=0.5)["retakes_found"], 1)


class OverlapAndEdlTests(unittest.TestCase):
    def test_long_word_bridges_gap(self):
        sample = [Word("longa", 0, 10), Word("curta", 1, 2),
                  Word("depois", 5, 6)]
        segments = plan_keep_segments(sample)
        self.assertEqual(len(segments), 1)
        self.assertGreaterEqual(segments[0].end, 10)

    def test_analyze_union_no_double_count_or_fake_pause(self):
        sample = [Word("longa", 0, 10), Word("curta", 1, 2),
                  Word("depois", 5, 6)]
        report = analyze_transcript(sample)
        self.assertEqual(report["speaking_time"], 10.0)
        self.assertEqual(report["pauses_over_threshold"], 0)

    def test_edl_shuffled_normalized_overlap_refused_index_ignored(self):
        edl = {"segments": [{"index": 99, "start": 5, "end": 6},
                            {"index": "x", "start": 0, "end": 2}]}
        self.assertEqual([s.start for s in segments_from_edl(edl)], [0, 5])
        with self.assertRaises(ValueError):
            segments_from_edl({"segments": [{"start": 0, "end": 5},
                                            {"start": 4, "end": 6}]})


class AttachedPicAndProtocolTests(unittest.TestCase):
    def _probe(self, streams):
        payload = json.dumps({"streams": streams,
                              "format": {"duration": "10", "size": "5"}})
        done = mock.Mock(stdout=payload)
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  return_value=done.stdout):
            return ffmpeg_tools.probe("song.mp3")

    def test_cover_art_is_not_video(self):
        info = self._probe([
            {"codec_type": "video", "codec_name": "mjpeg", "width": 500,
             "height": 500, "disposition": {"attached_pic": 1}},
            {"codec_type": "audio", "codec_name": "mp3"}])
        self.assertFalse(info["has_video"])
        self.assertTrue(info["has_audio"])

    def test_real_video_wins_over_attached_pic(self):
        info = self._probe([
            {"codec_type": "video", "codec_name": "mjpeg", "width": 500,
             "height": 500, "disposition": {"attached_pic": 1}},
            {"codec_type": "video", "codec_name": "h264", "width": 1080,
             "height": 1920, "disposition": {"attached_pic": 0}}])
        self.assertEqual(info["width"], 1080)

    def test_network_protocols_rejected_windows_drive_ok(self):
        for bad in ("https://x/v.mp4", "rtsp://x/live", "concat:a|b",
                    "pipe:0", "//server/share/v.mp4"):
            with self.assertRaises(ValueError):
                validate_local_path(bad)
            with self.assertRaises(ValueError):
                ffmpeg_tools.build_render_command(bad, "o.mp4")
        self.assertEqual(validate_local_path(r"C:\videos\a.mp4"),
                         r"C:\videos\a.mp4")
        with self.assertRaises(ValueError):
            broll.build_broll_command(
                "b.mp4", {"slots": [{"start": 0, "end": 1,
                                     "asset": "http://x/a.mp4"}]}, "o.mp4")
        with self.assertRaises(ValueError):
            audio_mix.build_mix_command("v.mp4", "o.mp4",
                                        music="https://x/m.mp3")


class SymlinkInitTests(unittest.TestCase):
    def test_init_refuses_symlinked_root_and_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real"; real.mkdir()
            link = root / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            code, _, err = run_main(["init", str(link)])
            self.assertEqual(code, 2)
            self.assertIn("symlink", err)
            self.assertEqual(list(real.iterdir()), [])

            project = root / "proj"; project.mkdir()
            outside = root / "outside.md"
            outside.write_text("keep me", encoding="utf-8")
            (project / "CLAUDE.md").symlink_to(outside)
            code, _, err = run_main(["init", str(project), "--force"])
            self.assertEqual(code, 2)
            self.assertEqual(outside.read_text(encoding="utf-8"), "keep me")


class MixAndBrollTests(unittest.TestCase):
    def test_mix_caps_and_cue_validation(self):
        for kwargs in ({"music_volume": 99}, {"duck_threshold": 2},
                       {"duck_ratio": 99}, {"music_volume": "alto"},
                       {"cues": [{"at": 1, "kind": "boom"}]},
                       {"cues": [{"at": "1", "kind": "pop"}]},
                       {"cues": [{"at": 99, "kind": "pop"}], "duration": 10},
                       {"cues": [{"at": 1, "kind": "pop", "gain": 99}]}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                audio_mix.build_mix_command("v.mp4", "o.mp4", **kwargs)

    def test_broll_short_asset_loops_and_string_timings(self):
        command = broll.build_broll_command(
            "b.mp4", {"slots": [{"start": "3", "end": "5.5",
                                 "asset": "short.mp4"}]}, "o.mp4")
        self.assertIn("-stream_loop", command)
        self.assertIn("2.500", command)
        with self.assertRaises(ValueError):
            broll.match_assets("cidade noite",
                               [{"path": "a.mp4", "tokens": "cidade"}])


class LoudnormDurationTests(unittest.TestCase):
    def test_loudnorm_resampled_and_trimmed_everywhere(self):
        graph = ffmpeg_tools.build_filter_graph(edited_duration=12.0)
        self.assertIn("loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad,"
                      "atrim=0:12.000", graph)
        command = audio_mix.build_mix_command("v.mp4", "o.mp4",
                                              music="m.mp3", duration=9)
        self.assertIn("atrim=0:9.000", " ".join(command))
        path = tracking.crop_path(
            [{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}],
            source_width=1080, source_height=1920)
        command = tracking.build_tracked_render_command("v.mp4", "o.mp4", path)
        self.assertIn("loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
                      " ".join(command))


class JsonMessageTests(unittest.TestCase):
    def test_malformed_json_names_file_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "edl-quebrado.json"
            bad.write_text("{oops", encoding="utf-8")
            transcript = Path(tmp) / "t.json"
            transcript.write_text(json.dumps({"words": [
                {"word": "oi", "start": 0, "end": 1}]}), encoding="utf-8")
            code, _, err = run_main(
                ["captions", str(transcript), "--edl", str(bad)])
            self.assertEqual(code, 2)
            self.assertIn("edl-quebrado.json", err)
            self.assertIn("line 1", err)
            with self.assertRaises(ValueError) as ctx:
                load_words(bad)
            self.assertIn("edl-quebrado.json", str(ctx.exception))
            wrong = Path(tmp) / "lista.json"
            wrong.write_text("[1, 2]", encoding="utf-8")
            code, _, err = run_main(
                ["captions", str(transcript), "--edl", str(wrong)])
            self.assertEqual(code, 2)
            self.assertIn("JSON object", err)


class ApprovalQuoteTests(unittest.TestCase):
    EDL = {"segments": [{"start": 0, "end": 2}, {"start": 3, "end": 5}],
           "source_duration": 6}

    def test_frame_path_url_quoted(self):
        page = qa.approval_sheet_html(
            self.EDL, ["minha pasta/cut #1.jpg", "b?.jpg"])
        self.assertIn('src="minha%20pasta/cut%20%231.jpg"', page)
        self.assertIn('src="b%3F.jpg"', page)

    def test_frame_count_mismatch_refused(self):
        with self.assertRaises(ValueError):
            qa.approval_sheet_html(self.EDL, ["only-one.jpg"])


class MotionTests(unittest.TestCase):
    def test_counter_and_chart_pt_br(self):
        ass = motion.counter_ass("prejuízo", 1234567.89, decimals=2,
                                 prefix="R$ ")
        self.assertIn("R$ 1.234.567,89", ass)
        chart = motion.bar_chart_ass("Custos", [("Juros", 1234.5)])
        self.assertIn("Juros  1.234,5", chart)

    def test_motion_limits(self):
        with self.assertRaises(ValueError):
            motion.counter_ass("x", float("inf"))
        with self.assertRaises(ValueError):
            motion.counter_ass("x", 10, decimals=99)
        with self.assertRaises(ValueError):
            motion.bar_chart_ass("x", [(str(i), i) for i in range(30)])
        with self.assertRaises(ValueError):
            motion.bar_chart_ass("x", [("a", float("nan"))])
        with self.assertRaises(ValueError):
            motion.callout_ass("x", x=2.0)
        with self.assertRaises(ValueError):
            motion.lower_third_ass("x", start=-1)
        with self.assertRaises(ValueError):
            motion.progress_ring_ass(duration=0)
        progress = motion.progress_ring_ass(duration=12)
        self.assertIn(r"\pos(151,1440)", progress)  # 75% height, safe zone


class CinemaDurationTests(unittest.TestCase):
    def test_plan_duration_accounts_crossfade(self):
        plan = cinema.build_plan(
            "T", ["logo-resolve", "morph-blob-hero", "neon-finance"], 3.0)
        self.assertEqual(plan["duration"], 8.0)
        self.assertEqual([s["start"] for s in plan["scenes"]], [0.0, 2.5, 5.0])
        graph = cinema.ffmpeg_filtergraph(plan)
        self.assertIn("offset=2.50", graph)
        self.assertIn("offset=5.00", graph)

    def test_cinema_caps_and_types(self):
        for args in (("T", ["logo-resolve"], 999), ("", ["logo-resolve"], 3),
                     ("T", "logo-resolve", 3),
                     ("T", ["logo-resolve"] * 60, 3)):
            with self.assertRaises(ValueError):
                cinema.build_plan(*args)


class McpTests(unittest.TestCase):
    def test_notifications_get_no_response(self):
        self.assertIsNone(mcp_server.handle(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertIsNone(mcp_server.handle(
            {"jsonrpc": "2.0", "method": "unknown/thing"}))
        resp = mcp_server.handle(
            {"jsonrpc": "2.0", "id": 1, "method": "notifications/initialized"})
        self.assertIn("error", resp)

    def test_nan_and_bad_types_rejected(self):
        resp = mcp_server.handle(
            {"jsonrpc": "2.0", "id": float("nan"), "method": "ping"})
        self.assertEqual(resp["error"]["code"], -32600)
        resp = mcp_server.handle(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": "nope"})
        self.assertEqual(resp["error"]["code"], -32602)
        for name, args in (
                ("reelforge_prompts_search", {"term": 123}),
                ("reelforge_prompts_search", {"term": "x" * 500}),
                ("reelforge_cinema_plan",
                 {"templates": ["logo-resolve"] * 60}),
                ("reelforge_cinema_plan",
                 {"templates": ["logo-resolve"], "title": 42})):
            with self.assertRaises(ValueError):
                mcp_server.call_tool(name, args)


class SeoTests(unittest.TestCase):
    def test_seo_sanitizes_injection(self):
        sample = words("#promo @loja https://exemplo.com banco cobrou "
                       "taxa indevida juros abusivos contrato")
        pack = distribute.seo_pack(sample, niche="direito\n#bancário @x")
        self.assertNotIn("#promo", pack["hook_first_line"])
        self.assertNotIn("@", pack["hook_first_line"])
        self.assertNotIn("http", pack["hook_first_line"])
        self.assertNotIn("https", pack["seo_keywords"])
        self.assertNotIn("\n", pack["niche"])
        self.assertEqual(len(pack["hashtags_exactly_5"]), 5)
        self.assertEqual(len(set(pack["hashtags_exactly_5"])), 5)
        with self.assertRaises(ValueError):
            distribute.seo_pack([])


class NumericCapsAndExtensionTests(unittest.TestCase):
    def test_cli_ceilings(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "t.json"
            transcript.write_text(json.dumps({"words": [
                {"word": "oi", "start": 0, "end": 1}]}), encoding="utf-8")
            for argv in (["plan", str(transcript), "--padding", "999"],
                         ["plan", str(transcript), "--duration", "1e9"],
                         ["cinema", "plan", "--seconds", "999"],
                         ["motion", "counter", "x", "--duration", "99999"],
                         ["qa", "--lufs", "50"],
                         ["scenes", "list", "--limit", "999999"]):
                code, _, err = run_main(argv)
                self.assertEqual(code, 2, argv)
                self.assertIn("must be", err, argv)

    def test_output_extensions(self):
        code, _, err = run_main(["render", "src.mp4", "out.txt"])
        self.assertEqual(code, 2)
        self.assertIn(".mp4", err)
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "t.json"
            transcript.write_text(json.dumps({"words": [
                {"word": "oi", "start": 0, "end": 1}]}), encoding="utf-8")
            code, _, err = run_main(
                ["captions", str(transcript), "-o", str(Path(tmp) / "c.mp4")])
            self.assertEqual(code, 2)
            self.assertIn(".ass", err)
        for fn in (lambda: audio_mix.build_mix_command("v.mp4", "o.wav"),
                   lambda: broll.build_broll_command(
                       "b.mp4", {"slots": []}, "o.txt"),
                   lambda: cinema.render_command(
                       cinema.build_plan("T", ["logo-resolve"], 3), "o.txt"),
                   lambda: voice.provider_plan(
                       "xtts", sample="s.wav", script="olá mundo",
                       output="voice.mp3"),
                   lambda: ffmpeg_tools.extract_audio("v.mp4", "a.mp3")):
            with self.assertRaises(ValueError):
                fn()


class AtomicWriteTests(unittest.TestCase):
    def test_permission_preserved_and_fsync(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "file.txt"
            target.write_text("old", encoding="utf-8")
            os.chmod(target, 0o640)
            with mock.patch("os.fsync", wraps=os.fsync) as fsync:
                atomic_write_text("new", target)
            self.assertGreaterEqual(fsync.call_count, 1)
            fresh = Path(tmp) / "fresh.txt"
            if os.name != "nt":
                # Fresh-file mode follows the umask (0644 at umask 022,
                # tighter under 077): pin it so the assert is portable.
                old_umask = os.umask(0o022)
                try:
                    atomic_write_text("x", fresh)
                finally:
                    os.umask(old_umask)
            else:
                atomic_write_text("x", fresh)
            if os.name == "nt":
                # Windows has no POSIX mode bits (st_mode reports 0o666);
                # mode preservation is a POSIX guarantee. Content + fsync
                # above are the cross-platform part.
                self.assertEqual(target.read_text(encoding="utf-8"), "new")
            else:
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
                self.assertEqual(stat.S_IMODE(fresh.stat().st_mode), 0o644)


class MarginVTests(unittest.TestCase):
    def test_caption_and_brand_above_bottom_safe_zone(self):
        for style in CAPTION_STYLES:
            line = next(l for l in to_ass([Word("oi", 0, 1)], style=style)
                        .splitlines() if l.startswith("Style:"))
            margin_v = int(line.rsplit(",", 3)[-2])
            self.assertGreaterEqual(margin_v, 423, style)  # 22% of 1920
            self.assertTrue(460 <= margin_v <= 520, style)
        brand = next(l for l in to_title_ass("Oi", brand="Roger")
                     .splitlines() if l.startswith("Style: Brand"))
        self.assertGreaterEqual(int(brand.rsplit(",", 3)[-2]), 423)  # 430: gap below captions, above safe zone


if __name__ == "__main__":
    unittest.main()
