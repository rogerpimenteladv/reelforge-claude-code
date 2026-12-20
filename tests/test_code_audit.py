"""Regression tests for the 2026-12-18 audit-loop code findings."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import cli, distribute, mcp_server, qa, voice  # noqa: E402
from reelforge.broll import scan_catalog  # noqa: E402
from reelforge.core import Word, to_ass, to_srt, words_from_data  # noqa: E402
from reelforge.ffmpeg_tools import _escape_filter_path, _safe_input_path  # noqa: E402


class McpTests(unittest.TestCase):
    def test_cinema_plan_argument_order(self):
        plan = mcp_server.call_tool(
            "reelforge_cinema_plan",
            {"templates": ["logo-resolve"], "title": "Oi"})
        self.assertEqual(plan["title"], "Oi")
        self.assertEqual(len(plan["scenes"]), 1)

    def test_all_nine_tools_callable(self):
        calls = {
            "reelforge_prompts_search": {"term": "reel"},
            "reelforge_scenes_search": {"term": "gold"},
            "reelforge_scene_show": {"id": "logo-resolve"},
            "reelforge_benchmark": {},
            "reelforge_styles": {},
            "reelforge_stats": {},
            "reelforge_cinema_templates": {},
            "reelforge_ecosystem": {},
            "reelforge_cinema_plan": {"templates": ["logo-resolve"]},
        }
        # scene_show needs a real id; discover one from search
        found = mcp_server.call_tool("reelforge_scenes_search", {"term": "a"})
        if found["results"]:
            calls["reelforge_scene_show"] = {"id": found["results"][0]["id"]}
        for name, args in calls.items():
            with self.subTest(tool=name):
                self.assertIsNotNone(mcp_server.call_tool(name, args))

    def test_ping_and_bad_line(self):
        self.assertEqual(mcp_server.handle(
            {"jsonrpc": "2.0", "id": 1, "method": "ping"})["result"], {})
        self.assertEqual(mcp_server.handle("nope")["error"]["code"], -32600)
        proc = subprocess.run(
            [sys.executable, "-m", "reelforge", "mcp"],
            input="not json\n{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"ping\"}\n",
            capture_output=True, text=True, timeout=30,
            env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
                 "PATH": "/usr/bin:/bin"})
        lines = [json.loads(x) for x in proc.stdout.splitlines()]
        self.assertEqual(lines[0]["error"]["code"], -32700)
        self.assertEqual(lines[1]["result"], {})


class InitAndCliTests(unittest.TestCase):
    def test_init_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "CLAUDE.md").write_text("mine", encoding="utf-8")
            self.assertEqual(cli.main(["init", tmp]), 2)
            self.assertEqual(Path(tmp, "CLAUDE.md").read_text(encoding='utf-8'), "mine")
            self.assertEqual(cli.main(["init", tmp, "--force"]), 0)

    def test_numeric_validation(self):
        self.assertEqual(cli.main(["title", "Oi", "--duration", "-2"]), 2)
        with self.assertRaises(SystemExit):
            cli.build_parser().parse_args(
                ["plan", "x.json", "--max-gap", "nan"])
        with self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["scenes", "list", "--limit", "-1"])
        self.assertEqual(
            cli.main(["cinema", "plan", "--seconds", "0.2"]), 2)

    def test_missing_required_options_are_usage_errors(self):
        self.assertEqual(cli.main(["broll", "render"]), 2)
        self.assertEqual(cli.main(["tracking", "plan"]), 2)
        self.assertEqual(cli.main(["scenes", "export"]), 2)
        self.assertEqual(cli.main(["mix", "render", "-o", "x.mp4"]), 2)

    def test_dry_run_quoting_posix(self):
        quoted = cli._quote_cmd(["ffmpeg", "-i", "preço $HOME `id`.mp4"])
        self.assertIn("'", quoted)
        self.assertNotIn('"$HOME', quoted)


class EscapeTests(unittest.TestCase):
    def test_cover_ass_escapes(self):
        out = distribute.cover_ass("{\\pos}hack", "sub\nDialogue: evil")
        self.assertNotIn("{\\pos", out)
        self.assertEqual(sum(1 for l in out.splitlines() if l.startswith("Dialogue:")), 2)

    def test_font_validation(self):
        words = [Word("oi", 0.0, 0.5)]
        with self.assertRaises(ValueError):
            to_ass(words, font="Arial,999\nDialogue: evil")

    def test_srt_newline_collapsed(self):
        out = to_srt([Word("oi\n\n99\n00:00:00,000 --> x", 0.0, 1.0)])
        self.assertEqual(out.count("\n\n"), 0)  # no injected SRT block

    def test_filter_path_escapes(self):
        with self.assertRaises(ValueError):  # ADS colon refused
            _escape_filter_path("/tmp/leg'enda:x[1];a,b=c.ass")
        escaped = _escape_filter_path("/tmp/leg'enda[1];a,b=c.ass")
        self.assertIn("\\\\\\'", escaped)  # three backslashes before '
        self.assertNotIn("subtitles='", escaped)
        self.assertEqual(_safe_input_path("-estranho.mp4"), "./-estranho.mp4")

    def test_approval_sheet_escapes_index(self):
        edl = {"segments": [{"index": "<script>alert(1)</script>",
                             "start": 0.0, "end": 1.0}],
               "edited_duration": 1.0}
        out = qa.approval_sheet_html(edl, ["f.jpg"])
        self.assertNotIn("<script>alert", out)

    def test_fcpxml_escapes_source(self):
        edl = {"segments": [{"index": 0, "start": 0.0, "end": 1.0}],
               "edited_duration": 1.0, "source_duration": 2.0,
               "source": 'a&b#c.mp4'}
        out = qa.export_fcpxml(edl)
        self.assertIn("&amp;", out)
        self.assertNotIn('src="file:///', out)


class InputValidationTests(unittest.TestCase):
    def test_words_from_data(self):
        with self.assertRaises(ValueError):
            words_from_data({"words": [{"word": "oi", "end": 1.0}]})
        with self.assertRaises(ValueError):
            words_from_data({"words": ["oi"]})
        with self.assertRaises(ValueError):
            words_from_data({"words": [
                {"word": "oi", "start": float("nan"), "end": 1.0}]})

    def test_sidecar_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.mp4").write_bytes(b"x")
            Path(tmp, "a.mp4.json").write_text('["not", "dict"]')
            Path(tmp, "b.mp4").write_bytes(b"x")
            Path(tmp, "b.mp4.json").write_text('{"tags": "dinheiro"}')
            catalog = scan_catalog(tmp)
            self.assertTrue(all("sidecar_error" in a or a["tags"] == []
                                for a in catalog))

    def test_voice_requires_sample_and_quotes(self):
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample="", script="oi")
        with self.assertRaises(ValueError):
            voice.consent_manifest(speaker="a", owner="b", purpose="c",
                                   sample="")
        plan = voice.provider_plan(
            "xtts", sample="minha voz.wav",
            script='Ele disse "oi" $(touch /tmp/pwned).')
        command = plan["commands"][0]
        self.assertIn("'--text=Ele disse", command)  # whole text single-quoted
        self.assertIn("-y", plan["join_command"])


if __name__ == "__main__":
    unittest.main()
