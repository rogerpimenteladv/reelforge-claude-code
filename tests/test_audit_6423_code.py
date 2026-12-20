"""Trava da frente CÓDIGO da auditoria v6.4.22 -> 6.4.23.

Cada classe cobre um achado reproduzido pela auditoria: tracking com
áudio, doctor falso-sucesso, retakes quadrático, grafo >32k no Windows,
caminhos UNC sem validação, flags ignoradas, EDL de outro vídeo, JSON
forjado, player HTML e os menores (fit+zoom, MCP, nomes reservados,
FCPXML, voice join, SFX corrompido, probe forjado, tipos da API).
"""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from reelforge import (audio_mix, broll, cinema, cli, ffmpeg_tools, mcp_server,
                       motion, qa, three_d, tracking, voice)
from reelforge.core import Segment, Word, load_words, words_from_data
from reelforge.retakes import detect_retakes


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def write_transcript(path, words=("ola", "mundo", "de", "novo")):
    path.write_text(json.dumps({"words": [
        {"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4}
        for i, w in enumerate(words)]}), encoding="utf-8")
    return path


def _popen_from_run(fake):
    """Adapt a subprocess.run-style fake to doctor's capped Popen."""
    import io as _io
    def popen(cmd, **kw):
        done = fake(cmd)
        proc = mock.Mock()
        proc.stdout = _io.BytesIO((done.stdout or "").encode("utf-8"))
        proc.stderr = _io.BytesIO((done.stderr or "").encode("utf-8"))
        proc.wait = lambda timeout=None: done.returncode
        proc.kill = lambda: None
        return proc
    return popen


class TrackingRenderTests(unittest.TestCase):
    def _path(self):
        return tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=640, source_height=480)

    def test_audio_render_keeps_filter_complex_token(self):
        cmd = tracking.build_tracked_render_command("in.mp4", "out.mp4",
                                                    self._path())
        self.assertIn("-filter_complex", cmd)
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("[vout]", graph)
        self.assertIn("[aout]", graph)
        self.assertIn("loudnorm", graph)
        self.assertEqual(cmd.count(graph), 1)
        self.assertIn("[aout]", cmd)  # -map target

    def test_silent_render_has_no_audio_map(self):
        cmd = tracking.build_tracked_render_command(
            "in.mp4", "out.mp4", self._path(), has_audio=False)
        self.assertIn("-filter_complex", cmd)
        self.assertNotIn("[aout]", cmd)


class DoctorTests(unittest.TestCase):
    def _doctor(self, fake_run):
        def which(name):
            return f"/fake/{name}" if name in {"ffmpeg", "ffprobe"} else None
        # platform.platform() on macOS shells out (sw_vers) through
        # subprocess.run; stub it so the fake run only sees ffmpeg.
        with mock.patch.object(cli.shutil, "which", side_effect=which), \
                mock.patch.object(cli.platform, "platform",
                                  return_value="TestOS"), \
                mock.patch.object(cli.subprocess, "Popen", side_effect=_popen_from_run(fake_run)):
            code, out, _ = run_main(["doctor"])
        return code, json.loads(out)

    def test_version_failure_is_not_success(self):
        def fake(cmd, **kw):
            rc = 1 if "ffmpeg" in cmd[0] else 0
            return subprocess.CompletedProcess(cmd, rc, stdout="v\n", stderr="")
        code, checks = self._doctor(fake)
        self.assertEqual(code, 1)
        self.assertTrue(any("ffmpeg" in m for m in checks["missing"]))

    def test_missing_capabilities_reported(self):
        def fake(cmd, **kw):
            if "-version" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="v1\n", stderr="")
            if "-encoders" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout=" V..... libvpx\n", stderr="")
            if "-filters" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=" ... loudnorm A->A x\n", stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="--enable-gpl\n", stderr="")
        code, checks = self._doctor(fake)
        self.assertEqual(code, 1)
        for name in ("libx264", "libass", "gradients", "sidechaincompress"):
            self.assertIn(name, checks["missing"])
        self.assertNotIn("loudnorm", checks["missing"])
        self.assertTrue(checks["capabilities"]["loudnorm"])


