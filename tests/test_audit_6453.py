"""v6.4.53 guards: doctor planted tool, voice ancestors,
tracking UNC-before-stat, caption legibility floor + QA measure."""
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reelforge.cli import _doctor_tool
from reelforge.core import Word, to_ass
from reelforge.qa import self_check
from reelforge.tracking import detect_faces_opencv
from reelforge.voice import provider_plan


class DoctorPlantedToolTests(unittest.TestCase):
    def test_cwd_binary_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "ffmpeg"
            fake.write_text("#!/bin/sh\necho planted\n",
                            encoding="utf-8")
            fake.chmod(0o755)
            old = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.dict(
                        os.environ, {"PATH": "." + os.pathsep + tmp}):
                    self.assertIsNone(_doctor_tool("ffmpeg"))
            finally:
                os.chdir(old)


class VoiceAncestorTests(unittest.TestCase):
    def test_all_ancestors_checked_both_platforms(self):
        plan = provider_plan("xtts", sample="v.wav", script="Oi.",
                             output="a/b/c/voice.wav")
        posix = plan["setup_commands_by_platform"]["posix"][0]
        for anc in ("[ -L a ]", "[ -L a/b ]", "[ -L a/b/c ]",
                    "[ -L a/b/c/voice.wav ]"):
            self.assertIn(anc, posix)
        win = plan["setup_commands_by_platform"]["windows"][0]
        for anc in ("'a'", r"'a\b'", r"'a\b\c'",
                    r"'a\b\c\voice.wav'"):
            self.assertIn(anc, win)


