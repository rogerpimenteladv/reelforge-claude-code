"""Guards for the v6.4.56 audit round (9-front fan-out)."""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class VoiceConsentStrictTests(unittest.TestCase):
    def test_cloud_processing_must_be_bool(self):
        from reelforge.voice import consent_manifest
        for bad in ("false", "no", 1, 0):
            with self.assertRaises(ValueError):
                consent_manifest(speaker="A", owner="B", purpose="reels",
                                 sample="x.wav", cloud_processing=bad)

    def test_providers_validated_at_creation(self):
        from reelforge.voice import consent_manifest
        for bad in ("elevenlabs", ["bogus"], [{"a": 1}], [1]):
            with self.assertRaises(ValueError):
                consent_manifest(speaker="A", owner="B", purpose="reels",
                                 sample="x.wav", providers=bad)

    def test_validate_refuses_unknown_provider(self):
        from reelforge.voice import consent_manifest, validate_consent_manifest
        manifest = consent_manifest(speaker="A", owner="B", purpose="reels",
                                    sample="x.wav")
        with self.assertRaises(ValueError):
            validate_consent_manifest(manifest, sample="x.wav",
                                      provider="desconhecido",
                                      purpose="reels")


class QaCaptionSizeTests(unittest.TestCase):
    def _qa(self, ass):
        from reelforge.qa import self_check
        return self_check(captions_ass=ass)

    def test_huge_fontsize_fails(self):
        ass = ("PlayResX: 1080\nStyle: X,Arial," + "9" * 400 + ",x\n")
        report = self._qa(ass)
        check = [c for c in report["checks"]
                 if c["check"] == "caption size legible"][0]
        self.assertFalse(check["pass"])

    def test_tiny_playresx_fails(self):
        ass = "PlayResX: 0.0000001\nStyle: X,Arial,10,x\n"
        report = self._qa(ass)
        check = [c for c in report["checks"]
                 if c["check"] == "caption size legible"][0]
        self.assertFalse(check["pass"])

    def test_normal_ass_still_passes(self):
        ass = "PlayResX: 1080\nStyle: X,Arial,64,x\n"
        report = self._qa(ass)
        check = [c for c in report["checks"]
                 if c["check"] == "caption size legible"][0]
        self.assertTrue(check["pass"])


class InitGitignoreTests(unittest.TestCase):
    def test_template_covers_env_and_media(self):
        cli = read("src/reelforge/cli.py")
        for line in (".env", "*.mp3", "*.flac", "*.ogg", "*.m4a",
                     "*.mkv", "*.webm", "consent.json"):
            self.assertIn(line, cli)


class HookUncTests(unittest.TestCase):
    def test_unc_cwd_never_stated(self):
        spec = importlib.util.spec_from_file_location(
            "qa_reminder", ROOT / "hooks" / "qa_reminder.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        calls = []
        real = module.os.path.isfile
        module.os.path.isfile = lambda p: calls.append(p) or real(p)
        try:
            msg = module._message("//server/share")
            msg2 = module._message("\\\\server\\share")
        finally:
            module.os.path.isfile = real
        self.assertIn("render detected", msg)
        self.assertIn("render detected", msg2)
        self.assertFalse(any("server" in str(c) for c in calls))


class InstallerTests(unittest.TestCase):
    def test_pip_no_index_and_log_everywhere(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    ".claude/commands/doctor.md"):
            text = read(rel)
            self.assertIn("PIP_NO_INDEX", text, rel)
            self.assertIn("PIP_LOG", text, rel)

    def test_bearer_redacted_before_authorization_sh(self):
        text = read("install.sh")
        self.assertLess(text.index("[bB][eE][aA][rR][eE][rR]"),
                        text.index("[aA][uU][tT][hH]"))
        self.assertIn("[pP][aA][sS][sS]", text)
        # BSD sed (macOS) BRE has no \| alternation: the chain
        # must stay one command per keyword or secrets leak there.
        import re as _re
        for _chain in _re.findall(r"sed '([^']{200,})'", text):
            self.assertNotIn(r"\|", _chain)
        self.assertIn("tr -d", text)

    def test_bearer_redacted_before_authorization_ps(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertLess(text.index("(Bearer|Basic)"),
                            text.index("(authorization|"), rel)
            self.assertIn(r"[\w-]*?(?:token|password|passwd|secret)[\w-]*",
                          text, rel)
            self.assertIn(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", text, rel)

    def test_install_sh_redaction_actually_masks(self):
        import re
        text = read("install.sh")
        cmd = re.search(
            r"printf '%s' \"\$pip_val\" \| (tr '[^']*' ' ' \| tr -d '[^']*' \| tr \"'\" '\"' \| sed '[^']*' \| sed '[^']*' \| sed '[^']*')",
            text).group(1)
        inp = ("AUTHORIZATION: basic AAA111 token=BBB222 "
               "password: CCC333 client_secret=DDD444 "
               "Bearer EEE555 x-api-key: FFF666")
        # install.sh only ever runs under sh; shell=True on Windows
        # is cmd.exe, where the single-quoted sed script is passed
        # literally and masking breaks (CI #99). Run through sh.
        import shutil
        sh = shutil.which("sh")
        if sh is None:
            self.skipTest("no sh available to run install.sh chain")
        out = subprocess.run([sh, "-c", cmd], input=inp,
                             capture_output=True, text=True).stdout
        for secret in ("AAA111", "BBB222", "CCC333", "DDD444",
                       "EEE555", "FFF666"):
            self.assertNotIn(secret, out)

    def test_doctor_md_fail_closed_and_dyld_list(self):
        text = read(".claude/commands/doctor.md")
        self.assertIn("fails closed", text)
        self.assertIn("REELFORGE_ALLOW_LATEST=1", text)
        for var in ("DYLD_FALLBACK_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH",
                    "DYLD_FALLBACK_FRAMEWORK_PATH", "LD_PRELOAD"):
            self.assertIn(var, text)

    def test_macos_render_example_dyld_parity(self):
        text = read("scripts/macos/render-example.sh")
        for var in ("DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH",
                    "DYLD_FALLBACK_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH",
                    "DYLD_FALLBACK_FRAMEWORK_PATH", "LD_PRELOAD"):
            self.assertIn(var, text)

    def test_install_sh_brew_prefix_guarded(self):
        text = read("install.sh")
        self.assertNotIn("$(brew --prefix", text)
        self.assertIn('"$BREW" --prefix ffmpeg-full', text)


class DashboardTests(unittest.TestCase):
    def test_prompt_plan_source_and_ps_lines_gated(self):
        text = read("docs/index.html")
        self.assertIn("plan com --source input/source.mp4", text)
        self.assertIn("...(ps?[`# (PowerShell:", text)


class ThreeDExternalRefsTests(unittest.TestCase):
    def test_gltf_external_uri_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as tmp:
            model = pathlib.Path(tmp) / "m.gltf"
            model.write_text(json.dumps(
                {"buffers": [{"uri": "https://example.com/x.bin"}]}),
                encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(model))

    def test_gltf_relative_uri_ok(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as tmp:
            model = pathlib.Path(tmp) / "m.gltf"
            model.write_text(json.dumps(
                {"buffers": [{"uri": "buffer.bin"}],
                 "images": [{"uri": "tex.png"}]}), encoding="utf-8")
            self.assertIn("import_scene.gltf",
                          blender_script("T", model_path=str(model)))


if __name__ == "__main__":
    unittest.main()
