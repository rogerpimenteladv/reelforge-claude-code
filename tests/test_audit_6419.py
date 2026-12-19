"""Audit loop v6.4.19: CI Python 3.11 syntax, false-success renders,
hardlink destruction, voice stereo/EOF, atomic writes, builder order,
installer probes, hook segments, docs/plugin honesty guards."""

import io
import json
import os
import struct
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from reelforge import cli, distribute, qa, voice
from reelforge.core import atomic_write_text, segments_from_edl, words_from_data
from reelforge.mcp_server import call_tool

ROOT = Path(__file__).resolve().parent.parent


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CiPython311Tests(unittest.TestCase):
    def test_no_pep701_nested_quote_fstrings(self):
        # f'...{'"': ...}...' is SyntaxError before Python 3.12; the CI
        # matrix includes 3.11 and requires-python says >=3.11.
        import re
        bad = re.compile(r"""f'[^'\n]*\{[^}\n]*'""")
        for path in list((ROOT / "src").rglob("*.py")) + \
                list((ROOT / "tests").glob("*.py")):
            for i, line in enumerate(path.read_text(encoding="utf-8")
                                     .splitlines(), 1):
                if line.lstrip().startswith('#'):
                    continue
                self.assertIsNone(bad.search(line),
                                  f"{path.name}:{i}: {line.strip()}")

    def test_fcpxml_drops_xml_control_chars(self):
        # v6.4.28: control chars in the source path are refused.
        with self.assertRaises(ValueError):
            qa.export_fcpxml({"source": "a\x01b.mp4",
                              "source_duration": 2,
                              "segments": [{"start": 0, "end": 1}]})
        edl = {"source": "ab.mp4", "source_duration": 2,
               "segments": [{"start": 0, "end": 1}]}
        xml = qa.export_fcpxml(edl)
        self.assertNotIn("\x01", xml)
        import xml.etree.ElementTree as ET
        ET.fromstring(xml)


class FalseSuccessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_render_edl_beyond_source_rejected(self):
        edl = self.tmp / "edl.json"
        edl.write_text(json.dumps({"segments": [{"start": 10, "end": 11}]}),
                       encoding="utf-8")
        info = {"duration": 2.0, "has_audio": True, "has_video": True,
                "width": 1080, "height": 1920}
        with mock.patch.object(cli, "probe", return_value=info):
            code, _, err = run_main(["render", "v.mp4", "o.mp4",
                                     "--edl", str(edl), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("beyond the source duration", err)

    def test_render_audio_only_source_rejected(self):
        info = {"duration": 2.0, "has_audio": True, "has_video": False,
                "width": None, "height": None}
        with mock.patch.object(cli, "probe", return_value=info):
            code, _, err = run_main(["render", "a.m4a", "o.mp4", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("no video stream", err)

    def test_render_missing_captions_rejected_even_dry_run(self):
        code, _, err = run_main(["render", "v.mp4", "o.mp4", "--captions",
                                 "missing.ass", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_verify_video_output_rejects_empty(self):
        with mock.patch.object(cli, "probe", return_value={
                "duration": 0.0, "has_video": False, "width": None}):
            with self.assertRaises(ValueError):
                cli._verify_video_output("o.mp4")

    def test_hardlink_output_equals_input(self):
        src = self.tmp / "orig.mp4"
        src.write_bytes(b"video")
        link = self.tmp / "hard.mp4"
        os.link(src, link)
        with self.assertRaises(ValueError):
            cli._check_distinct(src, link)

    def test_3d_and_voice_output_collisions(self):
        code, _, _ = run_main(["3d", "blender", "T", "--model", "m.glb",
                               "-o", "m.glb"])
        self.assertEqual(code, 2)
        sample = self.tmp / "s.wav"
        sample.write_bytes(b"x")
        code, _, _ = run_main(["voice", "plan", "--sample", str(sample),
                               "--text", "ola", "-o", "same.wav",
                               "--voice-output", "same.wav"])
        self.assertEqual(code, 2)

    def test_preview_validates_all_times_first(self):
        info = {"duration": 5.0, "has_video": True, "width": 100}
        with mock.patch.object(cli, "probe", return_value=info), \
             mock.patch.object(cli, "run_render") as render:
            code, _, _ = run_main(["preview", "v.mp4", "--times", "0.5,999",
                                   "--out-dir", str(self.tmp / "p")])
        self.assertEqual(code, 2)
        render.assert_not_called()

    def test_numeric_caps(self):
        code, _, _ = run_main(["render", "v.mp4", "o.mp4", "--fps",
                               "999999999", "--dry-run"])
        self.assertEqual(code, 2)
        code, _, _ = run_main(["mix", "render", "--video", "v.mp4",
                               "--music-volume", "1e308", "-o", "o.mp4",
                               "--dry-run"])
        self.assertEqual(code, 2)

    def test_cinema_templates_stripped(self):
        code, out, _ = run_main(["cinema", "plan", "--templates",
                                 "logo-resolve, color-morph", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["scenes"]), 2)


class VoiceAndTextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _wav(self, name, frames):
        path = self.tmp / name
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(16000)
            handle.writeframes(b"".join(
                struct.pack("<hh", left, right) for left, right in frames))
        return path

    def test_empty_wav_is_clean_error_not_traceback(self):
        empty = self.tmp / "empty.wav"
        empty.write_bytes(b"")
        code, _, err = run_main(["voice", "qa", "--sample", str(empty)])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_stereo_clipped_right_channel_detected(self):
        path = self._wav("st.wav", [(1000, 32767)] * (16000 * 8))
        report = voice.analyze_wav_sample(path)
        self.assertFalse(report["ready"])
        self.assertGreater(report["clipped_ratio"], 0.4)

    def test_atomic_write_surrogate_preserves_target(self):
        target = self.tmp / "out.ass"
        target.write_text("ORIGINAL", encoding="utf-8")
        with self.assertRaises(UnicodeEncodeError):
            atomic_write_text("bad \ud800x", target)
        self.assertEqual(target.read_text(encoding="utf-8"), "ORIGINAL")

    def test_bool_timings_rejected(self):
        with self.assertRaises(ValueError):
            words_from_data([{"word": "oi", "start": True, "end": 2}])
        with self.assertRaises(ValueError):
            segments_from_edl({"segments": [{"start": True, "end": 2}]})

    def test_cover_never_drops_words_silently(self):
        with self.assertRaises(ValueError):
            distribute.cover_ass(
                "um dois tres quatro cinco seis sete oito nove dez "
                "onze doze treze quatorze quinze dezesseis")
        with self.assertRaises(ValueError):
            distribute.cover_ass("   ")

    def test_seo_skeleton_has_five_hashtags(self):
        words = words_from_data([{"word": "dinheiro", "start": 0, "end": 1}])
        pack = distribute.seo_pack(words)
        self.assertEqual(len(pack["hashtags_exactly_5"]), 5)
        self.assertEqual(pack["caption_skeleton"].count("#"), 5)

    def test_mcp_required_arguments_enforced(self):
        with self.assertRaises(ValueError):
            call_tool("reelforge_prompts_search", {})
        with self.assertRaises(ValueError):
            call_tool("reelforge_cinema_plan", {"templates": []})


class SurfaceGuardTests(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_builder_sequence_is_coherent(self):
        html = self.read("docs/index.html")
        self.assertIn("edl-clean.json", html)
        self.assertNotIn("retakes work/transcript.json --edl work/edl.json "
                         "-o work/edl.json", html)
        self.assertIn("approval --source ${renderSource}", html)
        self.assertIn('renderSource="work/source.mp4"', html)
        self.assertNotIn("approval --source ${current}", html)
        self.assertIn("tracking render --source input/source.mp4", html)
        self.assertNotIn("tracking render --source ${current}", html)
        self.assertIn("reelforge-claude-code[tracking]", html)
        self.assertNotIn("18 filmes", html)
        self.assertIn("issues + PRs abertos", html)

    def test_docs_honesty(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/COMPARISON.md"):
            text = self.read(rel)
            self.assertNotIn("Every render can be printed", text)
            self.assertNotIn("Todo render pode ser exibido", text)
            self.assertNotIn("every render prints its exact", text)
        self.assertIn("/plugin marketplace add "
                      "rogerpimenteladv/reelforge-claude-code",
                      self.read("README.md"))
        self.assertIn("install.ps1", self.read("docs/FLOW.md"))
        self.assertIn("install.sh", self.read("docs/FLOW.md"))
        self.assertNotIn("never uploads", self.read(
            "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"))
        self.assertIn("minimum 6s", self.read("docs/VOICE.md"))

    def test_plugin_least_privilege_and_modes(self):
        for path in (ROOT / ".claude/commands").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("allowed-tools: Bash(reelforge:*), Read, Write",
                             text, path.name)
        for name in ("orchestrator", "reference-analyst"):
            text = self.read(f".claude/agents/{name}.md")
            self.assertNotIn("Write", text.split("---")[1], name)
        self.assertIn("--mode 2", self.read(".claude/commands/remake.md"))
        self.assertIn("mode 1", self.read(".claude/commands/reference.md"))
        self.assertIn("render input/source.mp4 output/final.mp4 --style",
                      self.read(".claude/commands/styles.md"))
        self.assertIn("reelforge retakes",
                      self.read(".claude/commands/tracking.md"))
        for path in (ROOT / ".claude/skills").glob("*/SKILL.md"):
            self.assertIn("allowed-tools:", path.read_text(encoding="utf-8"),
                          str(path))

    def test_installer_probes_and_pins(self):
        ps1 = self.read("install.ps1")
        self.assertIn('$ErrorActionPreference = "Continue"', ps1)
        self.assertIn("Git.Git", ps1)
        self.assertIn("codex mcp add reelforge", ps1)
        from reelforge import __version__
        self.assertIn(f"=={__version__}", ps1)
        setup = self.read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("Test-PythonExe", setup)
        sh = self.read("install.sh")
        self.assertIn("osx_framework_user", sh)
        self.assertIn("codex mcp add reelforge", sh)
        self.assertIn(f"=={__version__}", sh)
        hook = self.read("hooks/hooks.json")
        self.assertIn("WindowsApps", hook)
        self.assertIn("xcode-select", hook)


if __name__ == "__main__":
    unittest.main()
