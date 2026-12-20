"""Guards for audit round 6.4.49 (ffmpeg front).

Findings: 1 metadata/chapter leak, 2 concat A/V drift, 4 resolved
captions path revalidation, 9 FIFO/dir/device builders, 10 probe
entries/caps/errors, 11 SAR zero width, 32 atomic render tree,
43 overlay tuple + segment cap before validation.
"""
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

from reelforge import ffmpeg_tools  # noqa: E402
from reelforge.core import Segment  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _assert_stripped(case, command):
    case.assertEqual(command[-5:-1],
                     ["-map_metadata", "-1", "-map_chapters", "-1"])


class MetadataStripTests(unittest.TestCase):  # 1
    def test_all_builders_strip_before_output(self):
        _assert_stripped(self, ffmpeg_tools.build_render_command(
            "in.mp4", "out.mp4"))
        _assert_stripped(self, ffmpeg_tools.extract_audio(
            "in.mp4", "out.wav"))
        _assert_stripped(self, ffmpeg_tools.preview_command(
            "in.mp4", "out.png", at_seconds=1))
        _assert_stripped(self, ffmpeg_tools.preview_command(
            "in.mp4", "out.png", at_seconds=1, safe_zones=False))


class ConcatDriftTests(unittest.TestCase):  # 2
    def test_each_segment_normalized_to_quantized_duration(self):
        graph = ffmpeg_tools.build_filter_graph(
            fps=30, segments=[Segment(0, 1.04), Segment(2, 3.5)])
        # 1.04s -> 31 frames -> 1.033333s on BOTH sides.
        self.assertIn("trim=end=1.033333,tpad=stop_mode=clone:"
                      "stop_duration=1.033333,trim=end=1.033333", graph)
        self.assertIn("apad=whole_dur=1.033333,atrim=end=1.033333",
                      graph)
        # 1.5s -> 45 frames -> exactly 1.5s.
        self.assertIn("apad=whole_dur=1.500000,atrim=end=1.500000",
                      graph)
        self.assertIn("tpad=stop_mode=clone:stop_duration=1.500000",
                      graph)

    def test_blur_segments_also_normalized(self):
        graph = ffmpeg_tools.build_filter_graph(
            fit="blur", fps=10, segments=[Segment(0, 1.04)])
        self.assertIn("tpad=stop_mode=clone:stop_duration=1.000000",
                      graph)
        self.assertIn("apad=whole_dur=1.000000", graph)

    def test_derived_final_apad_without_edited_duration(self):
        graph = ffmpeg_tools.build_filter_graph(
            fps=30, segments=[Segment(0, 1.04), Segment(2, 3.5)])
        # Quantized sum 1.033333 + 1.5 = 2.533333 final match.
        self.assertIn("apad,atrim=0:2.533333", graph)

    def test_no_segments_no_derived_apad(self):
        graph = ffmpeg_tools.build_filter_graph()
        self.assertNotIn("apad", graph)

    def test_subframe_segment_gets_one_frame(self):
        graph = ffmpeg_tools.build_filter_graph(
            fps=10, segments=[Segment(0, 0.01)])
        self.assertIn("apad=whole_dur=0.100000", graph)


class EscapeResolvedTests(unittest.TestCase):  # 4
    def test_symlink_to_unc_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "share"
            try:
                os.symlink("//127.0.0.1/share", link)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "network/UNC"):
                ffmpeg_tools._escape_filter_path(link / "cap.ass")
            with self.assertRaisesRegex(ValueError, "network/UNC"):
                ffmpeg_tools.build_filter_graph(
                    captions=str(link / "cap.ass"))

    def test_symlink_to_regular_file_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "cap.ass"
            real.write_text("[Script Info]\n", encoding="utf-8")
            link = Path(tmp) / "link.ass"
            try:
                os.symlink(real, link)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            self.assertIn("cap.ass",
                          ffmpeg_tools._escape_filter_path(link))

    def test_windows_device_component_refused(self):
        with self.assertRaisesRegex(ValueError, "reserved device"):
            ffmpeg_tools._escape_filter_path("/tmp/CON.ass")

    def test_absent_path_still_escapes(self):
        self.assertIn("nope.ass",
                      ffmpeg_tools._escape_filter_path("nope.ass"))


