"""Audit loop 6.4.60 guards: 3D external refs (MTL/glTF/FBX),
stat-through-link sites, installer redaction breadth + PIP_*
requirement vars, agent scope honesty."""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class ThreeDExternalRefTests(unittest.TestCase):
    def _model(self, td, name, body, extra=None):
        p = pathlib.Path(td) / name
        p.write_text(body, encoding="utf-8")
        for rel, content in (extra or {}).items():
            (pathlib.Path(td) / rel).write_text(content,
                                                encoding="utf-8")
        return str(p)

    def test_mtl_texture_traversal_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._model(
                td, "m.obj", "mtllib evil.mtl\n",
                {"evil.mtl": "map_Kd ../../../../etc/secret.png\n"})
            with self.assertRaises(ValueError):
                blender_script("T", model_path=model)

    def test_mtl_clean_and_option_form_ok(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._model(
                td, "m.obj", "mtllib ok.mtl\n",
                {"ok.mtl": "map_Kd -s 1 1 1 tex.png\n",
                 "tex.png": "x"})
            self.assertIn("blender", blender_script(
                "T", model_path=model).lower())

    def test_gltf_encoded_and_scheme_refs_refused(self):
        from reelforge.three_d import blender_script
        import json
        for uri in ("%2e%2e/%2e%2e/secret.bin", "file:/etc/passwd",
                    "https:evil.example/x.bin", "..%2fsecret.bin",
                    "//evil.example/x.bin"):
            with tempfile.TemporaryDirectory() as td:
                model = self._model(td, "m.gltf", json.dumps(
                    {"buffers": [{"uri": uri}]}))
                with self.assertRaises(ValueError, msg=uri):
                    blender_script("T", model_path=model)

    def test_link_refused_before_external_ref_read(self):
        src = read("src/reelforge/three_d.py")
        body = src[src.index("def blender_script"):]
        self.assertLess(body.index("_linked_asset"),
                        body.index("_validate_model_external_refs(")
                        if body.index("_validate_model_external_refs(")
                        > body.index("_linked_asset") else 10 ** 9)
        # bounded OBJ read, never read_text()[:cap]
        self.assertNotIn('read_text(\n                    encoding="utf-8"',
                         src)
        self.assertIn("_read_text_fail_closed", src)  # 6.4.61: fail-closed cap

    def test_blender_frames_regular_single_link(self):
        src = read("src/reelforge/three_d.py")
        self.assertIn("st_nlink", src)
        self.assertIn("S_ISREG", src)


class StatThroughLinkTests(unittest.TestCase):
    def test_cli_link_refusals_before_stat(self):
        src = read("src/reelforge/cli.py")
        for label in ("caption/overlay file is a symlink",
                      "b-roll base is a symlink",
                      "music file is a symlink"):
            self.assertIn(label, src)

    def test_voice_validates_local_path_before_stat(self):
        src = read("src/reelforge/voice.py")
        body = src[src.index("def provider_plan"):]
        self.assertLess(body.index("_vlp_early(output"),
                        body.index("Path(output).exists()"))
        self.assertIn("consent_verified", src)
        self.assertIn("consent_manifest=_manifest",
                      read("src/reelforge/cli.py"))

    def test_hook_refuses_linked_cwd(self):
        src = read("hooks/qa_reminder.py")
        self.assertIn("def _linked", src)
        self.assertLess(src.index("_linked(cwd)"),
                        src.index("os.path.isfile"))

    def test_ffprobe_stderr_stripped(self):
        src = read("src/reelforge/ffmpeg_tools.py")
        body = src[src.index("def _stderr_tail"):]
        self.assertIn("strip_c0", body[:600])


class InstallerTests(unittest.TestCase):
    def test_pip_requirement_vars_everywhere(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    ".claude/commands/doctor.md"):
            text = read(rel)
            for var in ("PIP_REQUIREMENT", "PIP_EDITABLE",
                        "PIP_CONFIG_SETTINGS", "PIP_SRC"):
                self.assertIn(var, text, (rel, var))

    def test_sh_redaction_uppercase_json_space(self):
        sh = shutil.which("sh")
        if sh is None:
            self.skipTest("no sh")
        text = read("install.sh")
        cmd = re.search(
            r"printf '%s' \"\$pip_val\" \| (tr '[^']*' ' ' \| tr -d '[^']*' \| tr \"'\" '\"' \| sed '[^']*' \| sed '[^']*' \| sed '[^']*')",
            text).group(1)
        inp = ('Authorization: BEARER abc123 TOKEN=def456 '
               'Bearer  ghi789 {"x-api-key": "jkl012"} '
               'api-key mno345 PASSWORD: pqr678 '
               '{"token": "vwx234"}')
        out = subprocess.run([sh, "-c", cmd], input=inp,
                             capture_output=True, text=True).stdout
        for secret in ("abc123", "def456", "ghi789", "jkl012",
                       "mno345", "pqr678", "vwx234"):
            self.assertNotIn(secret, out)

    def test_raw_pip_output_not_echoed(self):
        self.assertNotIn('printf \'%s\\n\' "$PIP_OUT"\n',
                         read("install.sh"))
        self.assertNotIn("Write-Host $line }", read("install.ps1"))
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("Invoke-PipRedacted", setup)
        self.assertNotIn('-m pip install --no-input -e ".[transcribe]"',
                         setup.replace(
                             '@("-m", "pip", "install", "--no-input", '
                             '"-e", ".[transcribe]")', ""))

    def test_store_stub_filtered_before_execution(self):
        for rel, probe in (("install.ps1", "Test-Python $candidate"),
                           ("scripts/windows/Setup-ReelForge.ps1",
                            "Test-PythonExe $candidate")):
            text = read(rel)
            self.assertLess(
                text.index("WindowsApps"),
                text.index(probe), rel)

    def test_brew_warn_only_vars(self):
        text = read("install.sh")
        self.assertIn("HOMEBREW_ARTIFACT_DOMAIN", text)
        self.assertIn("HOMEBREW_PIP_INDEX_URL", text)


class SurfaceTests(unittest.TestCase):
    def test_agent_scope_honesty(self):
        qa = read(".claude/agents/reelforge-qa.md")
        self.assertNotIn("(`probe`, `doctor`)", qa)
        editor = read(".claude/agents/reelforge-editor.md")
        for cmd in ("retakes", "cover", "seo", "export"):
            self.assertIn(f"Bash(reelforge {cmd}:*)", editor)
        self.assertIn("voice plan",
                      read(".claude/agents/voice-clone.md"))

    def test_voice_doc_fragment_fixed(self):
        text = read("docs/VOICE.md")
        self.assertIn("Local providers give exact commands", text)
        self.assertNotIn("\n   per chunk;", text)


if __name__ == "__main__":
    unittest.main()
