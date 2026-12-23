"""Guards for audit-loop v6.4.38 code fixes.

Title subtitle overlapped multi-line titles (fixed +120 offset);
bar-chart row text leaked off-canvas at the fs18 floor; CLI motion
counter/callout lacked --decimals/--x/--y; b-roll posting pruning
silently dropped late-path multi-token best matches; prompt/scene
search was accent-sensitive; 3d blender --duration below 2 frames
died naming "frames" and the generated script never created
output/3d.
"""
import contextlib
import io
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import broll, cli, prompts
from reelforge.core import Word, to_title_ass
from reelforge.motion import bar_chart_ass
from reelforge.scenes import search_scenes
from reelforge.three_d import blender_script


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def style_margin_v(ass, name):
    line = next(l for l in ass.splitlines()
                if l.startswith(f"Style: {name},"))
    return int(line.rsplit(",", 2)[-2])


class TitleSubtitleTests(unittest.TestCase):
    def test_subtitle_below_title_block_for_1_to_6_lines(self):
        # "PALAVRA PALAVRA" is one wrapped line (15 chars); each
        # extra pair adds a line at fs84.
        for lines in range(1, 7):
            title = " ".join(["PALAVRA"] * (2 * lines))
            ass = to_title_ass(title, subtitle="sub")
            title_y = style_margin_v(ass, "Title")
            subtitle_y = style_margin_v(ass, "Subtitle")
            self.assertEqual(
                subtitle_y,
                title_y + lines * math.ceil(84 * 1.2) + 24,
                f"{lines}-line title")
            self.assertGreater(subtitle_y,
                               title_y + lines * 84)

    def test_subtitle_accounts_for_shrunk_line_fs(self):
        # A 20-char line shrinks to fs61 (per-glyph units) on a 1080 canvas; the
        # subtitle offset must use the shrunk height, not fs84.
        ass = to_title_ass("A" * 20, subtitle="sub")
        self.assertIn(r"{\fs61}", ass)
        self.assertEqual(style_margin_v(ass, "Subtitle"),
                         style_margin_v(ass, "Title")
                         + math.ceil(61 * 1.2) + 24)


class BarChartRowTests(unittest.TestCase):
    def _row(self, ass):
        return next(l for l in ass.splitlines()
                    if l.startswith("Dialogue:") and ",MotionSmall," in l)

    def test_long_label_and_huge_value_stay_on_canvas(self):
        for width, height in ((1080, 1920), (720, 1280)):
            ass = bar_chart_ass("T", [("A" * 80, 1e15)],
                                width=width, height=height)
            row = self._row(ass)
            pos_x = int(re.search(r"\\pos\((\d+),", row).group(1))
            fs = int(re.search(r"\\fs(\d+)", row).group(1))
            text = row.split("}", 1)[1]
            # Hard-broken, and every modeled line fits the canvas.
            self.assertIn("\\N", text)
            for part in text.split("\\N"):
                self.assertLessEqual(pos_x + len(part) * 0.55 * fs,
                                     width, (width, part))
            # No characters lost to the break.
            self.assertEqual(text.replace("\\N", ""),
                             "A" * 80 + "  1.000.000.000.000.000")

    def test_short_row_unchanged_one_line(self):
        ass = bar_chart_ass("T", [("Curto", 10)])
        row = self._row(ass)
        self.assertIn(r"\pos(108,626)", row)
        self.assertIn(r"\fs38}", row)
        self.assertTrue(row.endswith("Curto  10"))


class MotionCliDecimalsTests(unittest.TestCase):
    def test_decimals_forwarded_to_counter(self):
        code, out, _ = run_main(
            ["motion", "counter", "Total", "--value", "1.5",
             "--decimals", "2"])
        self.assertEqual(code, 0)
        self.assertIn("1,50", out)
        code, out, _ = run_main(
            ["motion", "counter", "Total", "--value", "1.5",
             "--decimals", "4"])
        self.assertEqual(code, 0)
        self.assertIn("1,5000", out)
        code, _, _ = run_main(
            ["motion", "counter", "Total", "--value", "1.5",
             "--decimals", "0"])
        self.assertEqual(code, 0)

    def test_decimals_out_of_range_names_flag(self):
        for bad in ("5", "-1", "2.5"):
            code, _, err = run_main(
                ["motion", "counter", "Total", "--decimals", bad])
            self.assertEqual(code, 2, bad)
            if bad != "2.5":  # argparse int error for non-integer
                self.assertIn("--decimals", err, bad)

    def test_decimals_irrelevant_for_other_kinds(self):
        for argv in (["motion", "lower-third", "Nome"],
                     ["motion", "chart", "T", "--items", "a:1"],
                     ["motion", "callout", "Aqui"],
                     ["motion", "progress"]):
            code, _, err = run_main([*argv, "--decimals", "2"])
            self.assertEqual(code, 2, argv)
            self.assertIn("--decimals", err, argv)
            self.assertIn("do not apply", err, argv)


