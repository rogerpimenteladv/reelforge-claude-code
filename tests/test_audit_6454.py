"""v6.4.54 guards: approval CSP file:, Windows replace retry,
ecosystem install parity, consent window, doctor filter_complex,
scene CSP, installer redaction breadth, init probe path, plugin/
dashboard/docs surfaces."""
import argparse
import datetime
import io
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class ApprovalAndSceneCspTests(unittest.TestCase):
    def test_approval_csp_allows_relative_frames(self):
        from reelforge.qa import approval_sheet_html
        edl = {"segments": [{"index": 0, "start": 0.0, "end": 2.0}]}
        page = approval_sheet_html(edl, ["sheet-frames/cut-000.jpg"])
        self.assertIn("img-src data: file:", page)
        self.assertIn('src="sheet-frames/cut-000.jpg"', page)

    def test_scene_preview_has_csp(self):
        from reelforge.scenes import scene_library, scene_preview_html
        page = scene_preview_html(scene_library()[0])
        self.assertIn('http-equiv="Content-Security-Policy"', page)
        self.assertIn("default-src 'none'", page)


class ReplaceRetryTests(unittest.TestCase):
    def test_retries_transient_windows_lock(self):
        from reelforge import core
        calls = {"n": 0}

        def flaky(src, dst):
            calls["n"] += 1
            if calls["n"] < 3:
                raise PermissionError("locked")

        with mock.patch.object(core.sys, "platform", "win32"), \
                mock.patch.object(core.os, "replace", flaky), \
                mock.patch.object(core.time, "sleep") as sleep:
            core._replace_with_retry("a.tmp", "b.mp4")
        self.assertEqual(calls["n"], 3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],
                         [0.1, 0.2])

    def test_no_retry_off_windows_and_clear_error_when_stuck(self):
        from reelforge import core
        with mock.patch.object(core.sys, "platform", "linux"), \
                mock.patch.object(core.os, "replace",
                                  side_effect=PermissionError("x")), \
                mock.patch.object(core.time, "sleep") as sleep:
            with self.assertRaises(PermissionError):
                core._replace_with_retry("a", "b")
        sleep.assert_not_called()
        with mock.patch.object(core.sys, "platform", "win32"), \
                mock.patch.object(core.os, "replace",
                                  side_effect=PermissionError("x")), \
                mock.patch.object(core.time, "sleep"):
            with self.assertRaisesRegex(PermissionError, "locked"):
                core._replace_with_retry("a", "b.mp4")

    def test_all_replace_sites_use_helper(self):
        bare = re.compile(r"^\s+os\.replace\(", re.M)
        self.assertEqual(len(bare.findall(read("src/reelforge/core.py"))), 1)
        for rel in ("src/reelforge/ffmpeg_tools.py",
                    "src/reelforge/cli.py"):
            self.assertIsNone(bare.search(read(rel)), rel)
            self.assertIn("_replace_with_retry(", read(rel), rel)


class EcosystemInstallParityTests(unittest.TestCase):
    def test_joined_forms_verify_pin_and_disable_lfs(self):
        from reelforge.ecosystem import catalog
        for row in catalog():
            pin = row["pinned_commit"]
            for key in ("install_windows", "install_posix", "install"):
                cmd = row[key]
                self.assertIn(f"rev-parse {pin}^{{commit}}", cmd, key)
                self.assertLess(cmd.index("rev-parse " + pin),
                                cmd.index(" checkout " + pin), key)
                self.assertIn("-c filter.lfs.smudge= "
                              "-c filter.lfs.process=", cmd, key)
            self.assertIn("pin verify failed", row["install_windows"])


class ConsentWindowTests(unittest.TestCase):
    def _manifest(self, tmp):
        from reelforge.voice import consent_manifest
        sample = pathlib.Path(tmp) / "voice.wav"
        sample.write_bytes(b"RIFF....WAVEfmt ")
        return consent_manifest(speaker="Roger", owner="Roger",
                                purpose="own reels",
                                sample=str(sample)), str(sample)

    def test_issued_at_and_window_enforced(self):
        from reelforge.voice import validate_consent_manifest
        with tempfile.TemporaryDirectory() as tmp:
            manifest, sample = self._manifest(tmp)
            validate_consent_manifest(dict(manifest), sample=sample)
            now = datetime.datetime.now(datetime.timezone.utc)
            future = dict(manifest,
                          issued_at=(now + datetime.timedelta(days=2)).isoformat(),
                          expires_at=(now + datetime.timedelta(days=367)).isoformat())
            with self.assertRaisesRegex(ValueError, "issued_at is in the future"):
                validate_consent_manifest(future, sample=sample)
            stretched = dict(
                manifest,
                expires_at=(now + datetime.timedelta(days=400)).isoformat())
            with self.assertRaisesRegex(ValueError, "366 days"):
                validate_consent_manifest(stretched, sample=sample)
            for bad in (dict(manifest, issued_at="not-a-date"),
                        {k: v for k, v in manifest.items()
                         if k != "issued_at"}):
                with self.assertRaisesRegex(ValueError, "issued_at"):
                    validate_consent_manifest(bad, sample=sample)


