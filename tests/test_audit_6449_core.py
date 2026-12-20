"""v6.4.49 core audit: path semantics, bounded reads, filter-script
atomicity, grapheme hard-splits, transcript base/span, segment
rounding/clamping, distinct-output and slug/atomic guards."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import core  # noqa: E402
from reelforge.core import (  # noqa: E402
    MAX_TIMELINE_SECONDS, Word, _caption_event_text,
    _grapheme_clusters, analyze_transcript, atomic_write_text,
    cleanup_filter_scripts, discard_filter_scripts,
    filter_complex_args, materialize_filter_scripts,
    plan_keep_segments, read_bounded_text, require_distinct_output,
    slugify, validate_local_path, validate_windows_output_path,
    words_from_data,
)


class LocalPathWindowsSemanticsTest(unittest.TestCase):  # 3
    def test_input_rejects_drive_relative_ads_reserved_trailing(self):
        for bad in ("C:foo.mp4", "C:", "c:relative/video.mp4",
                    "dir/file.mp4:hidden", "video.mp4:stream",
                    "CON", "con.txt", "dir/NUL.mp4", "AUX.mov",
                    "PRN", "COM1.mp4", "dir/lpt9.txt", "com9",
                    "file.mp4 ", "file.mp4.", "dir./file.mp4",
                    "dir /file.mp4", "dir/file. "):
            with self.assertRaises(ValueError, msg=bad):
                validate_local_path(bad)

    def test_input_keeps_legitimate_paths(self):
        for good in (r"C:\videos\a.mp4", "C:/videos/a.mp4",
                     "./a.mp4", "../a.mp4", "dir/COM10.mp4",
                     "meu video final.mp4", ".hidden.mp4",
                     "dir/sub.dir/a.mp4"):
            self.assertEqual(validate_local_path(good), good)


class OutputPathFinalComponentTest(unittest.TestCase):  # 12
    def test_rejects_trailing_separator_and_dot_final(self):
        for bad in ("novodir/", "novodir\\", "dir/out.mp4/",
                    ".", "..", "dir/.", "dir/..", "/", "C:\\",
                    "dir/C:/out.mp4", "/C:/out.mp4",
                    "dir/D:\\out.mp4"):
            with self.assertRaises(ValueError, msg=bad):
                validate_windows_output_path(bad)

    def test_keeps_legitimate_outputs(self):
        for good in ("C:/v/out.mp4", "./out.mp4", "../out.mp4",
                     "dir/out.mp4"):
            self.assertEqual(validate_windows_output_path(good), good)

    def test_atomic_write_trailing_slash_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                atomic_write_text("x", f"{tmp}/novodir/")
            self.assertFalse((Path(tmp) / "novodir").exists())


class ReadBoundedTextGuardsTest(unittest.TestCase):  # 13
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "t.txt"
        self.file.write_text("olá", encoding="utf-8")

    def test_cap_must_be_sane_int(self):
        for cap in (0, -1, True, False, 1.5, "1024", None,
                    10 ** 12, 257 * 1024 * 1024):
            with self.assertRaises(ValueError, msg=repr(cap)):
                read_bounded_text(self.file, cap=cap)
        self.assertEqual(read_bounded_text(self.file, cap=1024), "olá")

    def test_encoding_allowlist(self):
        for encoding in ("latin-1", "utf-16", "utf-7", "bogus",
                         None, 42, ""):
            with self.assertRaises(ValueError, msg=repr(encoding)):
                read_bounded_text(self.file, encoding=encoding)
        self.assertEqual(
            read_bounded_text(self.file, encoding="UTF_8_SIG"), "olá")
        self.assertEqual(
            read_bounded_text(self.file, encoding="utf-8"), "olá")

    def test_messages_name_exact_cap_and_encoding(self):
        big = Path(self.tmp.name) / "big.txt"
        big.write_bytes(b"x" * 2048)
        with self.assertRaisesRegex(ValueError, r">1024 bytes"):
            read_bounded_text(big, cap=1024)
        bad = Path(self.tmp.name) / "bad.txt"
        bad.write_bytes(b"\xff\x00\xfe")
        with self.assertRaisesRegex(ValueError, "not valid utf-8"):
            read_bounded_text(bad, encoding="utf-8")


class MaterializeAtomicityTest(unittest.TestCase):  # 14
    def _script(self, marker):
        return filter_complex_args("x" * 4000 + marker)[1]

    def test_unknown_second_script_writes_nothing(self):
        first = self._script("first")
        command = ["ffmpeg", "-filter_complex_script", first,
                   "-filter_complex_script", "/nonexistent/nope.txt"]
        try:
            with self.assertRaises(ValueError):
                materialize_filter_scripts(command)
            # Pre-validated: first script never written/registered.
            self.assertIn(first, core._FILTER_SCRIPTS)
            self.assertNotIn(first, core._MATERIALIZED_BY_PLACEHOLDER)
        finally:
            discard_filter_scripts(command)

    def test_write_failure_rolls_back_created_and_registry(self):
        first, second = self._script("one"), self._script("two")
        command = ["ffmpeg", "-filter_complex_script", first,
                   "-filter_complex_script", second]
        created = []
        real_mkstemp = core.tempfile.mkstemp

        def flaky_mkstemp(*args, **kwargs):
            if created:
                raise OSError("disk full (simulated)")
            fd, real = real_mkstemp(*args, **kwargs)
            created.append(real)
            return fd, real

        try:
            with mock.patch.object(core.tempfile, "mkstemp",
                                   flaky_mkstemp):
                with self.assertRaises(OSError):
                    materialize_filter_scripts(command)
            self.assertEqual(len(created), 1)
            self.assertFalse(Path(created[0]).exists())
            self.assertIn(first, core._FILTER_SCRIPTS)
            self.assertIn(second, core._FILTER_SCRIPTS)
            self.assertNotIn(first, core._MATERIALIZED_BY_PLACEHOLDER)
            self.assertNotIn(second, core._MATERIALIZED_BY_PLACEHOLDER)
            self.assertNotIn(created[0], core._MATERIALIZED_SCRIPTS)
        finally:
            discard_filter_scripts(command)

    def test_same_placeholder_twice_materializes_once(self):
        script = self._script("dup")
        command = ["ffmpeg", "-filter_complex_script", script,
                   "-filter_complex_script", script]
        real = materialize_filter_scripts(command)
        try:
            self.assertEqual(real[2], real[4])
            self.assertTrue(Path(real[2]).is_file())
        finally:
            cleanup_filter_scripts(real)


class GraphemeHardSplitTest(unittest.TestCase):  # 24 parcial
    def test_clusters_never_split_marks_zwj_vs_or_flag(self):
        self.assertEqual(_grapheme_clusters("e\u0301x"),
                         ["e\u0301", "x"])
        self.assertEqual(
            _grapheme_clusters("👨\u200d👩\u200d👧!"),
            ["👨\u200d👩\u200d👧", "!"])
        self.assertEqual(_grapheme_clusters("❤\ufe0fx"),
                         ["❤\ufe0f", "x"])
        self.assertEqual(
            _grapheme_clusters("🇧🇷🇵🇹🇧"),
            ["🇧🇷", "🇵🇹", "🇧"])
        self.assertEqual(_grapheme_clusters("👍🏽x"), ["👍🏽", "x"])

    def test_caption_lines_never_start_mid_grapheme(self):
        for text in ("E\u0301" * 30, "❤\ufe0f" * 30,
                     "👨\u200d👩\u200d👧" * 6, "🇧🇷" * 20):
            rendered = _caption_event_text(
                [Word(text, 0.0, 1.0)], None,
                primary="&H00FFFFFF", accent="&H0000D7FF",
                size=64, width=320, height=1920)
            body = rendered.split("}", 1)[-1]
            for line in body.split("\\N"):
                self.assertFalse(
                    line.startswith(("\u0301", "\ufe0f", "\u200d")),
                    (text, line))
                ri = sum(1 for ch in line
                         if "\U0001F1E6" <= ch <= "\U0001F1FF")
                self.assertEqual(ri % 2, 0, (text, line))


class AnalyzeTranscriptBaseTest(unittest.TestCase):  # 29
    def test_span_hook_and_ordered_filler_tokens(self):
        report = analyze_transcript([
            Word("know", 100.3, 100.6),
            Word("you", 100.0, 100.3),
            Word("oi", 101.0, 102.0),
        ])
        self.assertEqual(report["duration"], 2.0)
        self.assertEqual(report["words_per_minute"], 90.0)
        self.assertEqual(report["hook_first_3s"], "you know oi")
        self.assertEqual(report["filler_words"].get("you know"), 1)

    def test_zero_span_at_offset_is_still_no_duration(self):
        with self.assertRaises(ValueError):
            analyze_transcript([Word("oi", 5.0, 5.0)])


class CombiningOnlyWordTest(unittest.TestCase):  # 30
    def test_combining_word_does_not_shadow_text(self):
        words = words_from_data([
            {"word": "\u0301", "text": "oi", "start": 0, "end": 1},
            {"word": "  ", "text": "tchau", "start": 1, "end": 2},
        ])
        self.assertEqual([w.text for w in words], ["oi", "tchau"])


class PlanKeepSegmentsBoundsTest(unittest.TestCase):  # 31
    def test_floor_start_ceil_end_never_cuts_word(self):
        (segment,) = plan_keep_segments(
            [Word("oi", 1.2346, 2.3454)],
            padding=0.0, min_segment=0.01)
        self.assertEqual((segment.start, segment.end), (1.234, 2.346))

    def test_exact_grid_values_stay_exact(self):
        (segment,) = plan_keep_segments(
            [Word("oi", 1.234, 2.345)],
            padding=0.0, min_segment=0.01)
        self.assertEqual((segment.start, segment.end), (1.234, 2.345))

    def test_clamped_to_timeline_ceiling(self):
        (segment,) = plan_keep_segments(
            [Word("fim", MAX_TIMELINE_SECONDS - 0.05,
                  MAX_TIMELINE_SECONDS)], padding=0.08)
        self.assertEqual(segment.end, MAX_TIMELINE_SECONDS)
        self.assertGreaterEqual(segment.start, 0.0)
        (zero,) = plan_keep_segments(
            [Word("fim", MAX_TIMELINE_SECONDS, MAX_TIMELINE_SECONDS)],
            padding=0.0)
        self.assertEqual(zero.end, MAX_TIMELINE_SECONDS)
        self.assertLess(zero.start, zero.end)


class DistinctSlugAtomicGuardsTest(unittest.TestCase):  # 43 parcial
    def test_single_string_input_is_one_path(self):
        with self.assertRaises(ValueError):
            require_distinct_output("in.mp4", "in.mp4")
        require_distinct_output("in.mp4", "out.mp4")
        with self.assertRaises(ValueError):
            require_distinct_output(Path("in.mp4"), "in.mp4")

    def test_none_inputs_clear_error(self):
        with self.assertRaisesRegex(ValueError, "inputs must be"):
            require_distinct_output(None, "out.mp4")
        with self.assertRaisesRegex(ValueError, "inputs must be"):
            require_distinct_output(42, "out.mp4")

    def test_slugify_length_cap(self):
        slug = slugify("palavra " * 100)
        self.assertLessEqual(len(slug), 64)
        self.assertFalse(slug.endswith("-"))
        self.assertEqual(slugify("Meu Vídeo Final!"),
                         "meu-video-final")

    def test_atomic_write_parent_is_file_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            with self.assertRaisesRegex(
                    ValueError, "not.*a directory|not a usable"):
                atomic_write_text("x", blocker / "sub" / "out.txt")
            with self.assertRaisesRegex(ValueError, "directory"):
                atomic_write_text("x", blocker / "out.txt")


if __name__ == "__main__":
    unittest.main()
