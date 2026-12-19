"""Audit v6.4.22 (code front) regression guards.

Each test pins one error class fixed in this round: -nostdin/stdin
DEVNULL, atomic media outputs, PowerShell quoting, validate-before-write,
UNC/empty/NUL paths, tracking detect, symlink frames, sidecar distinct,
mix validate-before-synth, MCP bad-line survival, probe video_duration,
C0 stripping, retakes EDL validation, atomic_write hardening, irrelevant
flags, plan existence fields, collection caps, forged-dict injection,
analyze -o, seo --edl and cinema fontfile discovery.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (  # noqa: E402
    audio_mix, broll, cinema, cli, ecosystem, ffmpeg_tools, mcp_server,
    motion, qa, retakes, styles, three_d, tracking, voice,
)
from reelforge.core import (  # noqa: E402
    Segment, Word, atomic_write_text, to_ass, to_srt, validate_local_path,
    words_from_data,
)

WORDS = [Word("banco", 0.0, 0.4), Word("contrato", 0.5, 1.0),
         Word("juros", 30.0, 30.5), Word("altos", 30.6, 31.0)]
WORDS_JSON = {"words": [{"word": w.text, "start": w.start, "end": w.end}
                        for w in WORDS]}
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sys, "stdout", out), \
            mock.patch.object(sys, "stderr", err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.transcript = self.tmp / "t.json"
        self.transcript.write_text(json.dumps(WORDS_JSON), encoding="utf-8")


class NostdinTests(unittest.TestCase):
    def test_every_ffmpeg_command_has_nostdin(self):
        commands = [
            ffmpeg_tools.build_render_command("in.mp4", "out.mp4"),
            ffmpeg_tools.extract_audio("in.mp4", "out.wav"),
            ffmpeg_tools.preview_command("in.mp4", "f.png", at_seconds=1),
            audio_mix.synth_sfx_command("pop", "pop.wav"),
            audio_mix.build_mix_command("v.mp4", "o.mp4", music="m.mp3"),
            broll.build_broll_command("base.mp4", {"slots": [{"start": 0, "end": 2, "asset": "a.mp4"}]}, "o.mp4"),
            tracking.build_tracked_render_command(
                "in.mp4", "o.mp4",
                tracking.crop_path(
                    [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
                    source_width=1920, source_height=1080)),
            cinema.render_command(
                cinema.build_plan("Oi", ["morph-blob-hero"], 1.0), "o.mp4"),
        ]
        for command in commands:
            self.assertIn("-nostdin", command, command)
        plan = voice.provider_plan("xtts", sample="v.wav", script="Oi.")
        self.assertIn("-nostdin", plan["join_command"])

    def test_run_render_injects_nostdin_and_devnull(self):
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffmpeg"), \
                mock.patch.object(ffmpeg_tools.subprocess, "run") as run:
            ffmpeg_tools.run_render(["ffmpeg", "-y", "-i", "a.mp4", "b.mp4"])
        args, kwargs = run.call_args
        self.assertEqual(args[0][1], "-nostdin")
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)


class AtomicMediaTests(TmpCase):
    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg required")
    def test_failed_render_preserves_previous_output(self):
        out = self.tmp / "final.mp4"
        out.write_bytes(b"previous-good")
        bad = ["ffmpeg", "-nostdin", "-y", "-i",
               str(self.tmp / "missing.mp4"), str(out)]
        with self.assertRaises(Exception):
            cli._run_media(bad, out)
        self.assertEqual(out.read_bytes(), b"previous-good")
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()),
                         ["final.mp4", "t.json"])

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg required")
    def test_successful_render_replaces_atomically_same_extension(self):
        src = self.tmp / "src.mp4"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
             "-y", "-f", "lavfi", "-i", "color=black:s=64x64:d=0.5:r=10",
             "-f", "lavfi", "-i", "sine=frequency=440:d=0.5",
             "-shortest", str(src)], check=True, stdin=subprocess.DEVNULL)
        out = self.tmp / "final.mp4"
        out.write_bytes(b"old")
        command = ffmpeg_tools.build_render_command(src, out)
        cli._run_media(command, out)
        info = ffmpeg_tools.probe(out)
        self.assertTrue(info["has_video"])
        self.assertGreater(info["video_duration"], 0)
        leftovers = [p.name for p in self.tmp.iterdir()
                     if p.name not in {"src.mp4", "final.mp4", "t.json"}]
        self.assertEqual(leftovers, [])


class PowerShellQuoteTests(unittest.TestCase):
    def test_comma_and_at_are_quoted(self):
        for quote in (cli._quote_cmd, voice._powershell_quote):
            with mock.patch.object(cli.os, "name", "nt"):
                quoted = quote(["tts", "--text", "a,b", "@file", "x@y", ""])
            self.assertIn("'a,b'", quoted)
            self.assertIn("'@file'", quoted)
            self.assertIn("'x@y'", quoted)
            self.assertIn("''", quoted)  # empty arg never dropped

    def test_f5_plan_has_no_empty_argument(self):
        plan = voice.provider_plan("f5", sample="v.wav", script="Oi.")
        self.assertNotIn("''", plan["commands"][0])
        self.assertNotIn('""', plan["commands"][0])
        self.assertIn("transcreva aqui", plan["commands"][0])


class PathValidationTests(unittest.TestCase):
    def test_unc_empty_nul_rejected(self):
        for bad in (r"\\server\share\x.mp4", "//server/x.mp4",
                    r"\/server/x", r"/\server/x", "", "   ", "a\x00b"):
            with self.assertRaises(ValueError, msg=bad):
                validate_local_path(bad)
        self.assertEqual(validate_local_path(r"C:\videos\a.mp4"),
                         r"C:\videos\a.mp4")


class TranscribeValidateFirstTests(TmpCase):
    def test_no_words_never_overwrites_previous_transcript(self):
        out = self.tmp / "transcript.json"
        out.write_text('{"previous": true}', encoding="utf-8")
        source = self.tmp / "in.mp4"
        source.write_bytes(b"x")

        class FakeSegment:
            start, end, text, words = 0.0, 1.0, "", []

        class FakeInfo:
            language = "pt"

        class FakeModel:
            def __init__(self, *a, **k):
                pass

            def transcribe(self, *a, **k):
                return [FakeSegment()], FakeInfo()

        fake_module = mock.MagicMock()
        fake_module.WhisperModel = FakeModel
        with mock.patch.dict(sys.modules, {"faster_whisper": fake_module}), \
                mock.patch.object(cli, "_run_media"):
            code, _, err = run_main(
                ["transcribe", str(source), "-o", str(out)])
        self.assertEqual(code, 2)
        self.assertEqual(out.read_text(encoding="utf-8"),
                         '{"previous": true}')


class TrackingDetectTests(TmpCase):
    def test_detect_validates_path_and_every(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            tracking.detect_faces_opencv(r"\\server\x.mp4")
        with self.assertRaises(FileNotFoundError):
            tracking.detect_faces_opencv(self.tmp / "missing.mp4")
        source = self.tmp / "in.mp4"
        source.write_bytes(b"x")
        with self.assertRaises(ValueError):
            tracking.detect_faces_opencv(source, every_seconds=0)
        with self.assertRaises(ValueError):
            tracking.detect_faces_opencv(source, every_seconds=True)

    def test_detect_isopened_and_finally_release(self):
        source = self.tmp / "in.mp4"
        source.write_bytes(b"x")
        released = []

        class Capture:
            def __init__(self, opened=True, explode=False):
                self.opened, self.explode = opened, explode

            def isOpened(self):
                return self.opened

            def get(self, _prop):
                return 30.0

            def read(self):
                if self.explode:
                    raise RuntimeError("decode boom")
                return False, None

            def release(self):
                released.append(True)

        def fake_cv2(capture):
            module = mock.MagicMock()
            module.CascadeClassifier.return_value = mock.MagicMock(
                **{"empty.return_value": False})
            module.data.haarcascades = "/fake/"
            module.VideoCapture.return_value = capture
            module.CAP_PROP_FPS = 5
            return module

        with mock.patch("reelforge.ffmpeg_tools.probe",
                        return_value={"format_name": "mov,mp4"}), \
                mock.patch.dict(sys.modules,
                                {"cv2": fake_cv2(Capture(opened=False))}):
            with self.assertRaises(ValueError):
                tracking.detect_faces_opencv(source)
        self.assertEqual(released, [True])
        released.clear()
        with mock.patch("reelforge.ffmpeg_tools.probe",
                        return_value={"format_name": "mov,mp4"}), \
                mock.patch.dict(sys.modules,
                                {"cv2": fake_cv2(Capture(explode=True))}):
            with self.assertRaises(RuntimeError):
                tracking.detect_faces_opencv(source)
        self.assertEqual(released, [True])  # finally: always released


class SymlinkFrameTests(TmpCase):
    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks required")
    def test_preview_refuses_symlinked_out_dir(self):
        real = self.tmp / "real"
        real.mkdir()
        link = self.tmp / "link"
        try:
            link.symlink_to(real, target_is_directory=True)
        except OSError:
            self.skipTest("cannot create symlink")
        info = {"duration": 5.0, "video_duration": 5.0,
                "has_video": True, "width": 100}
        with mock.patch.object(cli, "probe", return_value=info):
            code, _, err = run_main(
                ["preview", "v.mp4", "--times", "1",
                 "--out-dir", str(link)])
        self.assertEqual(code, 2)
        self.assertIn("symlink", err)

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks required")
    def test_approval_refuses_symlinked_frame_dir(self):
        edl = self.tmp / "edl.json"
        edl.write_text(json.dumps(
            {"segments": [{"start": 0, "end": 2}]}), encoding="utf-8")
        real = self.tmp / "real"
        real.mkdir()
        frame_dir = self.tmp / "sheet-frames"
        try:
            frame_dir.symlink_to(real, target_is_directory=True)
        except OSError:
            self.skipTest("cannot create symlink")
        info = {"duration": 5.0, "video_duration": 5.0,
                "has_video": True, "width": 100}
        with mock.patch.object(cli, "probe", return_value=info):
            code, _, err = run_main(
                ["approval", "--source", "v.mp4", "--edl", str(edl),
                 "-o", str(self.tmp / "sheet.html")])
        self.assertEqual(code, 2)
        self.assertIn("symlink", err)


class BrollSidecarTests(TmpCase):
    def test_scan_output_must_differ_from_sidecar(self):
        folder = self.tmp / "assets"
        folder.mkdir()
        (folder / "city.mp4").write_bytes(b"x")
        sidecar = folder / "city.mp4.json"
        sidecar.write_text('{"title": "city"}', encoding="utf-8")
        code, _, err = run_main(
            ["broll", "scan", "--folder", str(folder), "-o", str(sidecar)])
        self.assertEqual(code, 2)
        self.assertIn("must differ", err)


class MixValidateFirstTests(TmpCase):
    def test_bad_music_synthesizes_no_sfx(self):
        video = self.tmp / "v.mp4"
        video.write_bytes(b"x")
        studio = self.tmp / "studio.json"
        studio.write_text(json.dumps({"scenes": [
            {"index": 0, "start": 0.0, "sfx": "whoosh"}]}),
            encoding="utf-8")
        sfx_dir = self.tmp / "sfx"
        code, _, _ = run_main(
            ["mix", "render", "--video", str(video),
             "--music", str(self.tmp / "missing.mp3"),
             "--studio", str(studio), "--sfx-dir", str(sfx_dir),
             "-o", str(self.tmp / "out.mp4")])
        self.assertEqual(code, 2)
        self.assertFalse((sfx_dir / "whoosh.wav").exists())


class McpSurvivalTests(unittest.TestCase):
    def serve_lines(self, payload: bytes) -> list[dict]:
        stdin = io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8")
        stdout = io.StringIO()
        with mock.patch.object(mcp_server.sys, "stdin", stdin), \
                mock.patch.object(mcp_server.sys, "stdout", stdout):
            self.assertEqual(mcp_server.serve(), 0)
        return [json.loads(line) for line in stdout.getvalue().splitlines()]

    def test_invalid_line_then_valid_line(self):
        ping = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"})
        responses = self.serve_lines(
            ("not json\n" + ping + "\n").encode("utf-8"))
        self.assertEqual(responses[0]["error"]["code"], -32700)
        self.assertEqual(responses[1]["id"], 7)

    def test_non_utf8_and_deep_nesting_survive(self):
        ping = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})
        deep = "[" * 5000 + "]" * 5000
        responses = self.serve_lines(
            b"\xff\xfe bad\n" + deep.encode() + b"\n"
            + ping.encode() + b"\n")
        self.assertEqual(responses[0]["error"]["code"], -32700)
        self.assertIn(responses[1]["error"]["code"], (-32700, -32600, -32603))
        self.assertEqual(responses[-1]["id"], 1)

    def test_oversized_line_is_drained(self):
        ping = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        payload = ("x" * (mcp_server.MAX_LINE_CHARS + 100) + "\n"
                   + ping + "\n").encode("utf-8")
        responses = self.serve_lines(payload)
        self.assertEqual(responses[0]["error"]["code"], -32600)
        self.assertEqual(responses[1]["id"], 2)


class ProbeVideoDurationTests(unittest.TestCase):
    def test_probe_exposes_video_duration(self):
        payload = {"streams": [
            {"codec_type": "video", "width": 1080, "height": 1920,
             "codec_name": "h264", "duration": "10.0"},
            {"codec_type": "audio", "codec_name": "aac",
             "duration": "30.0"}],
            "format": {"duration": "30.0", "size": "123"}}
        fake = subprocess.CompletedProcess([], 0,
                                           stdout=json.dumps(payload))
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools.subprocess, "run",
                                  return_value=fake) as run:
            info = ffmpeg_tools.probe("in.mp4")
        self.assertEqual(info["video_duration"], 10.0)
        self.assertEqual(info["audio_duration"], 30.0)
        self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
        # Segments are checked against the picture, not the audio track.
        with self.assertRaises(ValueError):
            cli._check_segments_inside(
                [Segment(0, 20)], cli._video_duration(info), "in.mp4")


class C0AndZeroDurationTests(unittest.TestCase):
    def test_c0_stripped_everywhere(self):
        dirty = [Word("oi\x01\x1b[31m", 0.0, 0.0), Word("tchau\x7f", 1.0, 1.5)]
        for content in (to_ass(dirty), to_srt(dirty),
                        motion.kinetic_typography_ass(dirty),
                        motion.lower_third_ass("Nome\x01", "Cargo\x1b")):
            self.assertNotIn("\x01", content)
            self.assertNotIn("\x1b", content)
            self.assertNotIn("\x7f", content)

    def test_zero_duration_event_gets_centisecond(self):
        ass = to_ass([Word("oi", 1.0, 1.0)])
        self.assertIn("0:00:01.00,0:00:01.01", ass)
        srt = to_srt([Word("oi", 1.0, 1.0)])
        self.assertIn("00:00:01,000 --> 00:00:01,001", srt)


class RetakesTests(unittest.TestCase):
    def test_forged_edl_rejected_and_effective_count(self):
        with self.assertRaises(ValueError):
            retakes.apply_retakes_to_edl(
                {"segments": [{"start": 5, "end": 1}]},
                {"removals": []})
        edl = {"source_duration": 20,
               "segments": [{"start": 0, "end": 10, "zoom": 1.0}]}
        report = {"removals": [
            {"remove_start": 2, "remove_end": 4},
            {"remove_start": 50, "remove_end": 55}]}  # outside the EDL
        cleaned = retakes.apply_retakes_to_edl(edl, report)
        self.assertEqual(cleaned["retakes_applied"], 1)
        self.assertEqual(cleaned["retakes_ignored"], 1)


class AtomicWriteTests(TmpCase):
    def test_reserved_windows_stems_rejected(self):
        for name in ("CON.txt", "nul.json", "COM1.md", "lpt9.ass"):
            with self.assertRaises(ValueError, msg=name):
                atomic_write_text("x", self.tmp / name)

    def test_long_name_and_mode_mask(self):
        target = self.tmp / ("a" * 240 + ".json")
        atomic_write_text("{}", target)
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")
        if os.name == "posix":
            target.chmod(0o4755)  # setuid must never propagate
            atomic_write_text("[]", target)
            self.assertEqual(target.stat().st_mode & 0o7777, 0o755)


class IrrelevantFlagTests(TmpCase):
    def test_voice_providers_rejects_output(self):
        code, _, err = run_main(["voice", "providers", "-o", "x.json"])
        self.assertEqual(code, 2)
        self.assertIn("--output", err)

    def test_mix_sfx_rejects_music_and_scenes_stats_rejects_limit(self):
        code, _, err = run_main(
            ["mix", "sfx", "--music", "m.mp3", "-o", "pop.wav"])
        self.assertEqual(code, 2)
        self.assertIn("--music", err)
        code, _, err = run_main(["scenes", "stats", "--limit", "5"])
        self.assertEqual(code, 2)
        self.assertIn("--limit", err)

    def test_relevant_flags_still_work(self):
        code, out, _ = run_main(["voice", "providers"])
        self.assertEqual(code, 0)
        code, _, _ = run_main(["scenes", "stats"])
        self.assertEqual(code, 0)


class PlanExistenceTests(TmpCase):
    def test_voice_plan_sample_exists_field_and_warning(self):
        plan = voice.provider_plan("xtts", sample="missing.wav", script="Oi.")
        self.assertFalse(plan["sample_exists"])
        self.assertTrue(plan["warnings"])
        sample = self.tmp / "v.wav"
        sample.write_bytes(b"x")
        plan = voice.provider_plan("xtts", sample=str(sample), script="Oi.")
        self.assertTrue(plan["sample_exists"])
        self.assertEqual(plan["warnings"], [])
        manifest = voice.consent_manifest(
            speaker="A", owner="A", purpose="x", sample="missing.wav")
        self.assertFalse(manifest["sample_exists"])
        self.assertTrue(manifest["warnings"])

    def test_3d_shotlist_model_hdri_exists(self):
        plan = three_d.shot_list("Oi", model_path="missing.glb",
                                 hdri_path="missing.exr")
        self.assertFalse(plan["model_exists"])
        self.assertFalse(plan["hdri_exists"])
        self.assertEqual(len(plan["warnings"]), 2)
        out = self.tmp / "shots.json"
        code, _, err = run_main(
            ["3d", "shotlist", "Oi", "--model", "missing.glb",
             "-o", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("warning", err)
        self.assertFalse(json.loads(out.read_text(encoding="utf-8"))
                         ["model_exists"])


class CollectionCapTests(unittest.TestCase):
    def test_words_cap(self):
        with self.assertRaises(ValueError):
            words_from_data([{"word": "x", "start": 0, "end": 1}] * 200_001)

    def test_cues_slots_scenes_caps(self):
        with self.assertRaises(ValueError):
            audio_mix.build_mix_command(
                "v.mp4", "o.mp4",
                cues=[{"kind": "pop", "at": 0}] * 513)
        with self.assertRaises(ValueError):
            broll.build_broll_command(
                "base.mp4",
                {"slots": [{"start": 0, "end": 1, "asset": "a.mp4"}] * 513},
                "o.mp4")
        with self.assertRaises(ValueError):
            audio_mix.cue_sheet_from_studio(
                {"scenes": [{"index": i, "start": 0, "sfx": "pop"}
                            for i in range(10_001)]})

    def test_detections_cap(self):
        dets = [{"t": 0, "x": 0, "y": 0, "w": 1, "h": 1}] * 200_001
        with self.assertRaises(ValueError):
            tracking.smooth_path(dets)


class LowApiTests(unittest.TestCase):
    def test_match_assets_negative_limit(self):
        with self.assertRaises(ValueError):
            broll.match_assets("cidade", [], limit=-1)
        with self.assertRaises(ValueError):
            broll.match_assets("cidade", [], limit=True)

    def test_crop_path_empty_order_and_bounds(self):
        with self.assertRaises(ValueError):
            tracking.crop_path([], source_width=100, source_height=100)
        path = tracking.crop_path(
            [{"t": 2, "x": 10, "y": 10, "w": 50, "h": 50},
             {"t": 1, "x": 20, "y": 10, "w": 50, "h": 50}],
            source_width=1920, source_height=1080)
        self.assertEqual([k["t"] for k in path["keyframes"]], [1.0, 2.0])
        with self.assertRaises(ValueError):
            tracking.callout_anchor(
                {"t": 0, "x": 0, "y": 0, "w": 10, "h": 10},
                source_width=10 ** 9, source_height=100)

    def test_word_bool_rejected(self):
        with self.assertRaises(ValueError):
            Word("x", True, 2.0)
        with self.assertRaises(ValueError):
            Segment(0, 1, zoom=True)

    def test_forged_dict_injection(self):
        with self.assertRaises(ValueError):
            tracking.crop_expression(
                {"keyframes": [{"t": 0, "x": "0,drawtext=text=pwn",
                                "y": 0, "w": 100, "h": 100}],
                 "crop": {"width": 100, "height": 100}})
        with self.assertRaises(ValueError):
            qa.export_fcpxml(
                {"segments": [{"start": 0, "end": 1}]},
                width='1080"/><script>')
        with self.assertRaises(ValueError):
            cinema.ffmpeg_filtergraph({"scenes": [
                {"palette": ["red;drawtext=x", "#ffffff", "#000000"],
                 "duration": 3, "title": "x"}]})
        html = three_d.three_scene_html('x</script><script>alert(1)')
        self.assertNotIn("</script><script>alert", html)

    def test_ecosystem_mode_and_copies(self):
        with self.assertRaises(ValueError):
            ecosystem.catalog(mode="1")
        with self.assertRaises(ValueError):
            ecosystem.catalog(mode=True)
        rows = ecosystem.catalog(1)
        rows[0]["modes"].append(99)
        self.assertNotIn(99, ecosystem.catalog(1)[0]["modes"])
        style = styles.get_style("tribunal")
        style["grade"] = "mutated"
        self.assertNotEqual(styles.get_style("tribunal")["grade"], "mutated")

    def test_qa_ready_without_analysis_is_review_with_warning(self):
        report = qa.self_check(
            edl={"segments": [{"start": 0, "end": 5}],
                 "source_duration": 6})
        self.assertEqual(report["verdict"], "review")
        self.assertTrue(any("analysis" in w for w in report["warnings"]))


class AnalyzeAndSeoCliTests(TmpCase):
    def test_analyze_output_writes_json(self):
        out = self.tmp / "analysis.json"
        code, _, _ = run_main(
            ["analyze", str(self.transcript), "-o", str(out)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["words"],
                         len(WORDS))

    def test_seo_edl_remaps_chapters_to_edited_timeline(self):
        edl = self.tmp / "edl.json"
        edl.write_text(json.dumps({"segments": [
            {"start": 0, "end": 2}, {"start": 29, "end": 32}]}),
            encoding="utf-8")
        out = self.tmp / "seo.json"
        code, _, _ = run_main(
            ["seo", str(self.transcript), "--edl", str(edl),
             "-o", str(out)])
        self.assertEqual(code, 0)
        pack = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(pack["timeline"], "edited (EDL)")
        for chapter in pack["chapters"]:
            self.assertLess(chapter["at"], 10)  # not source-time 30s


class CinemaFontTests(unittest.TestCase):
    def test_fontfile_discovery_when_system_font_exists(self):
        fontfile = cinema._drawtext_fontfile()
        if fontfile:
            self.assertTrue(fontfile.startswith("fontfile='"))
            self.assertTrue(fontfile.endswith("':"))
            plan = cinema.build_plan("Oi", ["morph-blob-hero"], 1.0)
            self.assertIn("fontfile=", cinema.ffmpeg_filtergraph(plan))

    def test_drawtext_escapes_filter_specials(self):
        escaped = cinema._escape_drawtext("a:b;c,d[e]f%g\x01")
        for raw in (":", ";", ",", "[", "]", "%"):
            self.assertIn("\\" + raw, escaped)
        self.assertNotIn("\x01", escaped)


if __name__ == "__main__":
    unittest.main()