class NonRegularBuilderTests(unittest.TestCase):  # 9
    def _fifo(self, tmp, name):
        path = Path(tmp) / name
        if not hasattr(os, "mkfifo"):
            self.skipTest("mkfifo unavailable")
        os.mkfifo(path)
        return path

    def test_fifo_source_refused_everywhere_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo = self._fifo(tmp, "in.mp4")
            for build, label in (
                    (lambda: ffmpeg_tools.build_render_command(
                        fifo, "out.mp4"), "render source"),
                    (lambda: ffmpeg_tools.extract_audio(
                        fifo, "out.wav"), "extract-audio source"),
                    (lambda: ffmpeg_tools.preview_command(
                        fifo, "out.png", at_seconds=0),
                     "preview source")):
                with self.assertRaisesRegex(
                        ValueError, label + r" must be a regular file "
                        r"\(FIFO\)"):
                    build()

    def test_directory_captions_overlay_and_output_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cap.ass"
            folder.mkdir()
            with self.assertRaisesRegex(
                    ValueError, r"captions file must be a regular "
                    r"file \(directory\)"):
                ffmpeg_tools.build_filter_graph(captions=folder)
            with self.assertRaisesRegex(
                    ValueError, r"overlay file must be a regular "
                    r"file \(directory\)"):
                ffmpeg_tools.build_render_command(
                    "in.mp4", "out.mp4", overlay_ass=[folder])
            out_dir = Path(tmp) / "out.mp4"
            out_dir.mkdir()
            with self.assertRaisesRegex(
                    ValueError, r"render output must be a regular "
                    r"file \(directory\)"):
                ffmpeg_tools.build_render_command("in.mp4", out_dir)

    @unittest.skipUnless(Path("/dev/null").exists(), "no /dev/null")
    def test_device_refused(self):
        with self.assertRaisesRegex(
                ValueError, r"must be a regular file \(device\)"):
            ffmpeg_tools.extract_audio("/dev/null", "out.wav")

    def test_absent_paths_allowed_for_dry_run(self):
        ffmpeg_tools.build_render_command(
            "missing.mp4", "out.mp4", captions="missing.ass",
            overlay_ass=["missing-title.ass"])
        ffmpeg_tools.extract_audio("missing.mp4", "out.wav")
        ffmpeg_tools.preview_command("missing.mp4", "out.png",
                                     at_seconds=0)


class ProbeTests(unittest.TestCase):  # 10
    def _probe_with(self, run_result=None, side_effect=None):
        # probe() now drains ffprobe via _run_ffprobe_capped (cap
        # DURING the read); translate the old CompletedProcess /
        # CalledProcessError / TimeoutExpired fixtures to that
        # contract: stdout text out, RuntimeError with tail/cap.
        def fake_capped(argv, *, path, **kwargs):
            if isinstance(side_effect, subprocess.CalledProcessError):
                tail = (side_effect.stderr or "")[-2000:]
                raise RuntimeError(
                    f"ffprobe failed for {path} "
                    f"(exit {side_effect.returncode}): {tail}")
            if isinstance(side_effect, subprocess.TimeoutExpired):
                raise RuntimeError(
                    f"ffprobe timed out after 60s for {path}: "
                    f"{side_effect.stderr or ''}")
            if side_effect is not None:
                raise side_effect
            for stream in ("stdout", "stderr"):
                if len(getattr(run_result, stream) or "") > \
                        ffmpeg_tools.MAX_PROBE_OUTPUT_BYTES:
                    raise RuntimeError(
                        f"ffprobe {stream} for {path} exceeds the "
                        f"{ffmpeg_tools.MAX_PROBE_OUTPUT_BYTES}-byte "
                        "cap; refusing to buffer it")
            return run_result.stdout
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  side_effect=fake_capped) as run:
            return ffmpeg_tools.probe(__file__), run

    def test_entries_limited_to_used_fields(self):
        payload = {"streams": [], "format": {}}
        completed = subprocess.CompletedProcess(
            [], 0, stdout=json.dumps(payload), stderr="")
        _, run = self._probe_with(run_result=completed)
        argv = run.call_args.args[0]
        self.assertNotIn("-show_format", argv)
        self.assertNotIn("-show_streams", argv)
        entries = argv[argv.index("-show_entries") + 1]
        for field in ("duration", "size", "format_name", "codec_type",
                      "codec_name", "width", "height",
                      "sample_aspect_ratio", "attached_pic", "rotate",
                      "rotation"):
            self.assertIn(field, entries)
        self.assertNotIn("tags", entries.replace("stream_tags", ""))

    def test_called_process_error_becomes_runtime_with_tail(self):
        error = subprocess.CalledProcessError(
            1, ["ffprobe"], output="",
            stderr="HEAD-MARKER" + "x" * 5000 + "TAIL-MARKER")
        with self.assertRaises(RuntimeError) as caught:
            self._probe_with(side_effect=error)
        message = str(caught.exception)
        self.assertIn("ffprobe failed", message)
        self.assertIn("TAIL-MARKER", message)
        self.assertNotIn("HEAD-MARKER", message)

    def test_timeout_becomes_runtime_with_tail(self):
        error = subprocess.TimeoutExpired(
            ["ffprobe"], 60, output="", stderr="slow disk")
        with self.assertRaisesRegex(
                RuntimeError, "timed out after 60s.*slow disk"):
            self._probe_with(side_effect=error)

    def test_stdout_and_stderr_caps(self):
        big = "x" * (ffmpeg_tools.MAX_PROBE_OUTPUT_BYTES + 1)
        for kwargs in ({"stdout": big, "stderr": ""},
                       {"stdout": "{}", "stderr": big}):
            completed = subprocess.CompletedProcess([], 0, **kwargs)
            with self.assertRaisesRegex(RuntimeError, "byte cap"):
                self._probe_with(run_result=completed)


