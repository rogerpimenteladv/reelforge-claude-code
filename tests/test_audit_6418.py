"""Audit loop v6.4.18 (code front): injection, distinct-output, dry-run,
finite/range validation, WAV QA, dash paths, normalized EDL, clear
errors, benchmark equality. Each test guards one fixed error class."""
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import audio_mix, broll, cinema, cli, ffmpeg_tools, mcp_server
from reelforge import qa, tracking, voice
from reelforge.benchmark import PROJECTS, benchmark_markdown
from reelforge.core import Word, analyze_transcript
from reelforge.retakes import apply_retakes_to_edl
from reelforge.three_d import three_scene_html

REPO = Path(__file__).resolve().parents[1]
WORDS_JSON = {"words": [{"word": "olá", "start": 0.0, "end": 0.4},
                        {"word": "mundo", "start": 0.5, "end": 1.0},
                        {"word": "de", "start": 4.0, "end": 4.3},
                        {"word": "novo", "start": 4.4, "end": 5.0}]}


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class PowerShellInjectionTests(unittest.TestCase):
    EVIL = ["a;b.mp4", "$(calc)", "x`id`", "a&b", "a|b", "(x)", "{x}",
            "#comment", "~user", "a b.mp4", "o'clock", "a\nb", "a$b",
            'say "hi"', "a>b", "a<b", "a*b", "a?b", "a!b", "a^b"]

    def test_cli_quote_allowlist(self):
        with mock.patch.object(cli.os, "name", "nt"):
            quoted = cli._quote_cmd(
                ["ffmpeg", "-i", "C:\\videos\\a.mp4", "--flag=1", "-o.mp4"]
                + self.EVIL + [""])
        for evil in self.EVIL:
            self.assertIn("'" + evil.replace("'", "''") + "'", quoted)
        self.assertIn("ffmpeg -i C:\\videos\\a.mp4 --flag=1 -o.mp4", quoted)
        self.assertTrue(quoted.endswith("''"))

    def test_voice_quote_allowlist(self):
        quoted = voice._powershell_quote(["tts", "--text"] + self.EVIL)
        for evil in self.EVIL:
            self.assertIn("'" + evil.replace("'", "''") + "'", quoted)
        self.assertTrue(quoted.startswith("tts --text "))

    def test_openvoice_comment_cannot_break_out(self):
        # v6.4.28: newline in the sample path is refused outright.
        with self.assertRaises(ValueError):
            voice.provider_plan(
                "openvoice", sample="a.wav\nRemove-Item C:\\ -Recurse",
                script="Olá.\r\ncalc")
        plan = voice.provider_plan(
            "openvoice", sample="a.wav", script="Olá.\r\ncalc")
        for command in plan["commands"]:
            self.assertNotIn("\n", command)
            self.assertNotIn("\r", command)
        self.assertIn("# 2) convert", plan["commands"][1])


class DistinctOutputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.transcript = self.tmp / "t.json"
        self.transcript.write_text(json.dumps(WORDS_JSON), encoding="utf-8")

    def test_mix_every_input(self):
        video = self.tmp / "v.mp4"; video.touch()
        music = self.tmp / "m.mp3"; music.touch()
        code, _, err = run_main(["mix", "render", "--video", str(video),
                                 "--music", str(music), "-o", str(music)])
        self.assertEqual(code, 2); self.assertIn("must differ", err)
        studio = self.tmp / "studio.json"
        studio.write_text(json.dumps({"scenes": [
            {"index": 0, "start": 0.0, "sfx": "whoosh"}]}), encoding="utf-8")
        sfx_target = self.tmp / "sfx" / "whoosh.wav"
        code, _, err = run_main(["mix", "render", "--video", str(video),
                                 "--studio", str(studio),
                                 "--sfx-dir", str(self.tmp / "sfx"),
                                 "-o", str(sfx_target)])
        self.assertEqual(code, 2); self.assertIn("must differ", err)

    def test_render_aux_inputs(self):
        for flag in ("--captions", "--title-file", "--overlay-ass", "--edl"):
            out = self.tmp / "out.mp4"
            code, _, err = run_main(
                ["render", str(self.tmp / "src.mp4"), str(out),
                 flag, str(out)])
            self.assertEqual(code, 2, flag); self.assertIn("must differ", err)

    def test_broll_render_plan_and_assets(self):
        asset = self.tmp / "asset.mp4"; asset.touch()
        plan = self.tmp / "plan.json"
        plan.write_text(json.dumps({"mode": "pip", "slots": [
            {"start": 4.0, "end": 6.0, "asset": str(asset)}]}),
            encoding="utf-8")
        for out in (asset, plan):
            code, _, err = run_main(
                ["broll", "render", "--plan", str(plan),
                 "--base", str(self.tmp / "base.mp4"), "-o", str(out)])
            self.assertEqual(code, 2); self.assertIn("must differ", err)

    def test_retakes_voice_tracking(self):
        code, _, _ = run_main(["retakes", str(self.transcript),
                               "-o", str(self.transcript)])
        self.assertEqual(code, 2)
        sample = self.tmp / "s.wav"; sample.touch()
        script = self.tmp / "script.txt"; script.write_text("Olá.")
        code, _, _ = run_main(["voice", "consent", "--speaker", "A",
                               "--owner", "A", "--purpose", "x",
                               "--sample", str(sample), "-o", str(sample)])
        self.assertEqual(code, 2)
        for out in (sample, script):
            code, _, _ = run_main(["voice", "plan", "--sample", str(sample),
                                   "--script", str(script), "-o", str(out)])
            self.assertEqual(code, 2)
        detections = self.tmp / "d.json"; detections.touch()
        code, _, _ = run_main(["tracking", "plan", "--detections",
                               str(detections), "--width", "100",
                               "--height", "100", "-o", str(detections)])
        self.assertEqual(code, 2)

    def test_batch_seeds_existing_and_never_overwrites_source(self):
        src, out_dir = self.tmp / "in", self.tmp / "out"
        src.mkdir(); out_dir.mkdir()
        (src / "a.mp4").write_bytes(b"source")
        (out_dir / "a-final.mp4").write_bytes(b"existing")
        commands = []
        with mock.patch.object(cli, "probe", return_value={
                "has_audio": True, "has_video": True, "width": 1080, "duration": 1.0}), \
             mock.patch.object(cli, "run_render",
                               side_effect=commands.append):
            code, _, _ = run_main(["batch", str(src), str(out_dir)])
        self.assertEqual(code, 0)
        self.assertEqual((out_dir / "a-final.mp4").read_bytes(), b"existing")
        self.assertNotIn(str(out_dir / "a-final.mp4"), commands[0])
        # same-folder: a-final.mp4 is itself a source, must survive
        (src / "a-final.mp4").write_bytes(b"second-source")
        commands.clear()
        with mock.patch.object(cli, "probe", return_value={
                "has_audio": True, "has_video": True, "width": 1080, "duration": 1.0}), \
             mock.patch.object(cli, "run_render",
                               side_effect=commands.append):
            code, _, _ = run_main(["batch", str(src), str(src)])
        self.assertEqual(code, 0)
        self.assertEqual((src / "a.mp4").read_bytes(), b"source")
        self.assertEqual((src / "a-final.mp4").read_bytes(), b"second-source")
        outputs = [c[-1] for c in commands]
        self.assertNotIn(str(src / "a-final.mp4"), outputs)
        self.assertNotIn(str(src / "a.mp4"), outputs)


class DryRunAndFlagsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.transcript = self.tmp / "t.json"
        self.transcript.write_text(json.dumps(WORDS_JSON), encoding="utf-8")

    def test_cinema_player_and_plan_dry_run_write_nothing(self):
        player = self.tmp / "player.html"
        code, _, _ = run_main(["cinema", "player", "-o", str(player),
                               "--dry-run"])
        self.assertEqual(code, 0); self.assertFalse(player.exists())
        plan = self.tmp / "plan.json"
        code, out, _ = run_main(["cinema", "plan", "-o", str(plan),
                                 "--dry-run"])
        self.assertEqual(code, 0); self.assertFalse(plan.exists())
        self.assertIn("scenes", out)

    def test_cinema_render_dry_run_needs_no_ffmpeg(self):
        with mock.patch.object(cli, "require_tool",
                               side_effect=AssertionError("required!")):
            code, out, _ = run_main(["cinema", "render", "--dry-run",
                                     "-o", str(self.tmp / "c.mp4")])
        self.assertEqual(code, 0); self.assertIn("ffmpeg", out)

    def test_broll_scan_plan_dry_run_write_nothing(self):
        folder = self.tmp / "assets"; folder.mkdir()
        (folder / "city.mp4").touch()
        catalog = self.tmp / "catalog.json"
        code, _, _ = run_main(["broll", "scan", "--folder", str(folder),
                               "-o", str(catalog), "--dry-run"])
        self.assertEqual(code, 0); self.assertFalse(catalog.exists())
        plan = self.tmp / "plan.json"
        code, _, _ = run_main(["broll", "plan", "--transcript",
                               str(self.transcript), "--folder", str(folder),
                               "-o", str(plan), "--dry-run"])
        self.assertEqual(code, 0); self.assertFalse(plan.exists())

    def test_tracking_detect_dry_run_executes_nothing(self):
        out = self.tmp / "d.json"
        (self.tmp / "in.mp4").write_bytes(b"\x00" * 16)
        with mock.patch.object(cli.tracking_mod, "detect_faces_opencv",
                               side_effect=AssertionError("executed!")):
            code, stdout, _ = run_main(
                ["tracking", "detect", "--source", str(self.tmp / "in.mp4"),
                 "-o", str(out), "--dry-run"])
        self.assertEqual(code, 0); self.assertFalse(out.exists())
        self.assertIn("dry-run", stdout)

    def test_broll_render_mode_overrides_plan(self):
        plan = {"mode": "pip", "slots": [
            {"start": 4.0, "end": 6.0, "mode": "pip", "asset": "a.mp4"}]}
        graph = " ".join(broll.build_broll_command(
            "base.mp4", plan, "out.mp4", mode="fullscreen"))
        self.assertIn("scale=1080:1920", graph)
        self.assertNotIn("drawbox", graph)  # pip inset border gone
        plan_file = self.tmp / "plan.json"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        code, out, _ = run_main(["broll", "render", "--plan", str(plan_file),
                                 "--base", "base.mp4", "-o", "out.mp4",
                                 "--mode", "split", "--dry-run"])
        self.assertEqual(code, 0); self.assertIn("1080:960", out)

    def test_render_style_plus_grade_is_clear_error(self):
        code, _, err = run_main(["render", "src.mp4", "out.mp4",
                                 "--style", "autoridade-ouro",
                                 "--grade", "clean-studio"])
        self.assertEqual(code, 2)
        self.assertIn("--style and --grade", err)