class TrackingUncTests(unittest.TestCase):
    def test_symlink_to_unc_refused_before_stat(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "clip.mp4"
            try:
                link.symlink_to(r"\\server\share\clip.mp4")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with mock.patch.object(
                    Path, "is_file",
                    side_effect=AssertionError("stat through link")):
                with self.assertRaises(ValueError):
                    detect_faces_opencv(str(link))


class CaptionFloorTests(unittest.TestCase):
    def test_long_card_wraps_at_48_not_39(self):
        words = [Word(w, i * 0.4, i * 0.4 + 0.35) for i, w in
                 enumerate("REVISAR ESSA CLÁUSULA HOJE MESMO".split())]
        ass = to_ass(words)
        style = next(l for l in ass.splitlines()
                     if l.startswith("Style:"))
        self.assertGreaterEqual(int(style.split(",")[2]), 48)
        self.assertTrue(all(int(m) >= 48
                            for m in re.findall(r"\\fs(\d+)", ass)))
        self.assertIn("\\N", ass)

    def test_qa_measures_generated_ass(self):
        bad = self_check(captions_ass="Style: ReelForge,Arial,39,x")
        check = next(c for c in bad["checks"]
                     if c["check"] == "caption size legible")
        self.assertFalse(check["pass"])
        self.assertIn("39", check["detail"])
        good = self_check(
            captions_ass="Style: ReelForge,Arial,64,x {\\fs48}")
        check = next(c for c in good["checks"]
                     if c["check"] == "caption size legible")
        self.assertTrue(check["pass"])


if __name__ == "__main__":
    unittest.main()


class Round6453ConsolidationTests(unittest.TestCase):
    """Guards for the 9-front consolidation fixes."""

    def test_safe_tool_refuses_planted_cwd_ffmpeg(self):
        from reelforge.ffmpeg_tools import safe_tool
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "ffmpeg"
            fake.write_text("#!/bin/sh\necho planted\n", encoding="utf-8")
            fake.chmod(0o755)
            old = os.getcwd(); os.chdir(tmp)
            try:
                with mock.patch.dict(os.environ,
                                     {"PATH": "." + os.pathsep + tmp}):
                    self.assertEqual(safe_tool("ffmpeg"), "ffmpeg")
            finally:
                os.chdir(old)

    def test_distinct_refuses_link_to_unc_before_resolve(self):
        from reelforge.cli import _check_distinct
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "clip.mp4"
            try:
                link.symlink_to(r"\\server\share\clip.mp4")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with mock.patch.object(
                    Path, "resolve",
                    side_effect=AssertionError("resolve through link")):
                with self.assertRaises(ValueError):
                    _check_distinct(str(link), str(Path(tmp) / "out.mp4"))

    def test_qa_caption_playres_normalized_and_comment_ignored(self):
        wide = self_check(captions_ass=(
            "PlayResX: 2160\nStyle: ReelForge,Arial,64,x\n"
            "Dialogue: 0,0:00:00.00,0:00:01.00,ReelForge,,0,0,0,,OI"))
        check = next(c for c in wide["checks"]
                     if c["check"] == "caption size legible")
        self.assertFalse(check["pass"])  # 64 at 2160 wide = 32 at 1080
        commented = self_check(captions_ass=(
            "PlayResX: 1080\n; \\fs12 example\n"
            "Style: ReelForge,Arial,64.0,x"))
        check = next(c for c in commented["checks"]
                     if c["check"] == "caption size legible")
        self.assertTrue(check["pass"])

    def test_single_long_word_keeps_caption_floor(self):
        words = [Word("INCONSTITUCIONALISSIMAMENTE", 0.0, 0.9)]
        ass = to_ass(words)
        self.assertTrue(all(int(m) >= 48
                            for m in re.findall(r"\\fs(\d+)", ass)))
        self.assertIn("\\N", ass)

    def test_build_edl_source_duration_covers_segment_end(self):
        from reelforge.core import build_edl
        edl = build_edl([Word("oi", 0, 1.2345)], source="in.mp4",
                        duration=1.2345, padding=0)
        self.assertGreaterEqual(edl["source_duration"],
                                edl["segments"][-1]["end"])

    def test_voice_setup_is_single_chained_command(self):
        plan = provider_plan("xtts", sample="v.wav", script="Oi.",
                             output="out/voice.wav")
        for platform in ("windows", "posix"):
            cmds = plan["setup_commands_by_platform"][platform]
            self.assertEqual(len(cmds), 1, platform)
            self.assertIn("voice-list.txt", cmds[0])

    def test_ecosystem_note_stop_on_error_and_hooks_guard(self):
        from reelforge.ecosystem import catalog
        row = catalog()[0]
        self.assertIn("STOP on any error", row["install_note"])
        self.assertTrue(any("core.hooksPath" in c
                            for c in row["install_commands"]))

    def test_install_sh_darwin_guard_and_gitattributes_lf(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn('uname -s', (root / "install.sh")
                      .read_text(encoding="utf-8"))
        self.assertIn("*.ps1 text eol=lf",
                      (root / ".gitattributes").read_text(encoding="utf-8"))

    def test_no_probe_or_voice_qa_preapproval(self):
        root = Path(__file__).resolve().parents[1]
        for folder in ("commands", "skills"):
            for path in (root / ".claude" / folder).rglob("*.md"):
                text = path.read_text(encoding="utf-8")
                # 6.4.54 exception: caption-qa scope note promises
                # probe+doctor, so that one skill pre-approves probe.
                if path.as_posix().endswith(
                        "skills/caption-qa/SKILL.md"):
                    self.assertIn("reelforge probe:*", text, str(path))
                else:
                    self.assertNotIn("reelforge probe:*", text, str(path))
                self.assertNotIn("reelforge voice qa:*", text, str(path))


class LicenseExpressionTests(unittest.TestCase):
    def test_no_license_classifier_beside_expression(self):
        # PEP 639: license = "MIT" plus a License classifier makes
        # setuptools refuse to build (pip install -e . failed in
        # every CI job). The expression alone is the metadata.
        root = Path(__file__).resolve().parents[1]
        text = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('license = "MIT"', text)
        self.assertNotIn("License ::", text)
