"""Guards for the v6.4.33 code-front audit findings."""
import ast
import contextlib
import io
import json
import math
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import core, ecosystem
from reelforge.audio_mix import build_mix_command
from reelforge.broll import build_broll_command, scan_catalog
from reelforge.cli import main as cli_main
from reelforge.core import (
    MAX_SEGMENTS, MAX_WORDS, Segment, Word, _text_units,
    plan_keep_segments,
    remap_words, to_ass, to_srt, validate_windows_output_path,
)
from reelforge.mcp_server import call_tool, handle
from reelforge.motion import callout_ass, counter_ass, kinetic_typography_ass
from reelforge.retakes import apply_retakes_to_edl

ROOT = Path(__file__).resolve().parents[1]


def _dialogue(ass: str) -> str:
    return next(line for line in ass.splitlines()
                if line.startswith("Dialogue:"))


def _text_of(dialogue: str) -> str:
    return dialogue.split(",,0,0,0,,", 1)[-1]


def _fs_of(dialogue: str, ass: str = "") -> int:
    match = re.search(r"\\fs(\d+)", dialogue)
    if match:
        return int(match.group(1))
    # Uniform-size captions carry the size in the Style line.
    style = next(line for line in ass.splitlines()
                 if line.startswith("Style:"))
    return int(style.split(",")[2])


class LongWordFitTest(unittest.TestCase):
    def test_ass_40_char_word_shrinks_inside_canvas(self):
        # 6.4.53: single words keep the 48px legibility floor and
        # hard-break across lines instead of shrinking below it.
        for highlight in (True, False):
            ass = to_ass([Word("A" * 40, 0, 1)], highlight=highlight)
            dialogue = _dialogue(ass)
            fs = _fs_of(dialogue, ass)
            self.assertGreaterEqual(fs, 48)
            self.assertIn("\\N", dialogue)
            for line in _text_of(dialogue).split("\\N"):
                visible = re.sub(r"\{[^}]*\}", "", line)
                self.assertLessEqual(
                    len(visible) * 0.62 * fs, 1080 - 140)

    def test_ass_extreme_word_hard_breaks(self):
        # At the 48px floor a 300-char token is a 12-line wall:
        # refused naming the word, like the 1000-char token.
        with self.assertRaisesRegex(ValueError, "300 chars"):
            to_ass([Word("A" * 300, 0, 1)])

    def test_kinetic_40_char_word_shrinks_every_style(self):
        avail = {"impact": (1080 - 80) / 1.12,
                 "cascade": 1080 - 80 - 2 * int(1080 * 0.16),
                 "orbit": 1080 - 80 - 2 * int(1080 * 0.24),
                 "minimal": 1080 - 80}
        for style, room in avail.items():
            dialogue = _dialogue(kinetic_typography_ass(
                [Word("A" * 40, 0, 1)], style=style))
            self.assertLessEqual(40 * 0.62 * _fs_of(dialogue), room, style)

    def test_kinetic_extreme_word_hard_breaks(self):
        dialogue = _dialogue(kinetic_typography_ass([Word("A" * 300, 0, 1)]))
        self.assertIn("\\N", dialogue)

    def test_counter_and_callout_shrink(self):
        counter = counter_ass("total", 123456789012345,
                              prefix="R$ " * 3, suffix=" reais")
        dialogue = _dialogue(counter)
        text = dialogue.split("}", 1)[-1]
        self.assertLessEqual(_text_units(text) * _fs_of(dialogue) * 1.18,
                             1080 - 80 + 1)
        dialogue = next(line for line in callout_ass("A" * 40).splitlines()
                        if "A" * 40 in line)
        self.assertLessEqual(_fs_of(dialogue), 38)  # v6.4.35: centre clamped, 38 fits