class DoctorAndInitTests(unittest.TestCase):
    def test_capabilities_always_has_filter_complex(self):
        self.assertIn('"filter_complex": False',
                      read("src/reelforge/cli.py"))

    def test_init_probe_path_is_after_cd(self):
        from reelforge import cli
        with tempfile.TemporaryDirectory() as tmp:
            target = str(pathlib.Path(tmp) / "proj")
            out = io.StringIO()
            with redirect_stdout(out):
                cli.cmd_init(argparse.Namespace(directory=target,
                                                force=False))
            text = out.getvalue()
        self.assertIn("reelforge probe input/source.mp4", text)
        self.assertNotIn(f"probe {target}/input/source.mp4", text)


class InstallerRedactionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("sed"), "sed not available")
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_sed_redacts_four_secret_formats(self):
        exprs = re.findall(r"sed '(s#://[^']*)'", read("install.sh"))
        self.assertEqual(len(exprs), 14)
        cases = {
            "https://host/tok_x/simple": "https://host/***/simple",
            "user:pass@host/path": "***@host/path",
            "Bearer AAA111 Basic BBB222": "Bearer *** Basic ***",
            "https://user:p@ss@host/x?token=abc":
                "https://***@host/***",
            "https://pypi.org/simple": "https://pypi.org/simple",
        }
        for value, expected in cases.items():
            out = value
            for expr in exprs[:2]:
                out = subprocess.run(["sed", expr], input=out,
                                     capture_output=True, text=True,
                                     check=True).stdout
            self.assertEqual(out, expected, value)

    def test_powershell_redaction_patterns_present(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            for pattern in (r"'(?i)\b(Bearer|Basic)\s+\S+', '$1 ***'",
                            r"'([^:/])/tok[^\s/]*', '$1/***'",
                            r"'([^:/])/[^\s/]{8,}', '$1/***'",
                            r"'[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', "
                            r"'***@$1'"):
                # install.ps1 carries a third chain for the
                # pip-config hint summary (6.4.55).
                self.assertEqual(text.count(pattern),
                                 5 if rel == "install.ps1" else 3,
                                 (rel, pattern))


class SurfaceTests(unittest.TestCase):
    def test_caption_qa_preapproves_probe(self):
        # Superseded in 6.4.55 (security front): probe:* is an
        # arbitrary-path reader, so caption-qa no longer
        # pre-approves it; the scope note says so.
        skill = read(".claude/skills/caption-qa/SKILL.md")
        allowed = next(l for l in skill.splitlines()
                       if l.startswith("allowed-tools:"))
        self.assertNotIn("reelforge probe:*", allowed)
        self.assertIn("deliberately NOT pre-approved", skill)

    def test_dashboard_broll_single_edl_and_qa_captions(self):
        dash = read("docs/index.html")
        start = dash.index("lines.push(`reelforge broll plan")
        plan = dash[start:dash.index("\n", start)]
        self.assertEqual(plan.count("--edl"), 1, plan)
        self.assertIn("--edl ${edl}", plan)
        self.assertIn("qa --captions work/captions.ass", dash)
        self.assertIn("--captions work/captions.ass --caption-size", dash)

    def test_readme_mcp_enumeration_and_translation(self):
        en = read("README.md")
        self.assertIn("prompts search", en)
        self.assertIn("scenes search/show", en)
        self.assertIn("cinema\n  plan", en)
        self.assertNotIn("prompts list/show", en)
        pt = read("README.pt-BR.md")
        self.assertIn("prompts search", pt)
        self.assertIn("cenas search/show", pt)
        self.assertIn("plano cinema", pt)
        self.assertNotIn("bash form because", pt)
        self.assertIn("forma com bash porque", pt)

    def test_version_surfaces_current(self):
        for rel in ("pyproject.toml", "src/reelforge/__init__.py",
                    ".claude-plugin/plugin.json",
                    ".claude-plugin/marketplace.json", "install.ps1",
                    "install.sh", "README.md", "README.pt-BR.md",
                    "CLAUDE.md", "docs/FLOW.md", "docs/ROADMAP.md",
                    "docs/COMPARISON.md",
                    "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md",
                    "docs/index.html", ".claude/commands/doctor.md",
                    ".claude/commands/tracking.md"):
            text = read(rel)
            self.assertIn("6.4.67", text, rel)
            self.assertNotIn("6.4.53", text, rel)
        self.assertIn("dashboard v90", read("docs/index.html"))


if __name__ == "__main__":
    unittest.main()
