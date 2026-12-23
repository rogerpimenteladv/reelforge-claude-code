"""Audit loop 6.4.64 guards: broll hook protection with transcript
offset, preview/approval seek clamped to the last frame start,
Blender stale-frame cleanup, FBX non-ASCII/UTF-16 traversal scan
(+ webp/ktx2/avif, drive-relative), voice refuse-network-link
before resolve, installer SHELLOPTS xtrace + BASH_ENV one-liner,
CLAUDE.md writer list includes batch."""
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class BrollHookOffsetTests(unittest.TestCase):
    def test_offset_transcript_hook_not_covered(self):
        from reelforge import broll
        from reelforge.core import Word
        catalog = [{"path": "a.mp4", "tokens": ["cidade"],
                    "license": "CC0"}]
        words = [Word("gancho forte", 100.0, 101.0),
                 Word("cidade noite", 104.0, 105.0)]
        plan = broll.plan_broll(words, catalog)
        self.assertTrue(plan["slots"])
        self.assertGreaterEqual(plan["slots"][0]["start"], 103.0)
        # Single phrase at an offset is the hook itself: no slot.
        plan = broll.plan_broll([Word("cidade noite", 100.0, 101.0)],
                                catalog)
        self.assertEqual(plan["slots"], [])


class LastFrameClampTests(unittest.TestCase):
    def test_clamp_to_last_frame_start(self):
        from reelforge.ffmpeg_tools import clamp_to_last_frame
        self.assertAlmostEqual(clamp_to_last_frame(0.999, 1.0, 5.0), 0.8)
        self.assertAlmostEqual(clamp_to_last_frame(0.5, 1.0, 5.0), 0.5)
        self.assertAlmostEqual(clamp_to_last_frame(9.99, 10.0, 30.0),
                               299 / 30)
        # Unknown duration/fps leaves the seek unchanged.
        self.assertEqual(clamp_to_last_frame(0.999, None, None), 0.999)
        self.assertEqual(clamp_to_last_frame(0.999, 1.0, None), 0.999)

    def test_preview_command_seek_is_clamped(self):
        from reelforge.ffmpeg_tools import preview_command
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "in.mp4"
            src.write_bytes(b"x")
            cmd = preview_command(src, pathlib.Path(tmp) / "f.png",
                                  at_seconds=0.999, duration=1.0,
                                  fps=5.0)
            self.assertIn("0.800000", cmd)


class BlenderStaleFrameTests(unittest.TestCase):
    def test_generated_script_removes_stale_frames(self):
        from reelforge.three_d import blender_script
        script = blender_script("T", frames=60)
        render_at = script.index('if "--render" in sys.argv:')
        unlink_at = script.index("os.unlink(_frame)")
        render_call = script.index("bpy.ops.render.render")
        self.assertLess(render_at, unlink_at)
        self.assertLess(unlink_at, render_call)
        # Only canonical frame_<digits>.png names are removed.
        self.assertIn('len(_digits) < 4', script)


class FbxNonAsciiScanTests(unittest.TestCase):
    def test_traversal_and_unc_with_non_ascii(self):
        from reelforge.three_d import _fbx_embedded_absolute_path as scan
        vectors = [
            "../sécret/tex.png",
            "../秘密/tex.png",
            "\\\\sérver\\share\\tex.png",
            "../secret/tex.webp",
            "../secret/tex.ktx2",
            "../secret/tex.avif",
            "C:seg\\tex.png",
            "C:ség\\tex.png",
        ]
        for vector in vectors:
            for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
                with self.subTest(vector=vector, encoding=encoding):
                    data = b"\x00" + vector.encode(encoding) + b"\x00"
                    self.assertTrue(scan(data))

    def test_relative_paths_still_allowed(self):
        from reelforge.three_d import _fbx_embedded_absolute_path as scan
        for vector in ("textures/sécret/tex.png",
                       "relative/path/tex.webp"):
            with self.subTest(vector=vector):
                self.assertFalse(scan(b"\x00" + vector.encode() + b"\x00"))


class VoiceNetworkLinkTests(unittest.TestCase):
    def test_provider_plan_refuses_unc_link_before_resolve(self):
        from reelforge import voice
        with tempfile.TemporaryDirectory() as tmp:
            link = pathlib.Path(tmp) / "voice.wav"
            try:
                link.symlink_to("//server/share/voice.wav")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "network/UNC"):
                voice.provider_plan(
                    sorted(voice.PROVIDERS)[0], sample=str(link),
                    script="olá", output=str(pathlib.Path(tmp) / "o.wav"))


class InstallerShellStateTests(unittest.TestCase):
    def test_xtrace_disabled_first(self):
        for rel in ("install.sh", "scripts/macos/render-example.sh"):
            lines = read(rel).splitlines()
            self.assertTrue(lines[0].startswith("#!"), rel)
            self.assertEqual(lines[1], "set +x +v", rel)
        hooks = json.loads(read("hooks/hooks.json"))
        command = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertTrue(command.startswith("set +x +u;"), command[:40])

    def test_mac_one_liner_drops_bash_env(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/index.html"):
            text = read(rel)
            self.assertIn("install.sh | env -u BASH_ENV -u ENV bash", text,
                          rel)
            self.assertNotIn("install.sh | bash", text, rel)


class DocsWriterListTests(unittest.TestCase):
    def test_batch_in_writer_enumeration(self):
        claude = read("CLAUDE.md")
        start = claude.index("Every subcommand that writes a")
        end = claude.index("is deliberately NOT", start)
        self.assertIn("`batch`", claude[start:end])


if __name__ == "__main__":
    unittest.main()
