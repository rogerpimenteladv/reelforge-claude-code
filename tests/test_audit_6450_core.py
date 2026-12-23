"""v6.4.50 core audit guards: output symlinks, progress overlay,
ASS same-start groups, directory spellings, junction fallback,
probe rotation/caps, symbol widths, Windows input chars,
component limits, ENOTDIR messages, duration ceiling, abbrev."""
import argparse
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import cli, core, ffmpeg_tools  # noqa: E402
from reelforge.core import Word  # noqa: E402


class OutputSymlinkTests(unittest.TestCase):  # 1, 15
    def test_check_output_possible_refuses_link_and_ancestor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real"
            real.mkdir()
            (real / "out.mp4").write_bytes(b"x")
            link_file = root / "link.mp4"
            link_dir = root / "linkdir"
            try:
                link_file.symlink_to(real / "out.mp4")
                link_dir.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            for bad in (link_file, link_dir / "out.mp4",
                        link_dir / "new.mp4"):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    cli._check_output_possible(bad, label="output")
                with self.assertRaisesRegex(ValueError, "symlink"):
                    cli._validate_writable_output(
                        Path(bad), label="output")
            # Real path still passes both pre-checks.
            cli._check_output_possible(real / "new.mp4", label="output")
            cli._validate_writable_output(real / "new.mp4",
                                          label="output")

    def test_symlinked_components_shared_from_core(self):
        self.assertIs(cli._symlinked_components,
                      core.symlinked_components)
        self.assertTrue(callable(core.is_link_or_junction))

    def test_approval_symlink_sheet_refused_before_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "real.html"
            target.write_text("old", encoding="utf-8")
            sheet = root / "sheet.html"
            try:
                sheet.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "symlink"):
                cli.cmd_approval(argparse.Namespace(
                    source="in.mp4", edl=None, output=str(sheet),
                    render_timeout=None))
            self.assertFalse((root / "sheet-frames").exists())
            self.assertEqual(target.read_text(encoding="utf-8"), "old")

    def test_junction_reparse_fallback_without_is_junction(self):
        # Python 3.11 has no Path.is_junction: the reparse-point
        # attribute (0x400) must still mark a junction as a link.
        class FakeStat:
            st_file_attributes = 0x400

        with mock.patch.object(Path, "is_symlink",
                               return_value=False), \
                mock.patch.object(core.os, "lstat",
                                  return_value=FakeStat()):
            # Hide is_junction if this interpreter has it.
            with mock.patch.object(
                    Path, "is_junction", None, create=True):
                self.assertTrue(
                    core.is_link_or_junction("junction-dir"))


class ProgressBarTests(unittest.TestCase):  # 3
    def test_overlay_slides_with_time_not_drawbox_width(self):
        graph = ffmpeg_tools.build_filter_graph(
            progress_bar=True, edited_duration=12.0)
        self.assertIn("color=c=0xFFD700", graph)
        self.assertIn("overlay=x='-W+W*min(t/12.000,1)':y=1487",
                      graph)
        self.assertNotIn("w='iw*min(t/", graph)

    def test_no_progress_bar_no_overlay_strip(self):
        graph = ffmpeg_tools.build_filter_graph(edited_duration=12.0)
        self.assertNotIn("[pbar]", graph)
        self.assertIn("[vout]", graph)


class AssSameStartTests(unittest.TestCase):  # 5
    def test_same_start_groups_all_words_survive(self):
        words = [Word(w, 0, 1) for w in
                 "um dois tres quatro cinco seis sete".split()]
        for highlight in (True, False):
            ass = core.to_ass(words, highlight=highlight)
            dialogue = [line for line in ass.splitlines()
                        if line.startswith("Dialogue:")]
            text = " ".join(dialogue).upper()
            for word in ("UM", "DOIS", "TRES", "QUATRO", "CINCO",
                         "SEIS", "SETE"):
                self.assertIn(word, text)

    def test_sentence_break_same_start_keeps_both_groups(self):
        words = [Word("Oi.", 0, 0.5), Word("Tudo", 0, 0.5),
                 Word("bem", 0, 0.5)]
        ass = core.to_ass(words, highlight=False)
        self.assertIn("OI.", ass)
        self.assertIn("TUDO", ass)
        self.assertIn("BEM", ass)