class FilterScriptLeakTest(unittest.TestCase):
    def test_broll_length_refusal_unregisters(self):
        slots = [{"asset": f"assets/clip-{i:03d}-{'x' * 40}.mp4",
                  "start": i * 2.0, "end": i * 2.0 + 1.0}
                 for i in range(512)]
        before = len(core._FILTER_SCRIPTS)
        with self.assertRaisesRegex(ValueError, "command-line limit"):
            build_broll_command("base.mp4", {"slots": slots}, "out.mp4")
        self.assertEqual(len(core._FILTER_SCRIPTS), before)

    def test_mix_length_refusal_unregisters(self):
        cues = [{"path": f"assets/sfx-{i:03d}-{'x' * 40}.wav",
                 "at": i * 0.1} for i in range(512)]
        before = len(core._FILTER_SCRIPTS)
        with self.assertRaisesRegex(ValueError, "command-line limit"):
            build_mix_command("video.mp4", "out.mp4", cues=cues)
        self.assertEqual(len(core._FILTER_SCRIPTS), before)

    def test_discard_filter_scripts_drops_pending(self):
        args = core.filter_complex_args("x" * 4000)
        self.assertEqual(args[0], "-/filter_complex")
        self.assertIn(args[1], core._FILTER_SCRIPTS)
        core.discard_filter_scripts(["ffmpeg", *args, "out.mp4"])
        self.assertNotIn(args[1], core._FILTER_SCRIPTS)


class BrollScanTest(unittest.TestCase):
    def test_scan_skips_assets_render_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "frame%03d.mp4").write_bytes(b"x")
            if os.name != "nt":
                (root / "bad\x01name.mp4").write_bytes(b"x")
            (root / "good.mp4").write_bytes(b"x")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                catalog = scan_catalog(root)
            self.assertEqual([Path(a["path"]).name for a in catalog],
                             ["good.mp4"])
            self.assertIn("skipped", stderr.getvalue())

    def test_sidecar_tag_length_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "long.mp4").write_bytes(b"x")
            (root / "long.mp4.json").write_text(
                json.dumps({"tags": ["x" * 201]}), encoding="utf-8")
            (root / "ok.mp4").write_bytes(b"x")
            (root / "ok.mp4.json").write_text(
                json.dumps({"tags": ["y" * 200]}), encoding="utf-8")
            catalog = {Path(a["path"]).name: a
                       for a in scan_catalog(root)}
            self.assertIn("200", catalog["long.mp4"]["sidecar_error"])
            self.assertEqual(catalog["long.mp4"]["tags"], [])
            self.assertEqual(catalog["ok.mp4"]["tags"], ["y" * 200])


class McpMutableRegistryTest(unittest.TestCase):
    def test_tools_list_is_deep_copy(self):
        response = handle({"jsonrpc": "2.0", "id": 1,
                           "method": "tools/list"})
        tools = response["result"]["tools"]
        tools[0]["inputSchema"]["properties"]["term"]["type"] = "hacked"
        tools.append({"name": "injected"})
        again = handle({"jsonrpc": "2.0", "id": 2,
                        "method": "tools/list"})["result"]["tools"]
        self.assertNotIn("injected", [t["name"] for t in again])
        self.assertEqual(
            again[0]["inputSchema"]["properties"]["term"]["type"],
            "string")

    def test_ecosystem_modes_is_deep_copy(self):
        result = call_tool("reelforge_ecosystem", {})
        result["modes"][1]["ask"].append("injected")
        result["modes"][1]["name"] = "hacked"
        self.assertNotIn("injected", ecosystem.MODES[1]["ask"])
        again = call_tool("reelforge_ecosystem", {})
        self.assertEqual(again["modes"][1]["name"],
                         "reference-plus-narration")


class RetakesSourceDurationTest(unittest.TestCase):
    EDL = {"segments": [{"start": 0, "end": 2}, {"start": 3, "end": 5}]}

    def test_forged_source_duration_refused_naming_field(self):
        for bad in ("x", math.nan, math.inf, True, 0, -1, None, 10 ** 400):
            with self.assertRaisesRegex(ValueError, "source_duration"):
                apply_retakes_to_edl(
                    {**self.EDL, "source_duration": bad},
                    {"removals": []})

    def test_absent_and_valid_source_duration(self):
        out = apply_retakes_to_edl(dict(self.EDL), {"removals": []})
        # v6.4.37 correction: segments 0-2 + 3-5 prove the source is
        # at least 5s (the 2-3s gap is cut source footage); asserting
        # source == edited (4s) fabricated a source shorter than its
        # own last segment end, which the present-value branch refuses.
        self.assertEqual(out["source_duration"], 5.0)
        self.assertEqual(out["edited_duration"], 4.0)
        out = apply_retakes_to_edl(
            {**self.EDL, "source_duration": 10}, {"removals": []})
        self.assertEqual(out["source_duration"], 10.0)
        self.assertEqual(out["removed_duration"], 0.0)  # no removals applied


