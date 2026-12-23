"""v6.4.55 guards: symlink-chain UNC refusal, init cd quoting,
voice consent purpose/provider/cloud binding, OpenCV whitelist,
3D SRI, installer header redaction + fail-closed pin fallback,
probe pre-approval removal, scope-note honesty, docs/dashboard."""
import io
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class SymlinkChainUncTests(unittest.TestCase):
    def test_two_hop_chain_to_unc_refused(self):
        from reelforge.core import refuse_network_link
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            os.symlink("//server/share", root / "b")
            os.symlink("b", root / "a")
            with self.assertRaises(ValueError):
                refuse_network_link(root / "a" / "file.mp4")
            with self.assertRaises(ValueError):
                refuse_network_link(root / "b" / "file.mp4")

    def test_local_chain_still_allowed(self):
        from reelforge.core import refuse_network_link
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "real.mp4").touch()
            os.symlink("real.mp4", root / "c")
            os.symlink("c", root / "d")
            refuse_network_link(root / "d")  # must not raise


class InitQuotingTests(unittest.TestCase):
    def test_init_next_line_quotes_directory(self):
        from reelforge.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            target = str(pathlib.Path(tmp) / "meu vídeo; echo pwned")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["init", target])
            self.assertEqual(code, 0)
            nxt = next(l for l in out.getvalue().splitlines()
                       if l.startswith("Next:"))
            self.assertNotIn("cd " + target, nxt)
            self.assertIn("'", nxt)


class VoiceConsentBindingTests(unittest.TestCase):
    def _manifest(self, tmp, **kw):
        from reelforge.voice import consent_manifest
        sample = pathlib.Path(tmp) / "voz.wav"
        sample.write_bytes(b"RIFF")
        return consent_manifest(
            speaker="Roger", owner="Roger",
            purpose="conteúdo educativo", sample=str(sample), **kw), \
            str(sample)

    def test_purpose_mismatch_refused(self):
        from reelforge.voice import validate_consent_manifest
        with tempfile.TemporaryDirectory() as tmp:
            manifest, sample = self._manifest(tmp)
            validate_consent_manifest(
                manifest, sample=sample, provider="xtts",
                purpose="conteúdo educativo")
            with self.assertRaises(ValueError):
                validate_consent_manifest(
                    manifest, sample=sample, provider="xtts",
                    purpose="outra finalidade")
            with self.assertRaises(ValueError):
                validate_consent_manifest(
                    manifest, sample=sample, provider="xtts",
                    purpose="")

    def test_cloud_requires_allow_cloud(self):
        from reelforge.voice import validate_consent_manifest
        with tempfile.TemporaryDirectory() as tmp:
            manifest, sample = self._manifest(tmp)
            with self.assertRaises(ValueError):
                validate_consent_manifest(
                    manifest, sample=sample, provider="elevenlabs",
                    purpose="conteúdo educativo")
            manifest2, _ = self._manifest(
                tmp, providers=["elevenlabs"], cloud_processing=True)
            validate_consent_manifest(
                manifest2, sample=sample, provider="elevenlabs",
                purpose="conteúdo educativo")

    def test_recorded_provider_binds_plan(self):
        from reelforge.voice import validate_consent_manifest
        with tempfile.TemporaryDirectory() as tmp:
            manifest, sample = self._manifest(tmp, providers=["xtts"])
            with self.assertRaises(ValueError):
                validate_consent_manifest(
                    manifest, sample=sample, provider="f5",
                    purpose="conteúdo educativo")


class TrackingAndThreeDTests(unittest.TestCase):
    def test_opencv_capture_whitelist_env(self):
        src = read("src/reelforge/tracking.py")
        self.assertIn("OPENCV_FFMPEG_CAPTURE_OPTIONS", src)
        self.assertIn("protocol_whitelist;file", src)

    def test_three_page_has_sri_and_no_addons(self):
        from reelforge.three_d import three_scene_html
        page = three_scene_html("Título", "sub")
        self.assertIn('"integrity"', page)
        self.assertIn("sha384-", page)
        self.assertNotIn("three/addons/", page)


class InstallerTests(unittest.TestCase):
    def test_header_redaction_rules_present(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("[aA][uU][tT][hH]", text, rel) if rel == "install.sh" else self.assertIn("authorization", text.lower(), rel)
            self.assertIn("[aA][pP][iI]-[kK][eE][yY]", text) if rel == "install.sh" \
                else self.assertIn("x-api-key", text.lower(), rel)

    def test_sh_header_redaction_behavior(self):
        sh = read("install.sh")
        chains = re.findall(r"sed '([^']{200,})'", sh)[:3]
        self.assertEqual(len(chains), 3)
        out = subprocess.run(
            ["sh", "-c", " | ".join(f"sed '{c}'" for c in chains)],
            input="Authorization: token MARKERVALUE99\n"
                  "x-api-key: MARKERVALUE99\n",
            capture_output=True, text=True, timeout=30).stdout
        self.assertNotIn("MARKERVALUE99", out)

    def test_pin_fallback_fails_closed(self):
        for rel in ("install.sh", "install.ps1"):
            text = read(rel)
            self.assertIn("REELFORGE_ALLOW_LATEST", text, rel)
            self.assertIn("NOT falling back to latest", text, rel)

    def test_pip_config_hint_redacted(self):
        ps = read("install.ps1")
        self.assertIn("$pipRedirectShown", ps)
        self.assertNotIn("$($pipRedirectLines -join", ps)


class PluginSurfaceTests(unittest.TestCase):
    def test_no_probe_preapproval_anywhere(self):
        for folder in ("commands", "skills"):
            for path in (ROOT / ".claude" / folder).rglob("*.md"):
                allowed = next(
                    (l for l in path.read_text(encoding="utf-8")
                     .splitlines() if l.startswith("allowed-tools:")),
                    "")
                self.assertNotIn("reelforge probe:*", allowed,
                                 str(path))

    def test_hook_clears_loader_env(self):
        hook = read("hooks/hooks.json")
        for var in ("DYLD_INSERT_LIBRARIES",
                    "DYLD_FALLBACK_LIBRARY_PATH", "LD_PRELOAD"):
            self.assertIn(var, hook)
        sh = read("install.sh")
        self.assertIn("DYLD_FALLBACK_LIBRARY_PATH", sh)
        self.assertIn("LD_PRELOAD", sh)


class DocsDashboardTests(unittest.TestCase):
    def test_voice_docs_honest(self):
        voice = read("docs/VOICE.md")
        self.assertIn("CC-BY-NC-4.0", voice)
        self.assertNotIn("`pip install openvoice` per", voice)
        self.assertIn("--allow-cloud", voice)

    def test_claude_writers_list_complete(self):
        claude = read("CLAUDE.md")
        for writer in ("`init`", "`analyze -o`",
                       "`prompts-export -o`", "`benchmark -o`"):
            self.assertIn(writer, claude)

    def test_dashboard_qa_prompt_and_en_pause(self):
        dash = read("docs/index.html")
        self.assertIn("passe --edl ${edl} --analysis "
                      "work/analysis.json --captions "
                      "work/captions.ass", dash)
        self.assertIn("captions are measured by QA", dash)
        self.assertNotIn("approval/QA does not read the ASS", dash)
        self.assertIn("descomente também a próxima linha", dash)


if __name__ == "__main__":
    unittest.main()