class SarTests(unittest.TestCase):  # 11
    def test_guarded_scale_everywhere(self):
        for graph in (
                ffmpeg_tools.build_filter_graph(),
                ffmpeg_tools.build_filter_graph(
                    segments=[Segment(0, 1)]),
                ffmpeg_tools.build_filter_graph(
                    fit="blur", segments=[Segment(0, 1)])):
            self.assertIn(
                "scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)'"
                ":h=ih", graph)
            self.assertNotIn("trunc(iw*sar/2)", graph)

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg required")
    def test_zero_sar_does_not_collapse_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "frame.png"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel",
                 "error", "-y", "-f", "lavfi", "-i",
                 "color=blue:s=63x95:d=0.2:r=10", "-vf",
                 f"setsar=0,{ffmpeg_tools._SAR_SCALE},setsar=1",
                 "-frames:v", "1", str(out)],
                check=True, stdin=subprocess.DEVNULL)
            info = ffmpeg_tools.probe(out)
            self.assertEqual(info["width"], 62)
            self.assertGreaterEqual(info["width"], 2)


class AtomicTreeTests(unittest.TestCase):  # 32
    def test_relative_target_survives_chdir_and_tree_removed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                tempfile.TemporaryDirectory() as elsewhere:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                with ffmpeg_tools.atomic_media_output(
                        "out.mp4") as staging:
                    self.assertTrue(staging.is_absolute())
                    staging.write_bytes(b"render")
                    # Sidecars FFmpeg/verify may leave behind.
                    (staging.parent / "sidecar.txt").write_text(
                        "x", encoding="utf-8")
                    nested = staging.parent / "nested"
                    nested.mkdir()
                    (nested / "deep.txt").write_text(
                        "y", encoding="utf-8")
                    os.chdir(elsewhere)
            finally:
                os.chdir(previous)
            self.assertEqual((Path(tmp) / "out.mp4").read_bytes(),
                             b"render")
            self.assertEqual(
                [p.name for p in Path(tmp).iterdir()], ["out.mp4"])
            self.assertEqual(list(Path(elsewhere).iterdir()), [])

    def test_failure_removes_tree_and_preserves_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.mp4"
            target.write_bytes(b"previous")
            with self.assertRaises(RuntimeError):
                with ffmpeg_tools.atomic_media_output(
                        target) as staging:
                    staging.write_bytes(b"partial")
                    (staging.parent / "sidecar.txt").write_text(
                        "x", encoding="utf-8")
                    raise RuntimeError("boom")
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(
                [p.name for p in Path(tmp).iterdir()], ["out.mp4"])

    def test_swapped_private_symlink_never_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.mp4"
            target.write_bytes(b"previous")
            victim = Path(tmp) / "victim"
            victim.mkdir()
            keep = victim / "keep.txt"
            keep.write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "replaced"):
                with ffmpeg_tools.atomic_media_output(
                        target) as staging:
                    staging.write_bytes(b"render")
                    # Same-named file in the victim dir: neither
                    # replace nor cleanup may touch it.
                    (victim / staging.name).write_bytes(b"victim")
                    private = staging.parent
                    shutil.rmtree(private)
                    os.symlink(victim, private)
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep")
            self.assertEqual(
                sorted(p.name for p in victim.iterdir()),
                sorted(["keep.txt",
                        next(p.name for p in victim.iterdir()
                             if p.name != "keep.txt")]))
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertFalse(
                any(p.name.startswith(".rf-media-")
                    for p in Path(tmp).iterdir()))


