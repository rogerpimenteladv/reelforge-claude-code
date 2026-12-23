"""Guards for the audit-loop code fixes (inverted-index retakes,
b-roll posting/token caps, tracking frame caps, render timeout,
batch name folding, CLI stream/handler guards, consent/prompt/core
validation, duration caps, CMX/3D/MCP hardening)."""

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import types
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (broll, cinema, cli, ffmpeg_tools, mcp_server, qa,
                       retakes, three_d, tracking, voice)
from reelforge.core import Word, words_from_data
from reelforge.prompts import get_prompt, list_prompts, search_prompts

REPO = Path(__file__).resolve().parents[1]


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def phrase_words(phrases):
    words, t = [], 0.0
    for text in phrases:
        for token in text.split():
            words.append(Word(token, t, t + 0.3))
            t += 0.35
        t += 0.4
    return words


class RetakesIndexTests(unittest.TestCase):
    def test_exact_repeat_found_not_truncated(self):
        report = retakes.detect_retakes(phrase_words([
            "o banco cobrou taxa indevida hoje.",
            "outro assunto completamente diferente aqui.",
            "o banco cobrou taxa indevida hoje.",
        ]))
        self.assertEqual(report["retakes_found"], 1)
        self.assertFalse(report["search_truncated"])

    def test_misheard_variant_found_via_token_prefix(self):
        report = retakes.detect_retakes(phrase_words([
            "banco cobrou taxa indevida hoje cedo.",
            "bancoo cobrouu taxaa indevidaa hojee cedoo.",
        ]))
        self.assertEqual(report["retakes_found"], 1)

    def test_common_token_posting_cap_flags_truncation(self):
        phrases = [f"comum palavra{i} outra{i} fim{i}."
                   for i in range(600)]
        report = retakes.detect_retakes(
            phrase_words(phrases), window_seconds=3600)
        self.assertTrue(report["search_truncated"])
        self.assertIn("search_truncated", report["note"])


class BrollCapTests(unittest.TestCase):
    def _asset(self, path="a.mp4", tokens=("cidade",)):
        return {"path": path, "license": "CC0", "tokens": list(tokens)}

    def test_token_count_length_and_type_validated(self):
        for tokens in (["x"] * (broll.MAX_TOKENS_PER_ASSET + 1),
                       ["x" * (broll.MAX_TOKEN_CHARS + 1)],
                       [123]):
            with self.assertRaises(ValueError):
                broll.match_assets("cidade", [self._asset(tokens=tokens)])

    def test_match_assets_catalog_cap_counts_generators(self):
        catalog = (self._asset(f"a{i}.mp4") for i in range(10))
        with mock.patch.object(broll, "MAX_CATALOG_ASSETS", 3):
            with self.assertRaises(ValueError):
                broll.match_assets("cidade", catalog)

    def test_match_assets_text_cap(self):
        with self.assertRaises(ValueError):
            broll.match_assets("cidade " * 20000, [])

    def test_plan_posting_prune_keeps_path_preferred(self):
        catalog = [self._asset(f"{name}.mp4")
                   for name in ("e", "d", "c", "b", "a")]
        with mock.patch.object(broll, "MAX_POSTING", 2):
            plan = broll.plan_broll(
                [Word("gancho", 0.0, 0.5), Word("cidade", 4.0, 4.6)], catalog)
        self.assertEqual(plan["slots"][0]["asset"], "a.mp4")
        self.assertEqual(plan["slots"][0]["alternatives"], ["b.mp4"])


