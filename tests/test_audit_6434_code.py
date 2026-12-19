"""Audit v6.4.34 (code front) regression guards.

Each test pins one finding fixed in this round: off-canvas title /
cover / cinema text without shrink, crop-expression division by a
0.000 span, YouTube chapters without 00:00, EDL source compare with
bare .lower(), lower-third plate inside the bottom safe zone, cinema
plan rules promising easing/match-cut the render never does,
remap_words truncating at the first segment, and public-API type
guards leaking AttributeError/TypeError without naming the field.
"""
import re
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (  # noqa: E402
    broll, cinema, cli, distribute, motion, prompts, retakes, studio,
    tracking,
)
from reelforge.core import (  # noqa: E402
    Segment, Word, _text_units, analyze_transcript, build_edl,
    remap_words,
    to_title_ass,
)


def _dialogue(ass: str, style: str) -> str:
    return next(line for line in ass.splitlines()
                if f",{style},," in line)


def _assert_lines_fit(test: unittest.TestCase, event: str,
                      default_fs: int, avail_px: float) -> None:
    """Every \\N line models (per-glyph units) inside avail_px,
    honouring a per-line \\fs shrink tag when present."""
    # Dialogue: Layer,Start,End,Style,Name,ML,MR,MV,Effect,Text
    text = event.split(",", 9)[9]
    for line in text.split("\\N"):
        match = re.search(r"\\fs(\d+)", line)
        fs = int(match.group(1)) if match else default_fs
        plain = re.sub(r"\{[^}]*\}", "", line)
        test.assertLessEqual(
            _text_units(plain) * fs, avail_px,
            f"line {plain!r} at fs{fs} models "
            f"{_text_units(plain) * fs:.0f}px > {avail_px}px")


class TitleCoverShrinkTests(unittest.TestCase):
    def test_title_subtitle_brand_shrink_per_line(self):
        ass = to_title_ass(
            "A" * 20,                       # 20 chars, fs84 -> 1042px
            subtitle="abcdefghij klmnopqrst uvwxyzabcd efg",  # 38
            brand="A" * 21 + " " + "B" * 22)                 # 44
        _assert_lines_fit(self, _dialogue(ass, "Title"), 84, 960)
        _assert_lines_fit(self, _dialogue(ass, "Subtitle"), 44, 960)
        _assert_lines_fit(self, _dialogue(ass, "Brand"), 36, 960)
        self.assertIn("\\fs61", _dialogue(ass, "Title"))

    def test_cover_wrap_counts_the_space_and_shrinks(self):
        # 7+7 chars: the old wrap forgot the joining space and made
        # one 15-char line at fs118 (1098px > 960px usable).
        ass = distribute.cover_ass("ABCDEFG HIJKLMN", "x " * 20)
        cover = _dialogue(ass, "Cover")
        self.assertIn("ABCDEFG\\NHIJKLMN", cover)
        _assert_lines_fit(self, cover, 118, 960)
        _assert_lines_fit(self, _dialogue(ass, "Sub"), 52, 940)

    def test_cover_full_14_char_line_shrinks(self):
        ass = distribute.cover_ass("A" * 14)  # 14*0.62*118 = 1024px
        cover = _dialogue(ass, "Cover")
        self.assertIn("\\fs87", cover)
        _assert_lines_fit(self, cover, 118, 960)

    def test_cinema_drawtext_fontsize_by_length(self):
        graph = cinema.ffmpeg_filtergraph(
            cinema.build_plan("T" * 200, ["morph-blob-hero"], 3.0))
        fontsize = int(re.search(r"fontsize=(\d+)", graph).group(1))
        self.assertLessEqual(200 * 0.62 * fontsize, 1000)
        short = cinema.ffmpeg_filtergraph(
            cinema.build_plan("Oi", ["morph-blob-hero"], 3.0))
        self.assertIn("fontsize=92", short)

    def test_cinema_player_filltext_maxwidth(self):
        player = cinema.html_player(
            cinema.build_plan("Oi", ["morph-blob-hero"], 3.0))
        self.assertIn("c.fillText(s.title,270,470,500)", player)
        self.assertIn("c.fillText(s.template,270,520,500)", player)


