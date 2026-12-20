"""Guards v6.4.45 (frente codigo): SAR floor/digit cap, surrogate
paths, cue caps + adelay end, b-roll catalog caps/whitelist, SEO
chapter offset, shot_list duration floor, prompt python check."""
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from reelforge import audio_mix, broll, core, distribute, ffmpeg_tools
from reelforge import prompts, three_d
from reelforge.core import Word

ROOT = Path(__file__).resolve().parents[1]


class TestSarFloor(unittest.TestCase):
    def _sar(self, value):
        payload = {"streams": [{
            "codec_type": "video", "width": 720, "height": 480,
            "sample_aspect_ratio": value, "duration": "1.0"}],
            "format": {"format_name": "mov,mp4", "duration": "1.0"}}
        completed = subprocess.CompletedProcess(
            [], 0, stdout=json.dumps(payload), stderr="")
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="ffprobe"), \
                mock.patch.object(ffmpeg_tools, "_run_ffprobe_capped",
                                  return_value=completed.stdout):
            return ffmpeg_tools.probe(__file__)["sample_aspect_ratio"]

    def test_tiny_sar_refused_not_zero(self):
        for bad in ("1:2000000", "1:100", "1:17"):
            with self.assertRaises(ValueError) as ctx:
                self._sar(bad)
            self.assertIn("sample_aspect_ratio", str(ctx.exception))

    def test_giant_component_named_error(self):
        with self.assertRaises(ValueError) as ctx:
            self._sar("9" * 5000 + ":1")
        self.assertIn("sample_aspect_ratio", str(ctx.exception))

    def test_plausible_sar_kept(self):
        self.assertEqual(self._sar("4:3"), round(4 / 3, 6))
        self.assertEqual(self._sar("1:16"), 0.0625)


class TestSurrogatePath(unittest.TestCase):
    def test_validate_local_path_named_value_error(self):
        with self.assertRaises(ValueError) as ctx:
            core.validate_local_path("out\udcff.mp4", label="output")
        self.assertIn("output", str(ctx.exception))

    def test_windows_and_extension_paths(self):
        with self.assertRaises(ValueError):
            core.validate_windows_output_path("a\ud800.mp4")
        with self.assertRaises(ValueError):
            core.validate_output_extension("a\ud800.mp4", {".mp4"})


class TestCueCaps(unittest.TestCase):
    def test_huge_index_refused(self):
        plan = {"scenes": [{"start": 0, "index": 10 ** 30,
                            "sfx": "pop"}]}
        with self.assertRaises(ValueError):
            audio_mix.cue_sheet_from_studio(plan)

    def test_huge_sfx_refused(self):
        plan = {"scenes": [{"start": 0, "index": 0,
                            "sfx": "pop " + "x" * 100_000}]}
        with self.assertRaises(ValueError):
            audio_mix.cue_sheet_from_studio(plan)

    def test_cue_rounding_to_end_refused(self):
        with self.assertRaises(ValueError):
            audio_mix.build_mix_command(
                "in.mp4", "out.mp4",
                cues=[{"at": 9.9999, "kind": "pop"}], duration=10)


class TestBrollCatalogCaps(unittest.TestCase):
    def test_huge_license_refused(self):
        catalog = [{"path": "a.mp4", "license": "x" * 100_000,
                    "tokens": ["praia"]}]
        with self.assertRaises(ValueError):
            broll.match_assets("praia", catalog)

    def test_extra_fields_dropped(self):
        catalog = [{"path": "a.mp4", "license": "CC0",
                    "tokens": ["praia"], "blob": "y" * 100_000}]
        matches = broll.match_assets("praia", catalog)
        self.assertEqual(len(matches), 1)
        self.assertNotIn("blob", matches[0])


class TestSeoChapterOffset(unittest.TestCase):
    def test_offset_transcript_chapters_relative(self):
        words = [Word("ola mundo teste", 100, 101),
                 Word("segunda parte aqui", 130, 131),
                 Word("terceira parte final", 160, 175)]
        pack = distribute.seo_pack(words, niche="direito")
        ats = [c["at"] for c in pack["chapters"]]
        self.assertEqual(ats, [0.0, 30.0, 60.0])


class TestShotListFloor(unittest.TestCase):
    def test_tiny_duration_refused(self):
        with self.assertRaises(ValueError):
            three_d.shot_list("Produto", duration=0.001)

    def test_min_duration_shots_distinct(self):
        shots = three_d.shot_list("Produto", duration=0.3)["shots"]
        ats = [s["at"] for s in shots]
        self.assertEqual(len(set(ats)), 3)


class TestPromptPythonCheck(unittest.TestCase):
    def test_no_bare_python_version(self):
        text = (ROOT / "src/reelforge/prompts.py").read_text(
            encoding="utf-8")
        self.assertNotIn("python --version", text)
        self.assertIn("py --version (Windows) ou python3 --version "
                      "(Mac)", text)
        brief = next(b for b in prompts.PROMPTS
                     if b["id"] == "instalar-windows")
        self.assertIn("python3 --version", brief["prompt"])


if __name__ == "__main__":
    unittest.main()