class RetakesPerformanceTests(unittest.TestCase):
    def _words(self, phrases):
        words, t = [], 0.0
        for text in phrases:
            for token in text.split():
                words.append(Word(token, t, t + 0.3))
                t += 0.35
            t += 0.4
        return words

    def test_fast_and_still_detects(self):
        phrases = [f"assunto{i} detalhe{i} exemplo{i} contexto{i} fim{i}."
                   for i in range(300)]
        phrases.insert(4, phrases[2])  # retake real, perto do original
        start = time.time()
        report = detect_retakes(self._words(phrases), window_seconds=3600)
        elapsed = time.time() - start
        self.assertLess(elapsed, 5.0, f"detect_retakes levou {elapsed:.1f}s")
        self.assertGreaterEqual(report["retakes_found"], 1)
        self.assertTrue(any("assunto2" in r["removed_text"]
                            for r in report["removals"]))


class FilterScriptTests(unittest.TestCase):
    def test_long_render_graph_uses_script(self):
        segments = [Segment(i * 2.0, i * 2.0 + 1.0) for i in range(500)]
        cmd = ffmpeg_tools.build_render_command(
            "in.mp4", "out.mp4", segments=segments)
        self.assertIn("-filter_complex_script", cmd)
        self.assertNotIn("-filter_complex", cmd)
        self.assertLess(len(" ".join(cmd)), 32767)
        script = Path(cmd[cmd.index("-filter_complex_script") + 1])
        # Dry-run/builder só nomeia um placeholder aleatório; a execução
        # materializa via mkstemp (O_EXCL, sem seguir symlink plantado),
        # reescreve o argumento e apaga o arquivo depois do render.
        self.assertFalse(script.exists())
        cmd2 = ffmpeg_tools.build_render_command(
            "in.mp4", "out.mp4", segments=segments)
        script2 = Path(cmd2[cmd2.index("-filter_complex_script") + 1])
        self.assertNotEqual(script, script2)  # nome imprevisível
        # CI unit jobs have no FFmpeg: stub the PATH check too, the
        # point is script materialization, not a real render.
        seen = {}
        def fake_run(command, **kwargs):
            real = Path(command[command.index("-filter_complex_script") + 1])
            seen["path"] = real
            seen["graph"] = real.read_text(encoding="utf-8")
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffmpeg"), \
                mock.patch.object(ffmpeg_tools.subprocess, "run",
                                  side_effect=fake_run) as run:
            ffmpeg_tools.run_render(cmd)
        run.assert_called_once()
        self.assertIn("concat=n=500", seen["graph"])
        self.assertFalse(seen["path"].exists())  # apagado após o render

    def test_long_broll_and_mix_graphs_use_script(self):
        plan = {"slots": [{"asset": f"b{i}.mp4", "start": i * 3.0,
                           "end": i * 3.0 + 2.0, "mode": "pip"}
                          for i in range(60)]}  # v6.4.32: Windows cmdline cap
        cmd = broll.build_broll_command("base.mp4", plan, "out.mp4")
        self.assertIn("-filter_complex_script", cmd)
        cues = [{"kind": "whoosh", "at": i * 1.0} for i in range(60)]  # v6.4.32: Windows cmdline cap
        cmd = audio_mix.build_mix_command("v.mp4", "out.mp4", cues=cues,
                                          duration=500)
        self.assertIn("-filter_complex_script", cmd)