class EscapeTest(unittest.TestCase):
    def test_ass_backslash_sequences_neutralized(self):
        dialogue = _dialogue(to_ass([Word(r"a\Nb\hc", 0, 1)]))
        text = _text_of(dialogue)
        self.assertIn("⧵N", text)
        self.assertIn("⧵H", text)  # captions upper-case the word
        self.assertNotIn("\\N", text)
        self.assertNotIn("\\h", text.lower().replace("⧵h", ""))

    def test_kinetic_backslash_sequences_neutralized(self):
        dialogue = _dialogue(kinetic_typography_ass(
            [Word(r"a\Nb", 0, 1)]))
        self.assertIn("⧵N", dialogue)
        self.assertNotIn("}A\\NB", dialogue)

    def test_srt_backslash_neutralized_not_noop(self):
        out = to_srt([Word(r"a\Nb\hc", 0, 1)])
        self.assertIn("⧵N", out)
        self.assertIn("⧵h", out)
        self.assertNotIn("\\N", out)
        self.assertNotIn("\\h", out)


class WindowsReservedTest(unittest.TestCase):
    def test_com0_lpt0_reserved(self):
        for name in ("COM0.mp4", "lpt0.mov", "folder/COM0.txt",
                     "LPT0", "com0"):
            with self.assertRaisesRegex(ValueError, "reserved"):
                validate_windows_output_path(name)
        # COM10/LPT10 are ordinary names.
        self.assertEqual(validate_windows_output_path("COM10.mp4"),
                         "COM10.mp4")


class CollectionCapTest(unittest.TestCase):
    def test_plan_keep_segments_caps_during_iteration(self):
        yielded = 0

        def endless():
            nonlocal yielded
            while True:
                yielded += 1
                yield Word("oi", yielded * 2.0, yielded * 2.0 + 1.0)

        with self.assertRaisesRegex(ValueError, "too many words"):
            plan_keep_segments(endless())
        self.assertEqual(yielded, MAX_WORDS + 1)

    def test_remap_words_segment_cap_and_overlap(self):
        many = [Segment(i * 2.0, i * 2.0 + 1.0)
                for i in range(MAX_SEGMENTS + 1)]
        with self.assertRaisesRegex(ValueError, "too many segments"):
            remap_words([Word("oi", 0, 1)], many)
        with self.assertRaisesRegex(ValueError, "overlap"):
            remap_words([Word("oi", 0, 1)],
                        [Segment(0, 5), Segment(3, 8)])
        # Adjacent segments are not overlap and still remap.
        out = remap_words([Word("oi", 4.5, 5.5)],
                          [Segment(0, 5), Segment(5, 10)])
        self.assertEqual(len(out), 1)


class CliDryRunTimeoutTest(unittest.TestCase):
    def test_render_timeout_with_dry_run_refused(self):
        for argv in (
                ["render", "a.mp4", "b.mp4", "--dry-run",
                 "--render-timeout", "60"],
                ["extract-audio", "a.mp4", "b.wav", "--dry-run",
                 "--render-timeout", "60"],
                ["cinema", "render", "--templates", "x", "--dry-run",
                 "--render-timeout", "60"]):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = cli_main(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("--render-timeout", stderr.getvalue())
            self.assertIn("--dry-run", stderr.getvalue())


class ImportHygieneTest(unittest.TestCase):
    def test_no_duplicate_or_unused_imports(self):
        for rel, forbidden in (("src/reelforge/retakes.py", None),
                               ("src/reelforge/cinema.py", "os")):
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            imported = [alias.name
                        for node in tree.body
                        if isinstance(node, ast.Import)
                        for alias in node.names]
            self.assertEqual(len(imported), len(set(imported)), rel)
            if forbidden:
                self.assertNotIn(forbidden, imported, rel)


if __name__ == "__main__":
    unittest.main()