class ValidationTests(unittest.TestCase):
    def test_tracking_detections_finite_and_range(self):
        tmp = Path(tempfile.mkdtemp())
        bad_rows = [
            {"t": float("nan"), "x": 0, "y": 0, "w": 10, "h": 10},
            {"t": 0, "x": float("inf"), "y": 0, "w": 10, "h": 10},
            {"t": -1, "x": 0, "y": 0, "w": 10, "h": 10},
            {"t": 0, "x": 0, "y": 0, "w": 0, "h": 10},
            {"t": 0, "x": 0, "y": 0, "w": 10, "h": -5},
            {"t": True, "x": 0, "y": 0, "w": 10, "h": 10},
            {"t": "0", "x": 0, "y": 0, "w": 10, "h": 10},
        ]
        for row in bad_rows:
            path = tmp / "d.json"
            path.write_text(json.dumps({"detections": [row]}))
            with self.assertRaises(ValueError, msg=str(row)):
                tracking.load_detections(path)

    def test_broll_slots_validated(self):
        for slot in ({"start": -1, "end": 2, "asset": "a.mp4"},
                     {"start": 2, "end": 2, "asset": "a.mp4"},
                     {"start": 3, "end": 2, "asset": "a.mp4"},
                     {"start": float("nan"), "end": 2, "asset": "a.mp4"},
                     {"start": 0, "end": float("inf"), "asset": "a.mp4"},
                     {"start": 0, "end": 2, "mode": "zoom", "asset": "a.mp4"}):
            with self.assertRaises(ValueError, msg=str(slot)):
                broll.build_broll_command("b.mp4", {"slots": [slot]}, "o.mp4")

    def test_audio_mix_and_edited_duration(self):
        for kwargs in ({"music_volume": float("nan")}, {"music_volume": -1},
                       {"duration": 0}, {"duration": float("inf")}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                audio_mix.build_mix_command("v.mp4", "o.mp4", **kwargs)
        for value in (float("nan"), float("inf"), 0, -3):
            with self.assertRaises(ValueError):
                ffmpeg_tools.build_filter_graph(edited_duration=value)

    def test_main_catches_overflow_and_zero_division(self):
        tmp = Path(tempfile.mkdtemp())
        transcript = tmp / "t.json"
        transcript.write_text(json.dumps(WORDS_JSON))
        for error in (OverflowError("huge"), ZeroDivisionError("zero")):
            with mock.patch.object(cli, "analyze_transcript",
                                   side_effect=error):
                code, _, err = run_main(["analyze", str(transcript)])
            self.assertEqual(code, 2); self.assertIn(str(error), err)


class VoiceWavQaTests(unittest.TestCase):
    def _wav(self, tmp, frames=1600, rate=16000):
        path = tmp / "a.wav"
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1); handle.setsampwidth(2)
            handle.setframerate(rate)
            handle.writeframes(struct.pack(f"<{frames}h", *([8000] * frames)))
        return path

    def test_forged_header_duration_uses_real_samples(self):
        tmp = Path(tempfile.mkdtemp())
        path = self._wav(tmp)  # 0.1s real
        data = bytearray(path.read_bytes())
        struct.pack_into("<I", data, 40, 16000 * 3600 * 2)  # claim 1 hour
        struct.pack_into("<I", data, 4, 36 + 16000 * 3600 * 2)
        path.write_bytes(bytes(data))
        report = voice.analyze_wav_sample(path)
        self.assertAlmostEqual(report["duration"], 0.1, places=3)
        self.assertFalse(report["ready"])

    def test_zero_rate_and_channels_rejected(self):
        tmp = Path(tempfile.mkdtemp())
        for rate, channels in ((0, 1), (16000, 0)):
            fmt = struct.pack("<HHIIHH", 1, channels, rate,
                              rate * channels * 2, channels * 2, 16)
            body = (b"WAVEfmt " + struct.pack("<I", 16) + fmt
                    + b"data" + struct.pack("<I", 4) + b"\0\0\0\0")
            path = tmp / f"x{rate}_{channels}.wav"
            path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
            with self.assertRaises(ValueError):
                voice.analyze_wav_sample(path)


class DashPathTests(unittest.TestCase):
    def test_all_safe_copies_prefix_dash_even_with_separator(self):
        for safe in (ffmpeg_tools._safe_input_path, audio_mix._safe,
                     broll._safe, tracking._safe):
            self.assertEqual(safe("-a/b.mp4"), "./-a/b.mp4")
            self.assertEqual(safe("-a\\b.mp4"), "./-a\\b.mp4")
            self.assertEqual(safe("a/b.mp4"), "a/b.mp4")
        plan = cinema.build_plan("T", ["logo-resolve"], 3.0)
        self.assertEqual(cinema.render_command(plan, "-a/b.mp4")[-1],
                         "./-a/b.mp4")
        self.assertEqual(cinema.render_command(plan, "-a\\b.mp4")[-1],
                         "./-a\\b.mp4")