class TrackingCropSpanTests(unittest.TestCase):
    def _path(self, keyframes):
        return {"crop": {"width": 100, "height": 100},
                "source": {"width": 1000, "height": 1000},
                "keyframes": keyframes}

    def test_sub_millisecond_keyframes_no_zero_span(self):
        # 0.4ms apart: distinct floats, but the printed :.3f span
        # used to be 0.000 -> division by zero inside FFmpeg.
        expr = tracking.crop_expression(self._path([
            {"t": 0, "x": 0, "y": 0, "w": 100, "h": 100},
            {"t": 1.0002, "x": 10, "y": 0, "w": 100, "h": 100},
            {"t": 1.0006, "x": 20, "y": 0, "w": 100, "h": 100},
            {"t": 2, "x": 30, "y": 0, "w": 100, "h": 100}]))
        self.assertNotIn("/0.000", expr)
        for span in re.findall(r"/(\d+\.\d+)\)", expr):
            self.assertGreaterEqual(float(span), 0.001)

    def test_same_rounded_ms_keeps_last_keyframe(self):
        expr = tracking.crop_expression(self._path([
            {"t": 0, "x": 0, "y": 0, "w": 100, "h": 100},
            {"t": 1.0001, "x": 10, "y": 0, "w": 100, "h": 100},
            {"t": 1.0004, "x": 99, "y": 0, "w": 100, "h": 100},
            {"t": 2, "x": 30, "y": 0, "w": 100, "h": 100}]))
        self.assertIn("(99-0)", expr)       # last at 1.000 wins
        self.assertNotIn("(10-0)", expr)


class SeoChaptersTests(unittest.TestCase):
    def test_chapters_start_at_zero_and_are_youtube_valid(self):
        words = [Word(f"palavra{i}", i * 5.0, i * 5.0 + 1)
                 for i in range(20)]        # 0..96s
        chapters = distribute.seo_pack(words)["chapters"]
        self.assertGreaterEqual(len(chapters), 3)
        self.assertEqual(chapters[0]["at"], 0.0)
        self.assertTrue(chapters[0]["label"])
        for a, b in zip(chapters, chapters[1:]):
            self.assertGreaterEqual(b["at"] - a["at"], 10)
        self.assertGreaterEqual(96 - chapters[-1]["at"], 10)

    def test_invalid_chapters_omitted_with_note(self):
        pack = distribute.seo_pack(
            [Word("oi", 0, 1), Word("tchau", 30, 31)])
        self.assertEqual(pack["chapters"], [])
        self.assertIn("Chapters omitted", pack["note"])

    def test_short_tail_chapter_dropped(self):
        # Candidates 0/20/40/60 but the video ends at 65s: the 60s
        # chapter would run 5s, so it drops and 0/20/40 stays valid.
        words = [Word(f"w{i}", float(i), float(i) + 0.5)
                 for i in range(0, 65, 5)]
        chapters = distribute.seo_pack(words)["chapters"]
        self.assertEqual([c["at"] for c in chapters], [0.0, 20.0, 40.0])


class EdlSourceFoldTests(unittest.TestCase):
    def test_nfc_nfd_and_casefold_match(self):
        nfd = unicodedata.normalize("NFD", "Vídeo.mp4")
        cli._check_edl_source({"source": "Vídeo.mp4"}, nfd)
        cli._check_edl_source({"source": "STRASSE.mp4"}, "straße.mp4")
        cli._check_edl_source(
            {"source": "Vídeo.mp4"},
            unicodedata.normalize("NFD", "Vídeo.json"),
            transcript=True)
        cli._check_edl_source(
            {"source": "straße.mp4"}, "STRASSE.json", transcript=True)

    def test_different_video_still_refused(self):
        with self.assertRaises(ValueError):
            cli._check_edl_source({"source": "outro.mp4"}, "Vídeo.mp4")