class TrackingCapTests(unittest.TestCase):
    def _detect(self, tmp, probe_info, frame=None):
        source = Path(tmp) / "v.mp4"
        source.write_bytes(b"x")
        fake_cv2 = types.SimpleNamespace(
            data=types.SimpleNamespace(haarcascades="/fake/"),
            CascadeClassifier=lambda path: types.SimpleNamespace(
                empty=lambda: False,
                detectMultiScale=lambda *a, **k: []),
            VideoCapture=lambda path: types.SimpleNamespace(
                isOpened=lambda: True, release=lambda: None,
                get=lambda prop: 30.0,
                read=lambda: (True, frame)),
            CAP_PROP_FPS=5, COLOR_BGR2GRAY=6, COLOR_BGRA2GRAY=10,
            cvtColor=lambda frame, code: frame)
        with mock.patch.dict(sys.modules, {"cv2": fake_cv2}), \
                mock.patch.object(ffmpeg_tools, "probe",
                                  return_value=probe_info):
            return tracking.detect_faces_opencv(source)

    def test_probe_dimensions_over_cap_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self._detect(tmp, {"format_name": "mov,mp4",
                                   "width": tracking.MAX_FRAME_DIM + 1,
                                   "height": 1080})

    def test_frame_shape_checked_before_cvtcolor(self):
        frame = types.SimpleNamespace(
            shape=(tracking.MAX_FRAME_DIM + 1, 10, 3))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self._detect(tmp, {"format_name": "mov,mp4",
                                   "width": 1920, "height": 1080},
                             frame=frame)


