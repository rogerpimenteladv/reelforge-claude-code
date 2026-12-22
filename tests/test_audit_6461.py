"""Audit loop 6.4.61 guards: GLB external refs, OBJ/MTL fail-closed
size cap, atomic_media_output linked ancestor, ASS font==size,
installer PIP_<option> denylist breadth, publish CI gate,
Python 3.14 CI matrix."""
import json
import pathlib
import struct
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def make_glb(doc):
    raw = json.dumps(doc).encode("utf-8")
    raw += b" " * (-len(raw) % 4)
    total = 12 + 8 + len(raw)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(raw), b"JSON") + raw)


class GlbExternalRefTests(unittest.TestCase):
    def _glb(self, td, doc):
        p = pathlib.Path(td) / "m.glb"
        p.write_bytes(make_glb(doc))
        return str(p)

    def test_glb_external_uris_refused(self):
        from reelforge.three_d import blender_script
        for doc in (
                {"images": [{"uri": "https://evil.example/x.png"}]},
                {"buffers": [{"uri": "../../../../etc/passwd"}]},
                {"images": [{"uri": "//evil.example/x.png"}]}):
            with tempfile.TemporaryDirectory() as td:
                with self.assertRaises(ValueError, msg=str(doc)):
                    blender_script("T", model_path=self._glb(td, doc))

    def test_glb_embedded_only_ok(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._glb(td, {"buffers": [{"byteLength": 16}],
                                    "images": [{"bufferView": 0}]})
            self.assertIn("blender",
                          blender_script("T", model_path=model).lower())

    def test_glb_malformed_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "m.glb"
            p.write_bytes(b"glTF" + b"\x02\x00\x00\x00" + b"junkjunk")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(p))


class ObjMtlFailClosedTests(unittest.TestCase):
    def test_ref_after_old_prefix_cap_refused(self):
        # Reference past the old 1M-char prefix must be seen now.
        from reelforge.three_d import blender_script
        pad = "# pad\n" * 200_000  # ~1.2M chars
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "m.obj"
            p.write_text(pad + "mtllib ../../../../etc/evil.mtl\n",
                          encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(p))

    def test_mtl_ref_after_old_prefix_cap_refused(self):
        from reelforge.three_d import blender_script
        pad = "# pad\n" * 200_000
        with tempfile.TemporaryDirectory() as td:
            (pathlib.Path(td) / "m.obj").write_text(
                "mtllib m.mtl\n", encoding="utf-8")
            (pathlib.Path(td) / "m.mtl").write_text(
                pad + "map_Kd ../../../../etc/passwd.png\n",
                encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_script(
                    "T", model_path=str(pathlib.Path(td) / "m.obj"))

    def test_oversized_obj_refused_not_prefix_validated(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "m.obj"
            p.write_text("# pad\n" * 1_400_000, encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(p))


class AtomicMediaLinkedAncestorTests(unittest.TestCase):
    def test_output_under_symlinked_dir_refused(self):
        from reelforge.ffmpeg_tools import atomic_media_output
        with tempfile.TemporaryDirectory() as td:
            real = pathlib.Path(td) / "real"
            real.mkdir()
            link = pathlib.Path(td) / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                with atomic_media_output(link / "out.mp4"):
                    pass
            self.assertEqual(list(real.iterdir()), [])

    def test_normal_output_still_works(self):
        from reelforge.ffmpeg_tools import atomic_media_output
        with tempfile.TemporaryDirectory() as td:
            target = pathlib.Path(td) / "out.mp4"
            with atomic_media_output(target) as tmp:
                tmp.write_bytes(b"video")
            self.assertEqual(target.read_bytes(), b"video")


class AssFontEqualsSizeTests(unittest.TestCase):
    def test_font_named_like_size_not_replaced(self):
        from reelforge.core import Word, to_ass
        words = [Word("uma", 0.0, 0.5), Word("palavra", 0.5, 1.0),
                 Word("bem", 1.0, 1.5), Word("comprida", 1.5, 2.0),
                 Word("demais", 2.0, 2.5), Word("aqui", 2.5, 3.0)]
        ass = to_ass(words, style="cinematic-gold", font="64")
        style = next(line for line in ass.splitlines()
                     if line.startswith("Style: ReelForge,"))
        fields = style.split(",")
        self.assertEqual(fields[1], "64")  # Fontname untouched
        self.assertNotEqual(fields[2], "64")  # Fontsize shrunk


class InstallerPipDenylistTests(unittest.TestCase):
    VARS = ["PIP_REPORT", "PIP_DRY_RUN", "PIP_PRE", "PIP_PYTHON",
            "PIP_PLATFORM", "PIP_ABI", "PIP_IMPLEMENTATION",
            "PIP_PYTHON_VERSION", "PIP_IGNORE_REQUIRES_PYTHON",
            "PIP_FORCE_REINSTALL", "PIP_IGNORE_INSTALLED",
            "PIP_UPGRADE", "PIP_UPGRADE_STRATEGY",
            "PIP_BREAK_SYSTEM_PACKAGES", "PIP_GLOBAL_OPTION",
            "PIP_INSTALL_OPTION", "PIP_KEYRING_PROVIDER",
            "PIP_VERBOSE", "PIP_QUIET", "PIP_TIMEOUT", "PIP_RETRIES",
            "PIP_NO_CACHE_DIR", "PIP_ROOT_USER_ACTION",
            "PIP_USE_FEATURE", "PIP_USE_DEPRECATED",
            "PIP_CHECK_BUILD_DEPENDENCIES", "PIP_HASH",
            "PIP_NO_INPUT", "PIP_ISOLATED", "PIP_NO_CLEAN",
            "PIP_COMPILE", "PIP_NO_WARN_CONFLICTS",
            "PIP_NO_WARN_SCRIPT_LOCATION", "PIP_PROGRESS_BAR",
            "PIP_DEBUG"]

    def test_every_installer_copy_covers_vars(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    ".claude/commands/doctor.md"):
            text = read(rel)
            for var in self.VARS:
                # warn + clear lists (doctor.md: disclosure only)
                self.assertGreaterEqual(
                    text.count(var), 1 if "doctor" in rel else 2,
                    f"{var} missing from a list in {rel}")


class WorkflowGateTests(unittest.TestCase):
    def test_publish_requires_green_ci_for_sha(self):
        text = read(".github/workflows/publish.yml")
        self.assertIn("Refuse to publish without green CI", text)
        self.assertIn("ci.yml/runs?head_sha=", text)
        self.assertIn("actions: read", text)
        # Gate runs before the build/publish steps.
        self.assertLess(text.index("green CI for this commit"),
                        text.index("Build sdist and wheel"))

    def test_ci_matrix_covers_python_314(self):
        text = read(".github/workflows/ci.yml")
        self.assertIn('"3.11", "3.12", "3.13", "3.14"', text)
        self.assertNotIn("pip install --upgrade pip", text)
        self.assertIn("retention-days: 7", text)


if __name__ == "__main__":
    unittest.main()
