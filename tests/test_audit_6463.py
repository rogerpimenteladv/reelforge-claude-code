"""Audit loop 6.4.64 guards: callout anchor off wide faces,
analyze span clamp, studio scene overlap, MCP surrogate id,
mtllib quoted traversal, ecosystem clone link refusal, Whisper
revision pin + HF endpoint hygiene, installer PATH-before-uname,
hook builtin PATH cleaning, redaction parity forms (suffix/plural/
session/Cookie header/quoted multi-word/tab), env denylist breadth
(RUBYOPT/GIT_TRACE/OPENSSL/SSLKEYLOGFILE/PYTHON_KEYRING_BACKEND),
Render-Example FFREPORT restore, MCP planted-binary disclosure."""
import json
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class CodeFixTests(unittest.TestCase):
    def test_callout_anchor_not_on_wide_face(self):
        from reelforge.tracking import callout_anchor
        # Face spans x 0..0.926: the old clamp put x=0.92 on the face.
        anchor = callout_anchor(
            {"t": 0, "x": 0, "y": 100, "w": 1000, "h": 500},
            source_width=1080, source_height=1920)
        self.assertGreater(anchor["y"], (100 + 500) / 1920)
        # Normal face keeps the right-side anchor.
        anchor = callout_anchor(
            {"t": 0, "x": 100, "y": 100, "w": 300, "h": 400},
            source_width=1080, source_height=1920)
        self.assertAlmostEqual(anchor["x"], 400 / 1080 + 0.06, places=3)
        # Face against the right edge anchors on the left.
        anchor = callout_anchor(
            {"t": 0, "x": 700, "y": 100, "w": 380, "h": 400},
            source_width=1080, source_height=1920)
        self.assertLess(anchor["x"], 700 / 1080)

    def test_analyze_edited_never_exceeds_span(self):
        from reelforge.core import Word, analyze_transcript
        result = analyze_transcript([Word("hi", 100.0, 100.2)])
        self.assertEqual(result["duration"], 0.2)
        self.assertLessEqual(result["estimated_edited_duration"], 0.2)
        result = analyze_transcript([Word("hi", 100.0, 101.0)])
        self.assertLessEqual(result["estimated_edited_duration"], 1.0)
        with self.assertRaises(ValueError):
            analyze_transcript([Word("hi", 100.0, 100.0005)])

    def test_studio_scenes_do_not_overlap(self):
        from reelforge.core import Word
        from reelforge.studio import studio_plan
        plan = studio_plan([
            Word("hello", 0.0, 10.0),
            Word("world again now please ok", 1.0, 2.0),
            Word("more words here today yes", 2.0, 3.0)])
        scenes = plan["scenes"]
        for first, second in zip(scenes, scenes[1:]):
            self.assertLessEqual(first["end"], second["start"])

    def test_mcp_surrogate_id_refused(self):
        from reelforge.mcp_server import handle
        response = handle({"jsonrpc": "2.0", "id": "\ud800",
                           "method": "ping"})
        self.assertIsNone(response["id"])
        self.assertEqual(response["error"]["code"], -32600)
        # A valid id still echoes.
        response = handle({"jsonrpc": "2.0", "id": "ok",
                           "method": "ping"})
        self.assertEqual(response["id"], "ok")

    def test_mtllib_quoted_traversal_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = pathlib.Path(td) / "m.obj"
            model.write_text('mtllib "../my lib.mtl"\n',
                             encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(model))

    def test_mtllib_quoted_legit_name_read(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "my lib.mtl").write_text(
                "map_Kd ../../secret.png\n", encoding="utf-8")
            model = root / "m.obj"
            model.write_text('mtllib "my lib.mtl"\n', encoding="utf-8")
            # The quoted .mtl is actually read: its traversal map
            # is refused instead of passing unchecked.
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(model))

    def test_ecosystem_clone_refuses_planted_link(self):
        from reelforge.ecosystem import catalog
        for row in catalog():
            self.assertIn("test ! -L ../reelforge-companions",
                          row["install_commands"][0])
            self.assertIn("test ! -L", row["install_posix"])
            self.assertIn("LinkType", row["install_windows"])
            self.assertIn("symlink/junction", row["install_note"])

    def test_whisper_revision_and_hf_endpoint_hygiene(self):
        cli = read("src/reelforge/cli.py")
        self.assertIn('"--model-revision"', cli)
        self.assertIn("HF_ENDPOINT", cli)
        self.assertIn("HUGGINGFACE_HUB_ENDPOINT", cli)