class NormalizedEdlTests(unittest.TestCase):
    EDL = {"source": "take.mp4", "source_duration": 10.0,
           "edited_duration": 999.0,  # forged total must be ignored
           "segments": [{"index": 7, "start": 0.0, "end": 3.0},
                        {"index": 9, "start": 5.0, "end": 8.0}]}

    def test_qa_approval_export_recompute(self):
        report = qa.self_check(edl=self.EDL)
        ratio = next(c for c in report["checks"]
                     if c["check"] == "pause-cut ratio sane")
        self.assertTrue(ratio["pass"]); self.assertIn("6.0s", ratio["detail"])
        page = qa.approval_sheet_html(self.EDL, ["a.jpg", "b.jpg"])
        self.assertIn("edited duration 6.0s", page)
        self.assertIn("#0", page)
        xml = qa.export_fcpxml(self.EDL)
        self.assertIn('duration="180/30s"', xml)
        self.assertNotIn("999", xml)

    def test_cmx3600_strips_cr_lf(self):
        # v6.4.28: control chars in the source path are refused
        # outright (stronger than stripping); the title is sanitized.
        with self.assertRaises(ValueError):
            qa.export_cmx3600({**self.EDL,
                               "source": "a.mp4\r\n002  AX  evil"})
        cmx = qa.export_cmx3600(self.EDL, title="T\r\nFCM: DROP")
        self.assertNotIn("\r", cmx)
        self.assertEqual(
            sum(1 for line in cmx.splitlines()
                if line.startswith("FCM:")), 1)
        self.assertNotIn("\n002  AX  evil", cmx)

    def test_invalid_segments_raise_everywhere(self):
        bad = {"segments": [{"start": 5.0, "end": 5.0}]}
        for func in (lambda: qa.self_check(edl=bad),
                     lambda: qa.approval_sheet_html(bad, ["a.jpg"]),
                     lambda: qa.export_cmx3600(bad),
                     lambda: qa.export_fcpxml(bad)):
            with self.assertRaises(ValueError):
                func()


class ClearErrorTests(unittest.TestCase):
    def test_missing_options_are_clear_errors(self):
        for argv in (["voice", "qa"], ["tracking", "detect"],
                     ["scenes", "show"], ["styles", "show"],
                     ["motion", "chart", "Titulo"],
                     ["ecosystem", "onboard"]):
            code, _, err = run_main(argv)
            self.assertEqual(code, 2, argv)
            self.assertTrue("usage" in err.lower() or "--items" in err,
                            (argv, err))

    def test_transcribe_hint_per_platform(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "in.mp4"
            src.write_bytes(b"fake")
            with mock.patch.dict(sys.modules, {"faster_whisper": None}):
                with mock.patch.object(cli.sys, "platform", "darwin"):
                    code, _, err = run_main(["transcribe", str(src)])
                self.assertEqual(code, 2)
                self.assertIn(".venv/bin/python", err)
                self.assertNotIn("Scripts", err)
                with mock.patch.object(cli.sys, "platform", "win32"):
                    code, _, err = run_main(["transcribe", str(src)])
                self.assertIn(".venv\\Scripts\\python.exe", err)


class MinorFixTests(unittest.TestCase):
    def test_analyze_zero_zero_word(self):
        with self.assertRaises(ValueError):
            analyze_transcript([Word("oi", 0.0, 0.0)])

    def test_retakes_removing_everything_is_error(self):
        edl = {"source_duration": 4.0,
               "segments": [{"start": 0.0, "end": 4.0}]}
        report = {"removals": [{"remove_start": 0.0, "remove_end": 4.0}]}
        with self.assertRaises(ValueError):
            apply_retakes_to_edl(edl, report)

    def test_scan_catalog_file_is_error(self):
        tmp = Path(tempfile.mkdtemp())
        file_path = tmp / "not-a-folder.mp4"; file_path.touch()
        with self.assertRaises(ValueError):
            broll.scan_catalog(file_path)

    def test_three_d_docstring_honest_about_cdn(self):
        self.assertIn("CDN", three_scene_html.__doc__)
        self.assertNotIn("Self-contained", three_scene_html.__doc__)

    def test_mcp_rejects_non_integer_mode_and_string_templates(self):
        for mode in ("2", 2.5, True, 9):
            with self.assertRaises(ValueError, msg=repr(mode)):
                mcp_server.call_tool("reelforge_ecosystem", {"mode": mode})
        for templates in ("logo-resolve", [1], "x"):
            with self.assertRaises(ValueError, msg=repr(templates)):
                mcp_server.call_tool("reelforge_cinema_plan",
                                     {"templates": templates})


class BenchmarkTests(unittest.TestCase):
    def test_openmotion_stars_and_markdown_equals_doc(self):
        self.assertEqual(PROJECTS["OpenMotion"]["stars"], 20271)
        doc = (REPO / "docs" / "BENCHMARK.md").read_text(encoding="utf-8")
        self.assertEqual(benchmark_markdown(), doc)


if __name__ == "__main__":
    unittest.main()