class LowerThirdSafeZoneTests(unittest.TestCase):
    def test_plate_bottom_above_bottom_22_percent(self):
        for width, height in ((1080, 1920), (1080, 1080),
                              (1920, 1080), (1080, 1350)):
            ass = motion.lower_third_ass(
                "Nome", "Cargo", width=width, height=height)
            y = int(re.search(r"\\move\(-?\d+,(-?\d+),", ass).group(1))
            self.assertLessEqual(y + 150, height * 0.78,
                                 f"{width}x{height}: plate ends "
                                 f"{y + 150} > {height * 0.78:.0f}")

    def test_tall_canvas_keeps_068_anchor(self):
        ass = motion.lower_third_ass("Nome", width=1080, height=1920)
        y = int(re.search(r"\\move\(-?\d+,(-?\d+),", ass).group(1))
        self.assertEqual(y, int(1920 * 0.68))


class CinemaRulesHonestyTests(unittest.TestCase):
    def test_rules_qualify_metadata_vs_render(self):
        rules = " ".join(
            cinema.build_plan("Oi", ["morph-blob-hero"], 3.0)["rules"])
        self.assertNotIn("easing on every move", rules)
        self.assertNotIn("match cut or morph between scenes", rules)
        self.assertIn("metadata", rules)
        self.assertIn("ease-out-cubic", rules)
        self.assertIn("xfade", rules)
        self.assertIn("no match cut/morph", rules)


class RemapWordsCrossingTests(unittest.TestCase):
    def test_word_crossing_adjacent_segments_fuses(self):
        out = remap_words([Word("x", 4.5, 5.5)],
                          [Segment(0, 5), Segment(5, 10)])
        self.assertEqual([(w.start, w.end) for w in out], [(4.5, 5.5)])

    def test_word_crossing_removed_pause_fuses_edited(self):
        out = remap_words([Word("x", 1.5, 6.0)],
                          [Segment(0, 2), Segment(5, 7)])
        self.assertEqual([(w.start, w.end) for w in out], [(1.5, 3.0)])

    def test_word_ending_in_pause_still_clamps(self):
        out = remap_words([Word("x", 1.5, 3.0)],
                          [Segment(0, 2), Segment(5, 7)])
        self.assertEqual([(w.start, w.end) for w in out], [(1.5, 2.0)])
        self.assertEqual(
            remap_words([Word("fora", 2.5, 4.5)],
                        [Segment(0, 2), Segment(5, 7)]), [])


class ApiTypeGuardTests(unittest.TestCase):
    WORDS = [Word(f"w{i}", i * 1.0, i * 1.0 + 0.5) for i in range(6)]

    def test_prompts_name_the_field(self):
        with self.assertRaisesRegex(TypeError, "category"):
            prompts.list_prompts(123)
        with self.assertRaisesRegex(TypeError, "term"):
            prompts.search_prompts(None)
        with self.assertRaisesRegex(TypeError, "prompt_id"):
            prompts.get_prompt(["x"])

    def test_words_surfaces_name_the_field(self):
        for call in (
                lambda: retakes.detect_retakes(None),
                lambda: retakes.detect_retakes("x"),
                lambda: distribute.seo_pack(["oi"]),
                lambda: distribute.seo_pack(None),
                lambda: studio.studio_plan(["oi"]),
                lambda: studio.studio_plan(None),
                lambda: analyze_transcript(["oi"]),
                lambda: analyze_transcript(None),
                lambda: build_edl(["oi"], source="v.mp4"),
                lambda: broll.plan_broll(["oi"], [])):
            with self.assertRaisesRegex(TypeError, "words"):
                call()

    def test_catalog_and_detections_name_the_field(self):
        with self.assertRaisesRegex(TypeError, "catalog"):
            broll.match_assets("cidade", None)
        with self.assertRaisesRegex(TypeError, "catalog"):
            broll.plan_broll(self.WORDS, None)
        with self.assertRaisesRegex(TypeError, "detections"):
            tracking.smooth_path(None)

    def test_generators_materialize(self):
        self.assertTrue(distribute.seo_pack(iter(self.WORDS)))
        self.assertTrue(studio.studio_plan(iter(self.WORDS))["scenes"])
        self.assertEqual(
            retakes.detect_retakes(iter(self.WORDS))["retakes_found"], 0)
        edl = build_edl(iter(self.WORDS), source="v.mp4")
        self.assertGreater(edl["source_duration"], 0)
        self.assertIn("slots", broll.plan_broll(self.WORDS, iter([])))
        self.assertEqual(
            len(tracking.smooth_path(
                iter([{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}]))), 1)


if __name__ == "__main__":
    unittest.main()