class InstallerTests(unittest.TestCase):
    def test_install_sh_cleans_path_before_uname(self):
        sh = read("install.sh")
        self.assertLess(sh.index("_clean_path"), sh.index("uname -s"))
        self.assertIn("unset CDPATH", sh)
        self.assertIn("set +u", sh)

    def test_hook_path_cleaning_is_builtin_only(self):
        hook = json.loads(read("hooks/hooks.json"))
        command = hook["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        head = command.split("unset DYLD")[0]
        for external in ("tr ", "grep", "paste"):
            self.assertNotIn(external, head)
        self.assertIn("for _e in $PATH", head)

    def test_env_denylist_breadth(self):
        sh = read("install.sh")
        for name in ("RUBYOPT", "RUBYLIB", "GIT_TRACE",
                     "GIT_TRACE_PACKET", "GIT_TRACE_CURL",
                     "OPENSSL_CONF", "OPENSSL_MODULES",
                     "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND"):
            self.assertIn(name, sh, name)
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            for name in ("OPENSSL_CONF", "OPENSSL_MODULES",
                         "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND",
                         "GIT_TRACE", "GIT_TRACE_PACKET",
                         "GIT_TRACE_CURL"):
                # save + clear + restore/warn copies
                self.assertGreaterEqual(text.count(f'"{name}"'), 3,
                                        f"{rel} {name}")
        doctor = read(".claude/commands/doctor.md")
        for name in ("RUBYOPT", "GIT_TRACE", "planted"):
            self.assertIn(name, doctor, name)

    def test_sh_redaction_vectors(self):
        sh = read("install.sh")
        pipe = re.search(
            r"\$\(printf '%s' \"\$pip_val\" \| (.*?)\)\"", sh).group(1)
        vectors = {
            "secretKey=ABC123": "ABC123",
            "passwordHash=DEF456": "DEF456",
            "secrets=GHI789": "GHI789",
            "token2=JKL012": "JKL012",
            "credentials=MNO345": "MNO345",
            "cookies=PQR678": "PQR678",
            "Cookie: a=1; session=STU901": "STU901",
            'password="correct horse battery"': "horse",
            "Bearer\tVWX234": "VWX234",
            "session=YZA567": "YZA567",
        }
        for value, secret in vectors.items():
            script = ("pip_val='" + value.replace("'", "'\\''")
                      + f"'\nprintf '%s' \"$pip_val\" | {pipe}")
            out = subprocess.run(["sh", "-c", script],
                                 capture_output=True, text=True)
            self.assertNotIn(secret, out.stdout, value)

    def test_ps_redaction_forms(self):
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("credentials?|cookies?|session(?:id)?", text)
            self.assertIn(r"(cookies?\s*:\s*)", text)
            self.assertIn('"`t"', text)
            self.assertNotIn(r"-replace '[\x00-\x1f\x7f]', ''", text)

    def test_render_example_ffreport_restored(self):
        text = read("scripts/windows/Render-Example.ps1")
        self.assertEqual(text.count('"FFREPORT", "PYTHONHOME"'), 2)
        self.assertIn("-NoProfile -NonInteractive", text)
        # Removal happens after the save block, not before it.
        self.assertLess(text.index("$__rfPrevEnv = @{}"),
                        text.index("Remove-Item Env:FFREPORT"))

    def test_codex_config_planted_warning(self):
        self.assertIn("planted reelforge.exe",
                      read(".codex/config.toml"))


if __name__ == "__main__":
    unittest.main()
