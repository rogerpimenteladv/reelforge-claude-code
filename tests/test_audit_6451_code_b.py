"""Guards for v6.4.51 code findings (audit loop 2026-12-20)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


class TestAtomicWriteAncestorLink(unittest.TestCase):
    def test_refuses_symlinked_parent(self):
        from reelforge.core import atomic_write_text
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"; real.mkdir()
            link = Path(tmp) / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                atomic_write_text("x", link / "out.json")
            self.assertFalse((real / "out.json").exists())

    def test_plain_write_still_works(self):
        from reelforge.core import atomic_write_text, dump_json
        with tempfile.TemporaryDirectory() as tmp:
            out = dump_json({"a": 1}, Path(tmp) / "sub" / "o.json")
            self.assertTrue(out.exists())


class TestReadBoundedPrecheck(unittest.TestCase):
    def test_symlink_refused(self):
        from reelforge.core import read_bounded_text
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.txt"; real.write_text("hi", encoding="utf-8")
            link = Path(tmp) / "link.txt"
            try:
                link.symlink_to(real)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                read_bounded_text(link)


class TestRunRenderAbsoluteFfmpeg(unittest.TestCase):
    def test_bare_name_replaced_by_validated_path(self):
        from reelforge import ffmpeg_tools
        seen = {}
        def fake_run(cmd, **kw):
            seen["cmd"] = cmd
            return mock.Mock(returncode=0)
        with mock.patch.object(ffmpeg_tools, "require_tool",
                               return_value="/opt/bin/ffmpeg"), \
             mock.patch.object(ffmpeg_tools.subprocess, "run", fake_run):
            ffmpeg_tools.run_render(["ffmpeg", "-version"])
        self.assertEqual(seen["cmd"][0], "/opt/bin/ffmpeg")


class TestVoiceJunctionGuard(unittest.TestCase):
    def test_uses_is_link_or_junction(self):
        src = (ROOT / "src/reelforge/voice.py").read_text(encoding="utf-8")
        self.assertIn("is_link_or_junction(_p)", src)
        self.assertNotIn("os.path.islink(_p)", src)


class TestDoctorCapabilities(unittest.TestCase):
    def test_tpad_and_color_checked(self):
        src = (ROOT / "src/reelforge/cli.py").read_text(encoding="utf-8")
        self.assertIn('"tpad": False, "color": False', src)
        self.assertIn('"null", "tpad", "color")', src)

    def test_doctor_run_is_capped_during_read(self):
        src = (ROOT / "src/reelforge/cli.py").read_text(encoding="utf-8")
        doctor = src.split("def cmd_doctor")[1].split("\ndef ")[0]
        self.assertIn("Popen", doctor)
        self.assertNotIn("capture_output=True", doctor)


class TestMcpDrainPeek(unittest.TestCase):
    def test_peek_before_select(self):
        src = (ROOT / "src/reelforge/mcp_server.py").read_text(encoding="utf-8")
        self.assertIn("buffer.peek(1)", src)


if __name__ == "__main__":
    unittest.main()
