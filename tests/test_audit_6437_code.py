"""Guards for audit-loop v6.4.37 code fixes.

The previous round's partial fixes broke legitimate flows: empty-path
validation fired on parser defaults ("" sentinel), a 16-scene cinema
cap refused the advertised 52-template default render, the b-roll
render argv cap also capped pure planning, _require_video rejected
probe dicts without has_video, dry-run b-roll demanded fetched assets,
mix probed the video before refusing a symlinked --sfx-dir, and the
voice Windows setup used Get-ChildItem -Include (matches nothing
without -Recurse), leaving stale chunks in place.
"""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import broll, cinema, cli, voice
from reelforge.core import Word


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class EmptyDefaultTests(unittest.TestCase):
    def test_absent_optional_paths_are_not_empty_flags(self):
        code, _, _ = run_main(["voice", "providers"])
        self.assertEqual(code, 0)
        code, _, err = run_main(["voice", "qa"])
        self.assertEqual(code, 2)
        self.assertIn("usage", err.lower())
        code, _, err = run_main(["3d", "blender", "Oi", "--duration", "40000"])
        self.assertEqual(code, 2)
        self.assertIn("blender", err)

    def test_explicit_empty_path_still_refused(self):
        for argv in (["voice", "qa", "--sample", ""],
                     ["3d", "shotlist", "Oi", "--model", ""],
                     ["3d", "shotlist", "Oi", "--hdri", ""]):
            code, _, err = run_main(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("must not be empty", err, argv)


class RequireVideoTests(unittest.TestCase):
    def test_absent_has_video_with_width_is_video(self):
        cli._require_video({"width": 1920, "height": 1080}, "in.mp4")

    def test_explicit_audio_only_still_refused(self):
        with self.assertRaises(ValueError):
            cli._require_video({"has_video": False, "width": 0}, "a.mp3")
        with self.assertRaises(ValueError):
            cli._require_video({"has_audio": True}, "a.mp3")


class CinemaDefaultTests(unittest.TestCase):
    def test_default_52_scene_render_graph_builds(self):
        plan = cinema.build_plan("REELFORGE", None, 3.0)
        self.assertEqual(len(plan["scenes"]), len(cinema.TEMPLATES))
        graph = cinema.ffmpeg_filtergraph(plan)
        self.assertIn("[out]", graph)

    def test_drawtext_escapes_percent_and_apostrophe_renders(self):
        escaped = cinema._escape_drawtext("L'Oréal: 50% off")
        self.assertIn(r"50\%", escaped)
        self.assertIn("L’Oréal", escaped)  # '\'' renders blank
        self.assertNotIn(r"'\''", escaped)


class BrollCapTests(unittest.TestCase):
    def test_planning_beyond_render_cap_warns_not_refuses(self):
        catalog = [{"path": "assets/a.mp4", "tokens": ["token"],
                    "license": "x"}]
        words = [Word("token agora", i * 8.0, i * 8.0 + 1)
                 for i in range(200)]
        plan = broll.plan_broll(words, catalog)
        self.assertGreater(len(plan["slots"]), broll.MAX_BROLL_SLOTS)
        self.assertTrue(any("Windows command-line" in w
                            for w in plan["warnings"]))

    def test_render_cap_message_names_windows_limit(self):
        plan = {"slots": [{"asset": f"a{i}.mp4", "start": i * 3,
                           "end": i * 3 + 2} for i in range(512)]}
        with self.assertRaisesRegex(ValueError, "Windows command-line limit"):
            broll.build_broll_command("base.mp4", plan, "out.mp4")

    def test_dry_run_previews_before_assets_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_file = Path(tmp) / "plan.json"
            plan_file.write_text(json.dumps({"mode": "pip", "slots": [
                {"start": 4.0, "end": 6.0, "mode": "pip",
                 "asset": "not-fetched-yet.mp4"}]}), encoding="utf-8")
            code, out, _ = run_main(
                ["broll", "render", "--plan", str(plan_file),
                 "--base", "base.mp4", "-o", "out.mp4",
                 "--mode", "split", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("1080:960", out)
            code, _, err = run_main(
                ["broll", "render", "--plan", str(plan_file),
                 "--base", "base.mp4", "-o", "out.mp4", "--mode", "split"])
            self.assertEqual(code, 2)  # real render still demands assets


class MixSymlinkOrderTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "symlink creation needs privilege")
    def test_explicit_symlinked_sfx_dir_refused_before_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real-sfx"
            real.mkdir()
            link = Path(tmp) / "sfx"
            link.symlink_to(real, target_is_directory=True)
            args = argparse.Namespace(
                action="render", video="missing.mp4", music=None,
                studio=None, sfx_dir=str(link), output="out.mp4",
                kind="whoosh", music_volume=0.32, dry_run=False)
            with mock.patch.object(cli, "probe",
                                   side_effect=AssertionError("probed!")):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    cli.cmd_mix(args)


class VoiceSetupTests(unittest.TestCase):
    def test_windows_setup_uses_filter_not_include(self):
        plan = voice.provider_plan("xtts", sample="voz.wav",
                                   script="Oi.", output="saida/voice.wav")
        windows = "\n".join(plan["setup_commands_by_platform"]["windows"])
        self.assertNotIn("-Include", windows)
        self.assertIn("Get-ChildItem -LiteralPath 'work' "
                      "-Filter 'voice-*.wav' -File", windows)
        self.assertIn("-Filter 'voice-*.mp3'", windows)
        posix = "\n".join(plan["setup_commands_by_platform"]["posix"])
        self.assertIn("find work -maxdepth 1 -type f "
                      "-name 'voice-*.wav' -delete", posix)


if __name__ == "__main__":
    unittest.main()