class RenderTimeoutTests(unittest.TestCase):
    def test_run_render_default_and_explicit_timeout(self):
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffmpeg"), \
                mock.patch.object(ffmpeg_tools.subprocess, "run") as run:
            ffmpeg_tools.run_render(["ffmpeg", "-y", "a.mp4", "b.mp4"])
            self.assertEqual(
                run.call_args.kwargs["timeout"],
                ffmpeg_tools.DEFAULT_RENDER_TIMEOUT)
            ffmpeg_tools.run_render(["ffmpeg", "-y", "a.mp4", "b.mp4"],
                                    timeout=12.5)
            self.assertEqual(run.call_args.kwargs["timeout"], 12.5)
            ffmpeg_tools.run_render(["ffmpeg", "-y", "a.mp4", "b.mp4"],
                                    timeout=None)
            self.assertIsNone(run.call_args.kwargs["timeout"])

    def test_run_render_timeout_validated_and_propagates(self):
        for bad in (0, -1, float("nan"), True, 10 ** 9):
            with self.assertRaises(ValueError):
                ffmpeg_tools.run_render(["ffmpeg", "b.mp4"], timeout=bad)
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffmpeg"), \
                mock.patch.object(
                    ffmpeg_tools.subprocess, "run",
                    side_effect=subprocess.TimeoutExpired("ffmpeg", 5)):
            with self.assertRaises(subprocess.TimeoutExpired):
                ffmpeg_tools.run_render(["ffmpeg", "b.mp4"], timeout=5)

    def test_run_media_forwards_timeout(self):
        @contextlib.contextmanager
        def fake_atomic(target, verify=None):
            yield Path(str(target) + ".tmp")

        with mock.patch.object(cli, "atomic_media_output", fake_atomic), \
                mock.patch.object(cli, "run_render") as run:
            cli._run_media(["ffmpeg", "-y", "out.mp4"], "out.mp4",
                           timeout=7)
        self.assertEqual(run.call_args.kwargs["timeout"], 7)

    def test_cli_render_timeout_flag_and_validation(self):
        args = cli.build_parser().parse_args(
            ["render", "a.mp4", "b.mp4", "--render-timeout", "60"])
        self.assertEqual(args.render_timeout, 60.0)
        code, _out, err = run_main(
            ["render", "a.mp4", "b.mp4", "--render-timeout", "-5",
             "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("--render-timeout", err)
        # Meaningless on a non-render action: rejected, not ignored.
        code, _out, err = run_main(
            ["broll", "scan", "--render-timeout", "60"])
        self.assertEqual(code, 2)
        self.assertIn("--render-timeout", err)


class BatchFoldTests(unittest.TestCase):
    def test_fold_name_nfc_casefold(self):
        nfc = unicodedata.normalize("NFC", "Vídeo-final.mp4")
        nfd = unicodedata.normalize("NFD", "Vídeo-final.mp4")
        self.assertEqual(cli._fold_name(nfc), cli._fold_name(nfd))
        self.assertEqual(cli._fold_name("STRASSE.mp4"),
                         cli._fold_name("straße.mp4"))


class CliStreamAndHandlerTests(unittest.TestCase):
    def test_reconfigure_uses_errors_replace(self):
        seen = []

        class FakeStream(io.StringIO):
            def reconfigure(self, **kwargs):
                seen.append(kwargs)

        fake_parser = types.SimpleNamespace(parse_args=lambda argv:
            types.SimpleNamespace(command="doctor", func=lambda a: 0))
        with mock.patch.object(cli, "build_parser",
                               return_value=fake_parser), \
                mock.patch.object(sys, "stdin", FakeStream()), \
                mock.patch.object(sys, "stdout", FakeStream()), \
                mock.patch.object(sys, "stderr", FakeStream()):
            self.assertEqual(cli.main([]), 0)
        self.assertEqual(len(seen), 3)
        self.assertTrue(all(kw == {"encoding": "utf-8",
                                    "errors": "replace"}
                            for kw in seen))

    def test_called_process_error_empty_stderr(self):
        def boom(args):
            raise subprocess.CalledProcessError(1, "ffmpeg", stderr="\n")

        fake_parser = types.SimpleNamespace(parse_args=lambda argv:
            types.SimpleNamespace(command="render", func=boom))
        with mock.patch.object(cli, "build_parser",
                               return_value=fake_parser):
            code, _out, err = run_main([])
        self.assertEqual(code, 2)
        self.assertIn("command failed", err)


class FfmpegWhichTests(unittest.TestCase):
    def test_cinema_and_approval_resolve_ffmpeg(self):
        plan = cinema.build_plan("Oi", ["morph-blob-hero"], 1.0)
        command = cinema.render_command(plan, "o.mp4")
        self.assertEqual(command[0], shutil.which("ffmpeg") or "ffmpeg")
        cli_source = (REPO / "src" / "reelforge" / "cli.py").read_text(
            encoding="utf-8")
        # 6.4.53: safe_tool refuses a planted cwd ffmpeg in
        # dry-run commands (which-or-name printed ./ffmpeg).
        self.assertIn('safe_tool("ffmpeg")', cli_source)
        self.assertNotIn('shutil.which("ffmpeg")', cli_source)


class VoiceGuardTests(unittest.TestCase):
    def test_dump_plan_validates_before_creating_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "new" / "deep" / "plan.json"
            with self.assertRaises(ValueError):
                voice.dump_plan({"x": float("nan")}, target)
            self.assertFalse((Path(tmp) / "new").exists())
            voice.dump_plan({"ok": True}, target)
            self.assertTrue(target.is_file())

    def test_consent_commercial_bool_caps_and_strip_c0(self):
        base = dict(speaker="Roger", owner="Roger", purpose="reels",
                    sample="voz.wav")
        with self.assertRaises(ValueError):
            voice.consent_manifest(**base, commercial="false")
        with self.assertRaises(ValueError):
            voice.consent_manifest(**{**base, "purpose": "x" * 1001})
        manifest = voice.consent_manifest(
            **{**base, "speaker": "Ro\x1b[31mger\nSilva"})
        self.assertNotIn("\x1b", manifest["speaker"])
        self.assertNotIn("\n", manifest["speaker"])


class PromptCopyTests(unittest.TestCase):
    def test_returned_prompts_are_copies(self):
        listed = list_prompts()
        original = listed[0]["title"]
        listed[0]["title"] = "MUTATED"
        self.assertEqual(list_prompts()[0]["title"], original)
        got = get_prompt(listed[0]["id"])
        got["title"] = "MUTATED"
        self.assertEqual(get_prompt(listed[0]["id"])["title"], original)
        found = search_prompts(original.split()[0])
        if found:
            found[0]["title"] = "MUTATED"
            self.assertNotEqual(
                get_prompt(found[0]["id"])["title"], "MUTATED")


class CoreSegmentTests(unittest.TestCase):
    def test_non_dict_segment_named(self):
        with self.assertRaisesRegex(ValueError, "segment #1"):
            words_from_data({"segments": [
                {"start": 0, "end": 1, "text": "olá mundo"}, "oops"]})

    def test_segment_end_not_after_start_named(self):
        with self.assertRaisesRegex(ValueError, "segment #0"):
            words_from_data({"segments": [
                {"start": 2, "end": 2, "text": "olá mundo"}]})
        with self.assertRaises(ValueError):
            words_from_data({"segments": [
                {"start": 3, "end": 1,
                 "words": [{"word": "olá", "start": 3, "end": 3.5}]}]})


class DurationCapTests(unittest.TestCase):
    def test_motion_chart_hold_named(self):
        code, _out, err = run_main(
            ["motion", "chart", "Título", "--items", "a:1",
             "--duration", "3599"])
        self.assertEqual(code, 2)
        self.assertIn("3598", err)
        self.assertIn("2s hold", err)

    def test_title_and_3d_duration_named(self):
        code, _out, err = run_main(
            ["title", "Oi", "--duration", "4000"])
        self.assertEqual(code, 2)
        self.assertIn("title", err)
        code, _out, err = run_main(
            ["3d", "blender", "Oi", "--duration", "40000"])
        self.assertEqual(code, 2)
        self.assertIn("blender", err)
        code, _out, err = run_main(
            ["3d", "three", "Oi", "--duration", "4000"])
        self.assertEqual(code, 2)
        self.assertIn("3d three", err)


class CmxAndThreeDTests(unittest.TestCase):
    def test_cmx_title_strips_c0(self):
        edl = {"segments": [{"index": 0, "start": 0.0, "end": 1.0}],
               "source": "a.mp4"}
        text = qa.export_cmx3600(edl, title="T\x1b[31m\x00\r\nFCM: DROP")
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\x00", text)
        self.assertEqual(
            sum(1 for line in text.splitlines()
                if line.startswith("FCM:")), 1)

    def test_three_d_none_is_empty_string(self):
        script = three_d.blender_script("Hero", model_path=None,
                                        hdri_path=None)
        self.assertIn("MODEL = ''", script)
        plan = three_d.shot_list("Hero", model_path=None, hdri_path=None)
        self.assertEqual(plan["model"], "")
        self.assertEqual(plan["hdri"], "")
        with self.assertRaises(ValueError):
            three_d.shot_list("Hero", model_path=123)


class McpDrainTests(unittest.TestCase):
    def test_oversized_drain_capped_then_closes(self):
        out = io.StringIO()
        with mock.patch.object(mcp_server, "MAX_LINE_CHARS", 100), \
                mock.patch.object(mcp_server, "MAX_DRAIN_BYTES", 250), \
                mock.patch.object(sys, "stdin",
                                  io.StringIO("x" * 5000)), \
                mock.patch.object(sys, "stdout", out):
            self.assertEqual(mcp_server.serve(), 0)
        self.assertIn("-32600", out.getvalue())
        self.assertIn("closing", out.getvalue())


class EscapeAndDeadCodeTests(unittest.TestCase):
    def test_filter_path_space_escaped(self):
        escaped = ffmpeg_tools._escape_filter_path("a b/c.ass")
        self.assertIn("\\\\\\ ", escaped)
        self.assertNotIn("a b", escaped)

    def test_no_duplicate_music_is_file_check(self):
        cli_source = (REPO / "src" / "reelforge" / "cli.py").read_text(
            encoding="utf-8")
        self.assertEqual(
            cli_source.count("music must be a regular file"), 1)


if __name__ == "__main__":
    unittest.main()
