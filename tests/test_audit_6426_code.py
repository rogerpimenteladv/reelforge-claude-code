"""Audit 6.4.26 (code-core): remap bisect, distinct normcase, approval
frames/output, filter-script registry, giant-int finite helper,
tracking rotation, batch/transcribe caps, mix sfx symlink, empty
studio/captions, UTF-16 name units, broll folder/catalog conflict,
EDL render segment cap, init type validation."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import cli, ffmpeg_tools, qa  # noqa: E402
from reelforge.core import (  # noqa: E402
    Segment, Word, cleanup_filter_scripts, filter_complex_args,
    finite_float, materialize_filter_scripts, remap_words,
    segments_from_edl, to_ass, to_srt, validate_windows_output_path,
    words_from_data,
)

HUGE = 10 ** 400
EDL1 = {"source": "in.mp4", "source_duration": 10,
        "segments": [{"start": 0, "end": 2}]}


class RemapTests(unittest.TestCase):
    def test_remap_words_not_quadratic_at_cap(self):
        segments = [Segment(i * 2.0, i * 2.0 + 1.0) for i in range(50_000)]
        words = [Word("oi", (i % 50_000) * 2.0 + 0.1,
                      (i % 50_000) * 2.0 + 0.5)
                 for i in range(200_000)]
        started = time.monotonic()
        remapped = remap_words(words, segments)
        self.assertLess(time.monotonic() - started, 5.0)
        self.assertEqual(len(remapped), 200_000)
        self.assertAlmostEqual(remapped[1].start, 1.1)

    def test_remap_words_cap_and_clamp(self):
        with self.assertRaises(ValueError):
            remap_words((Word("oi", 0, 1) for _ in range(200_001)),
                        [Segment(0, 2)])
        remapped = remap_words([Word("metade", 1.5, 3.0)],
                               [Segment(0, 2), Segment(5, 7)])
        self.assertEqual((remapped[0].start, remapped[0].end), (1.5, 2.0))


class DistinctTests(unittest.TestCase):
    def test_case_and_normalization_insensitive(self):
        for src, out in (("Video.MP4", "video.mp4"),
                         ("caf\u00e9.mp4", "cafe\u0301.mp4"),
                         ("dir/OUT.json", "dir/out.json")):
            with self.assertRaises(ValueError, msg=(src, out)):
                cli._check_distinct(src, out)
        cli._check_distinct("a/video.mp4", "b/video.mp4")  # no raise


class ApprovalTests(unittest.TestCase):
    def test_frames_absolute_and_dotdot_refused(self):
        for frame in ("/etc/frame.jpg", "../frame.jpg",
                      "frames/../../frame.jpg", "..", "/frame.jpg"):
            with self.assertRaises(ValueError, msg=frame):
                qa.approval_sheet_html(EDL1, [frame])
        page = qa.approval_sheet_html(EDL1, ["sheet-frames/cut-000.jpg"])
        self.assertIn("sheet-frames/cut-000.jpg", page)

    def test_output_validated_before_frame_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            edl_path = root / "edl.json"
            edl_path.write_text(json.dumps(EDL1), encoding="utf-8")
            out = root / "sheet.html"
            out.mkdir()  # output path is a directory: not writable
            frame_dir = root / "sheet-frames"
            frame_dir.mkdir()
            old = frame_dir / "cut-000.jpg"
            old.write_bytes(b"old-frame")
            args = argparse.Namespace(
                source="in.mp4", edl=str(edl_path), output=str(out))
            info = {"has_video": True, "width": 1080,
                    "video_duration": 10, "duration": 10}
            with mock.patch.object(cli, "probe", return_value=info), \
                    mock.patch.object(cli, "_run_media") as run_media:
                with self.assertRaises(ValueError):
                    cli.cmd_approval(args)
            run_media.assert_not_called()
            self.assertEqual(old.read_bytes(), b"old-frame")
            self.assertEqual(list(root.glob("*.staging-*")), [])


class FilterScriptTests(unittest.TestCase):
    def test_registry_never_silently_discards_and_materialize_twice(self):
        commands = [filter_complex_args("x" * 25_000 + f"marker-{i}")
                    for i in range(70)]  # beyond the old silent 64 cap
        materialized = []
        try:
            for index in (0, 69):
                real = materialize_filter_scripts(commands[index])
                materialized.append(real)
                script = Path(real[real.index("-filter_complex_script") + 1])
                self.assertTrue(script.is_file())
                self.assertIn(f"marker-{index}",
                              script.read_text(encoding="utf-8"))
                # Materializing the same command again must not break.
                again = materialize_filter_scripts(commands[index])
                self.assertEqual(again, real)
                self.assertEqual(materialize_filter_scripts(real), real)
                # Retry after cleanup recreates the script too.
                cleanup_filter_scripts(real)
                retried = materialize_filter_scripts(commands[index])
                self.assertTrue(Path(
                    retried[retried.index("-filter_complex_script") + 1]
                ).is_file())
                materialized.append(retried)
        finally:
            for real in materialized:
                cleanup_filter_scripts(real)
            for command in commands:
                # Release retained entries that were never materialized
                # in this test via materialize+cleanup of each.
                try:
                    cleanup_filter_scripts(
                        materialize_filter_scripts(command))
                except ValueError:
                    pass


class FiniteTests(unittest.TestCase):
    def test_helper_names_field(self):
        with self.assertRaises(ValueError) as caught:
            finite_float(HUGE, field="word start")
        self.assertIn("word start", str(caught.exception))

    def test_words_and_segments(self):
        cases = [
            (lambda: Word("oi", HUGE, HUGE), "word start"),
            (lambda: Segment(0, HUGE), "segment end"),
            (lambda: Segment(0, 1, zoom=HUGE), "segment zoom"),
            (lambda: words_from_data(
                [{"word": "oi", "start": HUGE, "end": HUGE}]),
             "transcript word #0 start"),
            (lambda: segments_from_edl(
                {"segments": [{"start": 0, "end": HUGE}]}),
             "EDL segment #0 end"),
        ]
        for func, field in cases:
            with self.assertRaises(ValueError, msg=field) as caught:
                func()
            self.assertIn(field, str(caught.exception))

    def test_qa_fields(self):
        cases = [
            (lambda: qa.self_check(edl={
                "source_duration": HUGE,
                "segments": [{"start": 0, "end": 1}]}),
             "EDL source_duration"),
            (lambda: qa.self_check(
                analysis={"words_per_minute": HUGE}), "words_per_minute"),
            (lambda: qa.self_check(analysis={
                "words_per_minute": 150,
                "filler_words": {"tipo": HUGE}}), "filler_words"),
            (lambda: qa.self_check(target_lufs=HUGE), "target_lufs"),
            (lambda: qa.export_fcpxml({
                "source": "in.mp4", "source_duration": HUGE,
                "segments": [{"start": 0, "end": 1}]}),
             "EDL source_duration"),
        ]
        for func, field in cases:
            with self.assertRaises(ValueError, msg=field) as caught:
                func()
            self.assertIn(field, str(caught.exception))

    def _probe(self, payload):
        fake = subprocess.CompletedProcess(
            [], 0, stdout=json.dumps(payload), stderr="")
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  return_value=fake.stdout):
            return ffmpeg_tools.probe("in.mp4")

    def test_probe_fields(self):
        base_stream = {"codec_type": "video", "width": 1080,
                       "height": 1920, "duration": "10"}
        cases = [
            ({"streams": [base_stream],
              "format": {"duration": HUGE, "size": "5"}},
             "format.duration"),
            ({"streams": [{**base_stream, "duration": HUGE}],
              "format": {"duration": "10", "size": "5"}},
             "video.duration"),
            ({"streams": [{**base_stream, "width": HUGE}],
              "format": {"duration": "10", "size": "5"}}, "video.width"),
            ({"streams": [base_stream],
              "format": {"duration": "10", "size": HUGE}}, "format.size"),
            ({"streams": [{**base_stream, "tags": {"rotate": HUGE}}],
              "format": {"duration": "10", "size": "5"}}, "video.rotation"),
        ]
        for payload, field in cases:
            with self.assertRaises(ValueError, msg=field) as caught:
                self._probe(payload)
            self.assertIn(field, str(caught.exception))


class TrackingMixTests(unittest.TestCase):
    def test_rotation_kept_with_explicit_dimensions(self):
        args = argparse.Namespace(
            action="plan", output=None, detections="d.json",
            source="in.mp4", width=1920, height=1080, preset="reels",
            dry_run=True)
        info = {"width": 1920, "height": 1080, "rotation": 90,
                "video_duration": 10, "duration": 10, "has_audio": True}
        with mock.patch.object(cli, "probe", return_value=info), \
                mock.patch.object(cli.tracking_mod, "load_detections",
                                  return_value=[{"t": 0}]), \
                mock.patch.object(cli.tracking_mod, "crop_path",
                                  return_value={"keyframes": []}) as crop, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.cmd_tracking(args), 0)
        self.assertEqual(crop.call_args.kwargs["rotation"], 90)

    @unittest.skipIf(os.name == "nt", "symlink creation needs privilege")
    def test_mix_sfx_dir_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real-sfx"
            real.mkdir()
            link = Path(tmp) / "sfx"
            link.symlink_to(real, target_is_directory=True)
            args = argparse.Namespace(
                action="render", video="v.mp4", music=None, studio=None,
                sfx_dir=str(link), output="out.mp4", kind="whoosh",
                music_volume=0.32, dry_run=False)
            with self.assertRaises(ValueError) as caught:
                cli.cmd_mix(args)
            self.assertIn("symlink", str(caught.exception))


class CapsTests(unittest.TestCase):
    def test_batch_cap_during_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in"
            source.mkdir()
            for i in range(1001):
                (source / f"v{i:04d}.mp4").touch()
            args = argparse.Namespace(
                input_dir=str(source), output_dir=str(Path(tmp) / "out"),
                preset="reels", fit="cover", dry_run=True)
            with self.assertRaises(ValueError) as caught:
                cli.cmd_batch(args)
            self.assertIn("cap 1000", str(caught.exception))
            self.assertFalse((Path(tmp) / "out").exists())

    def test_transcribe_word_cap_while_iterating(self):
        yields = 0

        def infinite_words():
            nonlocal yields
            while True:
                yields += 1
                yield types.SimpleNamespace(word="oi", start=0.0, end=1.0)

        segment = types.SimpleNamespace(
            words=infinite_words(), start=0.0, end=1.0, text="oi")
        model = mock.Mock()
        model.transcribe.return_value = (
            iter([segment]), types.SimpleNamespace(language="pt"))
        fake_module = types.SimpleNamespace(
            WhisperModel=mock.Mock(return_value=model))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.mp4"
            source.touch()
            args = argparse.Namespace(
                output=str(Path(tmp) / "t.json"), source=str(source),
                model="small", language="pt")
            with mock.patch.dict(sys.modules,
                                 {"faster_whisper": fake_module}), \
                    mock.patch.object(cli, "_run_media"):
                with self.assertRaises(ValueError) as caught:
                    cli.cmd_transcribe(args)
            self.assertIn("cap 200000", str(caught.exception))
            self.assertEqual(yields, 200_001)  # stopped, not materialized
            self.assertFalse((Path(tmp) / "t.json").exists())


class EmptyAndNameTests(unittest.TestCase):
    def test_empty_studio_fails_and_empty_captions_refuse(self):
        for studio in ({}, {"scenes": []}):
            report = qa.self_check(studio=studio)
            self.assertEqual(report["verdict"], "review")
            self.assertTrue(any(not c["pass"] for c in report["checks"]))
        with self.assertRaises(ValueError):
            to_srt([])
        with self.assertRaises(ValueError):
            to_ass([])

    def test_component_limit_is_utf16_units(self):
        # 200 x é = 400 UTF-8 bytes but 200 UTF-16 units: legal on
        # Windows (UTF-16 limit), refused on POSIX (255-byte limit).
        import os as _os
        if _os.name == "nt":
            self.assertTrue(
                validate_windows_output_path("é" * 200 + ".mp4"))
        else:
            with self.assertRaises(ValueError):
                validate_windows_output_path("é" * 200 + ".mp4")
        with self.assertRaises(ValueError):
            validate_windows_output_path("é" * 252 + ".mp4")  # 256 units
        if _os.name == "nt":
            self.assertTrue(validate_windows_output_path("\U0001F600" * 127))
        else:  # 127 emoji = 508 UTF-8 bytes > 255 POSIX limit
            with self.assertRaises(ValueError):
                validate_windows_output_path("\U0001F600" * 127)
        with self.assertRaises(ValueError):
            validate_windows_output_path("\U0001F600" * 128)  # 256 units


class BrollRenderInitTests(unittest.TestCase):
    def test_broll_plan_folder_catalog_conflict(self):
        parser = cli.build_parser()
        parsed = parser.parse_args(
            ["broll", "plan", "--transcript", "t.json",
             "--catalog", "c.json"])
        self.assertIsNone(parsed.folder)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = cli.main(["broll", "plan", "--transcript", "t.json",
                             "--folder", "assets/x",
                             "--catalog", "c.json"])
        self.assertEqual(code, 2)
        self.assertIn("conflict", stderr.getvalue())

    def test_edl_render_segment_cap(self):
        segments = [Segment(i * 2.0, i * 2.0 + 1.0) for i in range(4097)]
        with self.assertRaises(ValueError) as caught:
            ffmpeg_tools.build_filter_graph(segments=segments)
        self.assertIn("4096", str(caught.exception))
        with self.assertRaises(ValueError):
            ffmpeg_tools.build_render_command(
                "in.mp4", "out.mp4", segments=segments)

    def test_init_validates_existing_types_before_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj"
            root.mkdir()
            (root / "input").write_text("not a folder", encoding="utf-8")
            args = argparse.Namespace(directory=str(root), force=False)
            with self.assertRaises(ValueError):
                cli.cmd_init(args)
            self.assertFalse((root / "work").exists())
            self.assertFalse((root / "project.json").exists())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj"
            root.mkdir()
            (root / "project.json").mkdir()
            args = argparse.Namespace(directory=str(root), force=True)
            with self.assertRaises(ValueError):
                cli.cmd_init(args)
            self.assertFalse((root / "input").exists())


if __name__ == "__main__":
    unittest.main()