class DirectorySpellingTests(unittest.TestCase):  # 6
    def test_directory_validator_accepts_dot_and_separators(self):
        for good in ("./", ".", "..", "proj//", "out/", "./init",
                     "a/b/", "C:/"):
            self.assertEqual(
                core.validate_windows_directory_path(good), good)

    def test_directory_validator_still_refuses_windows_names(self):
        for bad in ("CON/", "a<b/", "dir/C:/x", "file./", "C:foo/"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_windows_directory_path(bad)

    def test_init_dot_and_trailing_separators(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                self.assertEqual(cli.main(["init", "./"]), 0)
                self.assertTrue((Path(tmp) / "project.json").is_file())
                self.assertEqual(cli.main(["init", "proj//"]), 0)
                self.assertTrue(
                    (Path(tmp) / "proj" / "project.json").is_file())
            finally:
                os.chdir(previous)

    def test_batch_trailing_separator_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "in").mkdir()
            # No videos: must reach the "no videos" error, not a
            # path-spelling refusal for "out/".
            with self.assertRaisesRegex(ValueError, "no videos"):
                cli.cmd_batch(argparse.Namespace(
                    input_dir=str(root / "in") + "/",
                    output_dir=str(root / "out") + "/",
                    preset="reels", fit="cover", dry_run=True,
                    render_timeout=None))


class ProbeTests(unittest.TestCase):  # 17, 18, 33
    def _probe_payload(self, payload):
        def fake_capped(argv, *, path, **kwargs):
            return json.dumps(payload)
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  side_effect=fake_capped):
            return ffmpeg_tools.probe(__file__)

    def _payload(self, tags=None, side_data=None, **extra):
        video = {"codec_type": "video", "codec_name": "h264",
                 "width": 720, "height": 480, "duration": "1.0"}
        if tags is not None:
            video["tags"] = tags
        if side_data is not None:
            video["side_data_list"] = side_data
        video.update(extra)
        return {"streams": [video],
                "format": {"format_name": "mov,mp4", "duration": "1.0"}}

    def test_side_data_beats_stale_rotate_zero(self):
        info = self._probe_payload(self._payload(
            tags={"rotate": "0"},
            side_data=[{"rotation": -90}]))
        self.assertEqual(info["rotation"], 270)

    def test_non_exact_multiple_not_truncated(self):
        info = self._probe_payload(self._payload(
            tags={"rotate": "90"},
            side_data=[{"rotation": "90.9"}]))
        self.assertEqual(info["rotation"], 90)
        info = self._probe_payload(self._payload(
            side_data=[{"rotation": 90.9}]))
        self.assertEqual(info["rotation"], 0)

    def test_format_and_codec_names_capped(self):
        payload = self._payload(codec_name="c" * 5000)
        payload["format"]["format_name"] = "f" * 5000
        info = self._probe_payload(payload)
        self.assertLessEqual(len(info["format_name"]), 256)
        self.assertLessEqual(len(info["video_codec"]), 64)

    def test_capped_reader_kills_over_cap_stdout_and_stderr(self):
        for stream in ("stdout", "stderr"):
            code = (f"import sys; sys.{stream}.write('x' * 200000);"
                    " sys.stdout.flush()")
            with self.assertRaisesRegex(RuntimeError, "byte cap"):
                ffmpeg_tools._run_ffprobe_capped(
                    [sys.executable, "-c", code], path="x", cap=4096)

    def test_capped_reader_timeout_and_failure(self):
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            ffmpeg_tools._run_ffprobe_capped(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                path="x", timeout=0.2)
        with self.assertRaisesRegex(RuntimeError,
                                    "ffprobe failed.*boom"):
            ffmpeg_tools._run_ffprobe_capped(
                [sys.executable, "-c",
                 "import sys; sys.stderr.write('boom');"
                 " raise SystemExit(3)"],
                path="x")


class TextUnitsTests(unittest.TestCase):  # 19
    def test_wide_symbols_not_underestimated(self):
        for char in "™©®ÆŒ½★":
            self.assertGreaterEqual(core._text_units(char), 0.8, char)
        self.assertGreater(core._text_units("★★★★"), 3.5)


class InputPathTests(unittest.TestCase):  # 24, 25, 26
    def test_windows_forbidden_chars_refused_on_input(self):
        for bad in ("a<b.mp4", "a>b.mp4", 'a"b.mp4', "a|b.mp4",
                    "a?b.mp4", "a*b.mp4", "dir/a<b.mp4"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_local_path(bad)

    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX byte limit")
    def test_overlong_utf8_component_short_message(self):
        with self.assertRaises(ValueError) as caught:
            core.validate_local_path("é" * 200 + ".mp4")
        message = str(caught.exception)
        self.assertIn("255", message)
        self.assertLess(len(message), 160)
        self.assertNotIn("é" * 50, message)

    def test_enotdir_named_not_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "file.txt"
            blocker.write_text("x", encoding="utf-8")
            target = blocker / "sub.mp4"
            with self.assertRaisesRegex(
                    ValueError, "crosses a file, not a folder"):
                core.require_regular_file(target, label="source")
            with self.assertRaisesRegex(
                    ValueError, "crosses a file, not a folder"):
                core.read_bounded_text(target, label="transcript")
            with self.assertRaisesRegex(ValueError, "not found"):
                core.require_regular_file(
                    Path(tmp) / "missing.mp4", label="source")


class CliCeilingAbbrevTests(unittest.TestCase):  # 27, 28
    def test_plan_duration_up_to_seven_days(self):
        args = cli.build_parser().parse_args(
            ["plan", "t.json", "--duration", "200000"])
        cli._validate_args(args)  # must not raise
        args = cli.build_parser().parse_args(
            ["plan", "t.json", "--duration", "604801"])
        with self.assertRaisesRegex(ValueError, "604800"):
            cli._validate_args(args)

    def test_abbreviated_flags_refused(self):
        parser = cli.build_parser()
        for argv in (["plan", "t.json", "--dur", "5"],
                     ["render", "a.mp4", "b.mp4", "--pre", "reels"],
                     ["--vers"]):
            with self.assertRaises(SystemExit, msg=str(argv)):
                parser.parse_args(argv)


if __name__ == "__main__":
    unittest.main()