class PathValidationTests(unittest.TestCase):
    def test_captions_overlay_unc_rejected(self):
        with self.assertRaises(ValueError):
            ffmpeg_tools.build_filter_graph(captions="//server/share/c.ass")
        with self.assertRaises(ValueError):
            ffmpeg_tools.build_filter_graph(overlay_ass=["https://x/o.ass"])

    def test_detections_unc_and_size_cap(self):
        with self.assertRaises(ValueError):
            tracking.load_detections("//server/share/d.json")
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "d.json"
            with open(big, "wb") as handle:
                handle.truncate(65 * 1024 * 1024)
            with self.assertRaises(ValueError):
                tracking.load_detections(big)

    def test_broll_folder_unc_and_sidecar_cap(self):
        with self.assertRaises(ValueError):
            broll.scan_catalog("//server/share/broll")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            sidecar = root / "clip.mp4.json"
            with open(sidecar, "wb") as handle:
                handle.truncate(2 * 1024 * 1024)
            catalog = broll.scan_catalog(root)
            self.assertIn("sidecar_error", catalog[0])

    def test_voice_script_unc_rejected(self):
        code, _, err = run_main(
            ["voice", "plan", "--sample", "v.wav",
             "--script", "//server/share/script.txt"])
        self.assertEqual(code, 2)
        self.assertIn("network/UNC", err)

    def test_init_validates_before_creating(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "folder." / "proj"
            code, _, _ = run_main(["init", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse((Path(tmp) / "folder.").exists())
            code, _, _ = run_main(["init", "//server/share/proj"])
            self.assertEqual(code, 2)
            code, _, _ = run_main(["init", str(Path(tmp) / "CON")])
            self.assertEqual(code, 2)
            self.assertFalse((Path(tmp) / "CON").exists())

    def test_batch_directories_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run_main(["batch", "//server/in", str(Path(tmp) / "o")])
            self.assertEqual(code, 2)
            self.assertFalse((Path(tmp) / "o").exists())
            src = Path(tmp) / "in"
            src.mkdir()
            (src / "a.mp4").write_bytes(b"x")
            code, _, _ = run_main(["batch", str(src), str(Path(tmp) / "out.")])
            self.assertEqual(code, 2)
            self.assertFalse((Path(tmp) / "out.").exists())


class IgnoredFlagTests(unittest.TestCase):
    def test_captions_srt_rejects_ass_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = write_transcript(Path(tmp) / "transcript.json")
            for extra in (["--style", "bold-yellow"], ["--font", "Verdana"],
                          ["--no-highlight"], ["--preset", "square"]):
                code, _, err = run_main(
                    ["captions", str(transcript), "--format", "srt", *extra])
                self.assertEqual(code, 2, extra)
                self.assertIn("silently", err)
            code, out, _ = run_main(
                ["captions", str(transcript), "--format", "srt"])
            self.assertEqual(code, 0)
            self.assertIn("-->", out)

    def test_scenes_list_rejects_argument(self):
        code, _, _ = run_main(["scenes", "list", "qualquer"])
        self.assertEqual(code, 2)

    def test_prompts_unknown_category(self):
        code, _, err = run_main(["prompts", "list", "categoria-inexistente"])
        self.assertEqual(code, 2)
        self.assertIn("unknown prompt category", err)

    def test_tracking_dimensions_must_match_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            detections = Path(tmp) / "d.json"
            detections.write_text(json.dumps(
                [{"t": 0, "x": 1, "y": 1, "w": 10, "h": 10}]), encoding="utf-8")
            info = {"width": 640, "height": 480, "has_audio": True}
            with mock.patch.object(cli, "probe", return_value=info):
                code, _, err = run_main(
                    ["tracking", "plan", "--detections", str(detections),
                     "--source", "in.mp4", "--width", "999"])
                self.assertEqual(code, 2)
                self.assertIn("does not match", err)
                code, _, _ = run_main(
                    ["tracking", "plan", "--detections", str(detections),
                     "--source", "in.mp4", "--width", "640",
                     "--height", "480"])
                self.assertEqual(code, 0)


class EdlSourceTests(unittest.TestCase):
    EDL = {"source": "input/videoB.mp4", "source_duration": 10,
           "segments": [{"start": 0, "end": 2}]}

    def _edl_file(self, tmp):
        path = Path(tmp) / "edl.json"
        path.write_text(json.dumps(self.EDL), encoding="utf-8")
        return path

    def test_render_and_approval_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            edl = self._edl_file(tmp)
            info = {"has_video": True, "width": 640, "height": 480,
                    "has_audio": True, "video_duration": 10, "duration": 10}
            with mock.patch.object(cli, "probe", return_value=info):
                code, _, err = run_main(
                    ["render", "videoA.mp4", str(Path(tmp) / "o.mp4"),
                     "--edl", str(edl), "--dry-run"])
                self.assertEqual(code, 2)
                self.assertIn("videoB.mp4", err)
            code, _, _ = run_main(
                ["approval", "--source", "videoA.mp4", "--edl", str(edl),
                 "-o", str(Path(tmp) / "a.html")])
            self.assertEqual(code, 2)

    def test_transcript_commands_mismatch_and_generic_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            edl = self._edl_file(tmp)
            named = write_transcript(Path(tmp) / "videoA.json")
            for argv in (["captions", str(named), "--edl", str(edl)],
                         ["kinetic", str(named), "--edl", str(edl)],
                         ["studio", str(named), "--edl", str(edl)],
                         ["seo", str(named), "--edl", str(edl)],
                         ["retakes", str(named), "--edl", str(edl)]):
                code, _, err = run_main(argv)
                self.assertEqual(code, 2, argv)
                self.assertIn("does not match", err)
            generic = write_transcript(Path(tmp) / "transcript.json")
            code, _, _ = run_main(["captions", str(generic), "--edl", str(edl)])
            self.assertEqual(code, 0)


class ForgedJsonTests(unittest.TestCase):
    DEEP = '{"a":' * 20000 + "1" + "}" * 20000

    def test_recursion_becomes_value_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deep.json"
            path.write_text(self.DEEP, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_words(path)
            with self.assertRaises(ValueError):
                tracking.load_detections(path)
            root = Path(tmp) / "broll"
            root.mkdir()
            (root / "clip.mp4").write_bytes(b"x")
            (root / "clip.mp4.json").write_text(self.DEEP, encoding="utf-8")
            self.assertIn("sidecar_error", broll.scan_catalog(root)[0])

    def test_word_cap_is_cumulative_during_expansion(self):
        segment = {"start": 0, "end": 100, "text": "palavra " * 150_000}
        with self.assertRaises(ValueError):
            words_from_data({"segments": [segment, dict(segment)]})


class PlayerHtmlTests(unittest.TestCase):
    def test_comment_script_title_escaped(self):
        plan = cinema.build_plan("<!--<script>alert(1)",
                                 ["morph-blob-hero"], 1.0)
        page = cinema.html_player(plan)
        self.assertNotIn("<!--<script>", page)
        self.assertIn("\\u003c", page)
        page = three_d.three_scene_html("<!--<script>", "x")
        self.assertNotIn("<!--<script>", page)

    def test_scenes_must_be_list_and_accent_hex(self):
        with self.assertRaises(ValueError):
            cinema.html_player({"title": "x", "duration": 1, "scenes": "nope"})
        with self.assertRaises(ValueError):
            three_d.three_scene_html("x", accent="#12345")
        self.assertIn("#abc", three_d.three_scene_html("x", accent="#abc"))
        self.assertIn("#a1b2c3", three_d.three_scene_html("x", accent="#a1b2c3"))


class MinorTests(unittest.TestCase):
    def test_fit_with_zoom_not_silently_cover(self):
        seg = [Segment(0, 2, zoom=1.5)]
        graph = ffmpeg_tools.build_filter_graph(fit="contain", segments=seg)
        self.assertIn("pad=1080:1920", graph)
        graph = ffmpeg_tools.build_filter_graph(fit="blur", segments=seg)
        self.assertIn("boxblur", graph)

    def test_mcp_mode_falsy_is_type_error(self):
        for mode in (False, " ", [], 0.0, "1"):
            with self.assertRaises(ValueError):
                mcp_server.call_tool("reelforge_ecosystem", {"mode": mode})
        self.assertIn("catalog", mcp_server.call_tool("reelforge_ecosystem", {}))

    def test_reserved_media_output_names(self):
        for name in ("CON.mp4", "nul.mov", "COM1.mp4", "folder./out.mp4"):
            with self.assertRaises(ValueError, msg=name):
                ffmpeg_tools.build_render_command("in.mp4", name)

    def test_cinema_title_cap(self):
        with self.assertRaises(ValueError):
            cinema.build_plan("x" * 201, ["morph-blob-hero"], 1.0)
        code, _, _ = run_main(["cinema", "plan", "--title", "x" * 201])
        self.assertEqual(code, 2)

    def test_fcpxml_validation(self):
        base = {"source": "take.mp4", "source_duration": 10,
                "segments": [{"start": 0, "end": 5}]}
        self.assertIn("<fcpxml", qa.export_fcpxml(base))
        for bad in ({**base, "source_duration": 3},
                    {**base, "source": ""},
                    {**base, "source": "https://evil/take.mp4"},
                    {**base, "source": "//server/take.mp4"}):
            with self.assertRaises(ValueError, msg=str(bad)):
                qa.export_fcpxml(bad)

    def test_voice_join_cannot_overwrite_chunk(self):
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample="v.wav", script="Oi.",
                                output="work/voice-000.wav")
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample="v.wav", script="Oi.",
                                output="./work/voice-000.wav")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg ausente")
    def test_mix_regenerates_empty_sfx(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "base.mp4"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-y", "-f", "lavfi",
                 "-i", "testsrc=size=320x568:rate=10:duration=1",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                 "-c:v", "libx264", "-c:a", "aac", "-shortest", str(video)],
                check=True, capture_output=True)
            studio = root / "studio.json"
            studio.write_text(json.dumps({"scenes": [
                {"index": 0, "start": 0, "sfx": "whoosh"}]}), encoding="utf-8")
            sfx_dir = root / "sfx"
            sfx_dir.mkdir()
            (sfx_dir / "whoosh.wav").write_bytes(b"")  # vazio/corrompido
            out = root / "final.mp4"
            code, _, err = run_main(
                ["mix", "render", "--video", str(video),
                 "--studio", str(studio), "--sfx-dir", str(sfx_dir),
                 "-o", str(out)])
            self.assertEqual(code, 0, err)
            self.assertGreater((sfx_dir / "whoosh.wav").stat().st_size, 0)
            self.assertTrue(out.is_file())

    def test_probe_forged_ffprobe(self):
        payload = json.dumps({
            "streams": [{"codec_type": "video", "width": "640",
                         "height": "wide", "codec_name": 7,
                         "disposition": "attached", "duration": "2.5"},
                        {"codec_type": "audio", "codec_name": "aac"}],
            "format": {"duration": "3", "size": "123"}})
        fake = subprocess.CompletedProcess([], 0, stdout=payload, stderr="")
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  return_value=fake.stdout):
            info = ffmpeg_tools.probe("in.mp4")
        self.assertEqual(info["width"], 640)
        self.assertIsNone(info["height"])
        self.assertIsNone(info["video_codec"])
        self.assertTrue(info["has_video"])

    def test_public_api_types(self):
        dets = [{"t": 0, "x": 1, "y": 1, "w": 10, "h": 10}]
        cases = [
            lambda: motion.lower_third_ass(123),
            lambda: motion.lower_third_ass("x", 123),
            lambda: motion.callout_ass(123),
            lambda: motion.callout_ass("x", x=True),
            lambda: motion.counter_ass("x", True),
            lambda: motion.counter_ass(123, 10),
            lambda: motion.bar_chart_ass(123, [("a", 1)]),
            lambda: motion.bar_chart_ass("x", "nope"),
            lambda: tracking.smooth_path(dets, alpha=True),
            lambda: tracking.smooth_path(dets, alpha="0.5"),
            lambda: tracking.crop_path(dets, source_width=640,
                                       source_height=480, headroom=True),
            lambda: broll.plan_broll([Word("oi", 0, 1)], [],
                                     every_seconds=True),
            lambda: broll.plan_broll([Word("oi", 0, 1)], [],
                                     slot_duration="2"),
            lambda: voice.consent_manifest(speaker=123, owner="o",
                                           purpose="p", sample="v.wav"),
        ]
        for case in cases:
            with self.assertRaises(ValueError):
                case()


if __name__ == "__main__":
    unittest.main()