class MotionCliCalloutXYTests(unittest.TestCase):
    def test_xy_forwarded_to_callout(self):
        code, out, _ = run_main(
            ["motion", "callout", "Aqui", "--x", "0.1", "--y", "0.9"])
        self.assertEqual(code, 0)
        self.assertIn(r"\pos(108,1728)", out)
        for x, y in (("0", "0"), ("1", "1")):
            code, _, _ = run_main(
                ["motion", "callout", "Aqui", "--x", x, "--y", y])
            self.assertEqual(code, 0, (x, y))
        # Defaults keep the previous anchor.
        code, out, _ = run_main(["motion", "callout", "Aqui"])
        self.assertEqual(code, 0)
        self.assertIn(r"\pos(777,652)", out)

    def test_xy_out_of_range_names_flag(self):
        for flag, bad in (("--x", "1.01"), ("--x", "-0.1"),
                          ("--y", "2"), ("--y", "-0.01"),
                          ("--x", "nan"), ("--y", "inf")):
            code, _, err = run_main(
                ["motion", "callout", "Aqui", flag, bad])
            self.assertEqual(code, 2, (flag, bad))
            if bad not in ("nan", "inf"):
                self.assertIn(flag, err, (flag, bad))
                self.assertIn("0-1", err, (flag, bad))

    def test_xy_irrelevant_for_other_kinds(self):
        for argv in (["motion", "lower-third", "Nome"],
                     ["motion", "counter", "Total"],
                     ["motion", "chart", "T", "--items", "a:1"],
                     ["motion", "progress"]):
            for flag in ("--x", "--y"):
                code, _, err = run_main([*argv, flag, "0.5"])
                self.assertEqual(code, 2, (argv, flag))
                self.assertIn(flag, err, (argv, flag))
                self.assertIn("do not apply", err, (argv, flag))


class BrollPruningTests(unittest.TestCase):
    WORDS = [Word("gancho", 0.0, 0.5), Word("alpha", 4.0, 4.5),
             Word("beta", 4.6, 5.1)]

    def test_multi_token_best_survives_pruning_and_flags(self):
        catalog = [{"path": f"a{i:05d}.mp4", "tokens": ["alpha"],
                    "license": "x"} for i in range(5000)]
        catalog += [{"path": f"b{i:05d}.mp4", "tokens": ["beta"],
                     "license": "x"} for i in range(5000)]
        catalog.append({"path": "zz-best.mp4",
                        "tokens": ["alpha", "beta"], "license": "x"})
        plan = broll.plan_broll(self.WORDS, catalog)
        self.assertEqual(plan["slots"][0]["asset"], "zz-best.mp4")
        self.assertTrue(plan["search_truncated"])
        self.assertTrue(any("truncated" in w
                            for w in plan["warnings"]))

    def test_no_pruning_no_truncation_flag(self):
        catalog = [{"path": "a.mp4", "tokens": ["alpha", "beta"],
                    "license": "x"}]
        plan = broll.plan_broll(self.WORDS, catalog)
        self.assertEqual(plan["slots"][0]["asset"], "a.mp4")
        self.assertFalse(plan["search_truncated"])
        self.assertFalse(any("truncated" in w
                             for w in plan["warnings"]))

    def test_unwanted_token_pruning_does_not_truncate_search(self):
        catalog = [{"path": f"g{i:05d}.mp4", "tokens": ["gamma"],
                    "license": "x"} for i in range(5000)]
        catalog.append({"path": "best.mp4",
                        "tokens": ["alpha", "beta"], "license": "x"})
        plan = broll.plan_broll(self.WORDS, catalog)
        self.assertEqual(plan["slots"][0]["asset"], "best.mp4")
        self.assertFalse(plan["search_truncated"])


class AccentFoldSearchTests(unittest.TestCase):
    def test_prompt_search_folds_accents_both_ways(self):
        plain = [p["id"] for p in prompts.search_prompts("transcricao")]
        accented = [p["id"]
                    for p in prompts.search_prompts("transcrição")]
        upper = [p["id"] for p in prompts.search_prompts("TRANSCRIÇÃO")]
        self.assertTrue(plain)
        self.assertEqual(plain, accented)
        self.assertEqual(plain, upper)

    def test_prompt_list_folds_accents_both_ways(self):
        plain = [p["id"] for p in prompts.list_prompts("comeco rapido")]
        accented = [p["id"]
                    for p in prompts.list_prompts("Começo rápido")]
        self.assertTrue(plain)
        self.assertEqual(plain, accented)
        self.assertTrue(prompts.list_prompts("retencao"))
        self.assertEqual(
            [p["id"] for p in prompts.list_prompts("retencao")],
            [p["id"] for p in prompts.list_prompts("retenção")])

    def test_scene_search_folds_accents_both_ways(self):
        plain = [s["id"] for s in search_scenes("camera")]
        accented = [s["id"] for s in search_scenes("câmera")]
        self.assertTrue(plain)
        self.assertEqual(plain, accented)


class BlenderDurationTests(unittest.TestCase):
    def test_duration_below_two_frames_names_flag(self):
        for bad in ("0.01", "0.06"):
            code, _, err = run_main(
                ["3d", "blender", "Oi", "--duration", bad])
            self.assertEqual(code, 2, bad)
            self.assertIn("--duration", err, bad)
            self.assertIn("2 frames", err, bad)

    def test_duration_covering_two_frames_ok(self):
        code, out, _ = run_main(
            ["3d", "blender", "Oi", "--duration", "0.07"])
        self.assertEqual(code, 0)
        self.assertIn("FRAMES, FPS = 2, 30", out)

    def test_generated_script_creates_output_dir(self):
        script = blender_script("Oi")
        self.assertIn("import bpy, math, os, sys", script)
        makedirs = script.index(
            'os.makedirs("output/3d", exist_ok=True)')
        filepath = script.index('scene.render.filepath = "output/3d/')
        self.assertLess(makedirs, filepath)
        compile(script, "blender_scene.py", "exec")  # syntax valid


if __name__ == "__main__":
    unittest.main()
