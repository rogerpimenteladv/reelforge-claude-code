"""Audit 6.4.39 code guards: glyph-unit fitting, title height scale,
global caption clamp, empty-fold search, forged Segment, doctor
capabilities, cinema xfade precision, init slug, CMX event cap."""
import pathlib
import re
import unittest

from reelforge.core import Segment, Word, _text_units, to_ass, to_title_ass
from reelforge.distribute import cover_ass
from reelforge.ffmpeg_tools import build_filter_graph
from reelforge.prompts import list_prompts, search_prompts
from reelforge.qa import export_cmx3600
from reelforge.scenes import search_scenes

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestGlyphUnits(unittest.TestCase):
    def test_units(self):
        self.assertAlmostEqual(_text_units("漢字"), 2.0)
        self.assertAlmostEqual(_text_units("WW"), 2.22)
        self.assertAlmostEqual(_text_units("e\u0301"), 0.62)
        self.assertGreater(_text_units("PALAVRA"), 7 * 0.62)

    def test_cjk_cover_fits(self):
        ass = cover_ass("漢字" * 7)
        m = re.search(r"\{\\fs(\d+)\}漢", ass)
        self.assertIsNotNone(m, ass)
        self.assertLessEqual(14 * int(m.group(1)), 960)


class TestTitleHeightScale(unittest.TestCase):
    def test_youtube_block_fits_above_brand(self):
        ass = to_title_ass(" ".join(["PALAVRA"] * 11),
                           subtitle=" ".join(["palavra"] * 16),
                           brand="MARCA FORTE", width=1920, height=1080)
        sub = re.search(r"Style: Subtitle,Arial,(\d+),.*?,8,60,60,(\d+),1",
                        ass)
        brand = re.search(r"Style: Brand,Arial,(\d+),.*?,2,60,60,(\d+),1",
                          ass)
        sub_fs, sub_y = int(sub.group(1)), int(sub.group(2))
        brand_fs, brand_mv = int(brand.group(1)), int(brand.group(2))
        self.assertLess(sub_y + 4 * sub_fs * 1.2,
                        1080 - brand_mv - brand_fs * 1.2)

    def test_default_unchanged(self):
        ass = to_title_ass("Título", subtitle="sub", brand="MARCA")
        self.assertIn("Style: Title,Arial,84,", ass)


class TestCaptionGlobalClamp(unittest.TestCase):
    def test_long_word_group_clamped(self):
        ass = to_ass([Word("longa", 0, 10), Word("curta", 1, 1.5),
                      Word("outra", 2, 2.5)])
        events = [l for l in ass.splitlines()
                  if l.startswith("Dialogue")]
        self.assertIn(",0:00:01.00,", events[0].split("LONGA")[0])


class TestEmptyFold(unittest.TestCase):
    def test_combining_only_term(self):
        for fn in (search_scenes, search_prompts, list_prompts):
            with self.assertRaises(ValueError):
                fn("\u0301")


class TestForgedSegment(unittest.TestCase):
    def test_forged_zoom_and_nan(self):
        for field, value in (("zoom", float("inf")), ("zoom", "x"),
                             ("zoom", 1e9), ("start", float("nan"))):
            seg = Segment(0, 1)
            object.__setattr__(seg, field, value)
            with self.assertRaises(ValueError, msg=f"{field}={value}"):
                build_filter_graph(segments=[seg])


class TestSurfaces(unittest.TestCase):
    def test_doctor_capabilities(self):
        cli = (ROOT / "src/reelforge/cli.py").read_text(encoding="utf-8")
        for name in ("drawbox", "boxblur", "trim", "atrim", "apad",
                     "scale", "crop", "pad", "split", "asplit"):
            self.assertIn(f'"{name}": False', cli)
            self.assertIn(f'"{name}"', cli.split("for name in (")[1])

    def test_cinema_offset_ms(self):
        cinema = (ROOT / "src/reelforge/cinema.py").read_text(
            encoding="utf-8")
        self.assertIn("offset={offset:.3f}", cinema)

    def test_init_slug_resolves(self):
        cli = (ROOT / "src/reelforge/cli.py").read_text(encoding="utf-8")
        self.assertIn("slugify(root.resolve().name)", cli)

    def test_cmx_event_cap(self):
        edl = {"source": "a.mp4", "segments": [
            {"start": i * 2.0, "end": i * 2.0 + 1.0}
            for i in range(1000)]}
        with self.assertRaisesRegex(ValueError, "999.*FCPXML"):
            export_cmx3600(edl)


if __name__ == "__main__":
    unittest.main()