class OverlayTupleAndCapTests(unittest.TestCase):  # 43
    def test_overlay_tuple_accepted_like_segments(self):
        graph = ffmpeg_tools.build_filter_graph(
            overlay_ass=("title.ass", "motion.ass"))
        self.assertEqual(graph.count("subtitles="), 2)
        command = ffmpeg_tools.build_render_command(
            "in.mp4", "out.mp4", overlay_ass=("title.ass",))
        graph_arg = next(a for a in command if "subtitles=" in a)
        self.assertEqual(graph_arg.count("subtitles="), 1)

    def test_segment_cap_checked_before_validating_all(self):
        forged = [object()] * (ffmpeg_tools.MAX_RENDER_SEGMENTS + 1)
        with self.assertRaisesRegex(ValueError, "too many segments"):
            ffmpeg_tools.build_filter_graph(segments=forged)


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe required")
class RealRenderTests(unittest.TestCase):  # 1 + 2 end to end
    def test_metadata_stripped_and_av_durations_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            meta = folder / "meta.txt"
            meta.write_text(
                ";FFMETADATA1\ntitle=SECRET-TITLE\n[CHAPTER]\n"
                "TIMEBASE=1/1000\nSTART=0\nEND=2000\n"
                "title=SECRET-CHAPTER\n", encoding="utf-8")
            source = folder / "src.mp4"
            # Video 4s, audio only 2.5s: segment 2 has no audio
            # frames at all and must be padded to the common
            # quantized duration instead of drifting.
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel",
                 "error", "-y", "-f", "lavfi", "-i",
                 "color=red:s=64x96:d=4:r=10", "-f", "lavfi", "-i",
                 "sine=frequency=440:d=2.5", "-i", str(meta),
                 "-map", "0:v", "-map", "1:a", "-map_metadata", "2",
                 "-map_chapters", "2", "-c:v", "libx264", "-pix_fmt",
                 "yuv420p", "-c:a", "aac", str(source)],
                check=True, stdin=subprocess.DEVNULL)
            output = folder / "out.mp4"
            command = ffmpeg_tools.build_render_command(
                source, output, fps=10, crf=30,
                segments=[Segment(0, 1.04), Segment(3.0, 4.0)])
            ffmpeg_tools.run_render(command, output=output)
            info = ffmpeg_tools.probe(output)
            self.assertAlmostEqual(info["video_duration"], 2.0,
                                   delta=0.05)
            self.assertAlmostEqual(info["audio_duration"], 2.0,
                                   delta=0.05)
            tags = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format_tags:chapter_tags", "-of", "default=nw=1",
                 str(output)], capture_output=True, text=True,
                encoding="utf-8", check=True).stdout
            self.assertNotIn("SECRET", tags)
            self.assertEqual(
                [p for p in folder.iterdir()
                 if p.name.startswith(".rf-media-")], [])

            wav = folder / "out.wav"
            subprocess.run(ffmpeg_tools.extract_audio(source, wav),
                           check=True, stdin=subprocess.DEVNULL,
                           capture_output=True)
            wav_tags = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format_tags", "-of", "default=nw=1", str(wav)],
                capture_output=True, text=True, encoding="utf-8",
                check=True).stdout
            self.assertNotIn("SECRET", wav_tags)


if __name__ == "__main__":
    unittest.main()
