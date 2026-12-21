"""Guards for audit-loop v6.4.32 findings (6 fronts; CI red, publication clean)."""
import pathlib
import unittest

from reelforge.audio_mix import build_mix_command
from reelforge.broll import build_broll_command
from reelforge.core import Word, build_edl, words_from_data
from reelforge.ecosystem import MODES, onboard_plan
from reelforge.ffmpeg_tools import build_filter_graph
from reelforge.qa import approval_sheet_html, export_cmx3600, export_fcpxml, xml_escape
from reelforge.scenes import scene_preview_html
from reelforge.studio import studio_plan
from reelforge.tracking import crop_expression, crop_path

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class CodeGuards(unittest.TestCase):
    def test_edl_round_trip_fcpxml(self):
        edl = build_edl([Word("oi", 0.5, 2.0)], source="v.mp4")
        self.assertGreaterEqual(edl["source_duration"],
                                edl["segments"][-1]["end"])
        self.assertIn("<fcpxml", export_fcpxml(edl))

    def test_crop_holds_first_keyframe_and_dedupes(self):
        path = crop_path(
            [{"t": 5, "x": 0, "y": 0, "w": 100, "h": 100},
             {"t": 5, "x": 1500, "y": 0, "w": 100, "h": 100},
             {"t": 10, "x": 1500, "y": 0, "w": 100, "h": 100}],
            source_width=1920, source_height=1080)
        expr = crop_expression(path)
        self.assertIn("if(lt(t,5.000),272,", expr)
        self.assertNotIn("/0.001", expr)

    def test_windows_command_line_limit(self):
        plan = {"slots": [{"asset": f"a{i}.mp4", "start": i * 3,
                           "end": i * 3 + 2} for i in range(512)]}
        with self.assertRaisesRegex(ValueError, "Windows command-line"):
            build_broll_command("base.mp4", plan, "out.mp4")
        cues = [{"at": i * 0.1, "kind": "pop"} for i in range(512)]
        with self.assertRaisesRegex(ValueError, "Windows command-line"):
            build_mix_command("v.mp4", "o.mp4", music="m.mp3",
                              cues=cues, duration=100)

    def test_words_from_data_no_silent_drop(self):
        with self.assertRaisesRegex(ValueError, "neither words nor text"):
            words_from_data({"segments": [{"start": 0, "end": 1}]})
        words = words_from_data(
            {"words": [],
             "segments": [{"start": 0, "end": 1, "text": "ola mundo"}]})
        self.assertEqual([w.text for w in words], ["ola", "mundo"])
        with self.assertRaisesRegex(ValueError, "words must be a list"):
            words_from_data({"words": "bogus", "segments": []})

    def test_voice_text_and_script_rejected_in_source(self):
        self.assertIn("voice plan takes --text OR --script",
                      read("src/reelforge/cli.py"))

    def test_xml_escape_keeps_astral(self):
        self.assertEqual(xml_escape("a\U0001f600b"), "a\U0001f600b")

    def test_forged_field_caps(self):
        with self.assertRaises(ValueError):
            export_cmx3600({"source": "a" * 5000 + ".mp4",
                            "segments": [{"start": 0, "end": 1}]})
        with self.assertRaises(ValueError):
            approval_sheet_html({"segments": [{"start": 0, "end": 1}]},
                                ["f.jpg"], title="x" * 201)
        with self.assertRaises(ValueError):
            studio_plan([Word("oi", 0, 1)], title="x" * 201)
        with self.assertRaises(ValueError):
            scene_preview_html({"title": "x" * 201, "palette": "p",
                                "camera": "c", "seed": "abcd",
                                "duration": 6})

    def test_sub_ms_rejected(self):
        with self.assertRaisesRegex(ValueError, "below the"):
            build_filter_graph(progress_bar=True, edited_duration=0.0004)
        with self.assertRaises(ValueError):
            build_broll_command(
                "base.mp4",
                {"slots": [{"asset": "a.mp4", "start": 0.00049,
                            "end": 0.00051}]}, "out.mp4")

    def test_probe_ascii_digits(self):
        self.assertIn("isascii()", read("src/reelforge/ffmpeg_tools.py"))

    def test_mix_cue_kind_validated_with_path(self):
        with self.assertRaisesRegex(ValueError, "kind must be a known"):
            build_mix_command("v.mp4", "o.mp4",
                              cues=[{"at": 1, "path": "s.wav",
                                     "kind": "BOGUS"}])

    def test_ecosystem_qa_cap_and_scenes(self):
        for mode in (1, 2, 3):
            self.assertIn("max iterations", " ".join(MODES[mode]["flow"]))
        self.assertIn("768 scenes", " ".join(MODES[3]["ask"]))
        self.assertIn("max iterations", onboard_plan(1)["loop"])


class SurfaceGuards(unittest.TestCase):
    def test_docs_fixes(self):
        readme, pt = read("README.md"), read("README.pt-BR.md")
        for text in (readme, pt):
            self.assertIn("Git", text)
            self.assertIn("where.exe reelforge", text)
            self.assertNotIn("#64-#67", text)  # run range removed in 6.4.34 (goes stale)
            self.assertTrue("hardened workflows" in text
                            or "workflows endurecidos" in text)
            self.assertNotIn("currently red", text)
            self.assertNotIn("atualmente vermelho", text)
        self.assertIn("caption pack (the `reelforge seo` pack", readme)
        self.assertIn("install, then ecosystem, then the 3 modes",
                      read("AGENTS.md"))
        self.assertIn("depends on locally available fonts",
                      read("docs/MOTION-BROLL-3D.md"))
        self.assertNotIn("Companion connectors", read("docs/WORKFLOWS.md"))
        self.assertIn("verifica o Git", pt)

    def test_dashboard_fixes(self):
        html = read("docs/index.html")
        self.assertIn("detect/plan geram JSON revisável", html)
        self.assertIn("o primeiro em 00:00", html)
        self.assertIn("commit pinado de cada repositório, verificado em 2026-12-20", html)
        self.assertIn("copyFeedback", html)

    def test_plugin_fixes(self):
        agent = read(".claude/agents/reference-analyst.md")
        self.assertNotIn("skills: reelforge-claude-code:reference-superiority",
                         agent)
        self.assertIn("$global:LASTEXITCODE = 2", read("install.ps1"))
        install_sh = read("install.sh")
        self.assertIn('"$HOME/$ZDOTDIR/.zprofile"', install_sh)
        self.assertIn("trusted in Codex", install_sh)
        self.assertIn("project is trusted", read(".codex/config.toml"))
        self.assertIn('"pip"', read(".github/dependabot.yml"))
        # Snapshot publishing cannot set the executable bit on
        # GitHub (mode 100644), so the documented form is
        # `bash scripts/macos/render-example.sh`; guard the
        # shebang + documented bash invocation instead of X_OK,
        # which only held in the local tree and kept CI red.
        self.assertTrue(read("scripts/macos/render-example.sh")
                        .startswith("#!/usr/bin/env bash"))
        self.assertIn("bash scripts/macos/render-example.sh",
                      read("README.md"))


if __name__ == "__main__":
    unittest.main()
