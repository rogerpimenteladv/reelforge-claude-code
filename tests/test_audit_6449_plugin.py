"""Audit v6.4.49 (plugin/installers) textual guards."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TestAudit6449Plugin(unittest.TestCase):
    def test_install_ps1_refresh_before_probe_and_path_restore(self):
        text = read("install.ps1")
        self.assertLess(text.index("\n    Refresh-Path\n"),
                        text.index('Test-ToolRuns "git"'))
        for needle in ("$__reelforgePrevPathSet", "$__reelforgePrevPath",
                       "$__reelforgeSessionPrepend = $scripts"):
            self.assertIn(needle, text)

    def test_setup_refresh_before_check_probes_and_restore(self):
        text = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertLess(text.index("\nRefresh-Path\n"),
                        text.index('Test-Tool "python"'))
        self.assertIn("function Restore-OriginalPath", text)
        self.assertTrue(text.rstrip().endswith("Restore-OriginalPath\n}"))

    def test_render_examples_parity(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertLess(sh.index("unset PYTHONHOME PYTHONPATH"),
                        sh.index("command -v ffmpeg"))
        self.assertIn("export PYTHONSAFEPATH=1", sh)
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertLess(ps.index('"PYTHONHOME", "PYTHONPATH"'),
                        ps.index("Get-Command ffmpeg"))
        self.assertIn('$env:PYTHONSAFEPATH = "1"', ps)

    def test_install_sh_homebrew_vars(self):
        text = read("install.sh")
        for name in ("HOMEBREW_GIT_PATH", "HOMEBREW_CURL_PATH",
                     "HOMEBREW_CURLRC", "HOMEBREW_API_DOMAIN",
                     "HOMEBREW_BOTTLE_DOMAIN", "HOMEBREW_BREW_GIT_REMOTE",
                     "HOMEBREW_CORE_GIT_REMOTE"):
            self.assertIn(name, text)
        self.assertLess(
            text.index("unset HOMEBREW_GIT_PATH"),
            text.index("\nfind_brew\n"))

    def test_doctor_disclosure_complete(self):
        text = read(".claude/commands/doctor.md")
        for name in ("Refresh-Path", "PIP_NO_DEPS", "PIP_REQUIRE_VIRTUALENV",
                     "PIP_USER", "PIP_TARGET", "PIP_PREFIX", "PIP_ROOT",
                     "PYTHONNOUSERSITE", "PYTHONHOME", "PYTHONPATH",
                     "HOMEBREW_GIT_PATH", "HOMEBREW_API_DOMAIN"):
            self.assertIn(name, text)

    def test_allowed_tools_scope_honesty(self):
        files = sorted((ROOT / ".claude/commands").glob("*.md"))
        files += sorted((ROOT / ".claude/skills").glob("*/SKILL.md"))
        checked = 0
        for path in files:
            text = path.read_text(encoding="utf-8")
            if "allowed-tools:" in text:
                checked += 1
                # 6.4.55: the note must match the frontmatter --
                # wildcard note only where a :* wildcard exists,
                # exact-match note for --help-only, none-note
                # where no subcommand is pre-approved.
                allowed = next(l for l in text.splitlines()
                               if l.startswith("allowed-tools:"))
                if "Bash(" not in allowed and \
                        "PowerShell(" not in allowed:
                    self.assertIn("nenhum subcomando pré-aprovado",
                                  text, str(path))
                elif ":*" not in allowed:
                    self.assertIn("match exato, sem curinga",
                                  text, str(path))
                else:
                    self.assertIn(
                        "argumentos/caminhos NÃO restringidos",
                        text, str(path))
        self.assertGreater(checked, 0)

    def test_voice_help_preapproved(self):
        text = read(".claude/commands/voice.md")
        self.assertIn("Bash(reelforge voice --help)", text)
        self.assertIn("PowerShell(reelforge voice --help)", text)

    def test_hook_truncated_payload_still_reminds(self):
        payload = json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": "reelforge render in.mp4 out.mp4"},
            "tool_response": {"stdout": "x" * 1_100_000},
            "cwd": str(ROOT),
        }).encode("utf-8")
        self.assertGreater(len(payload), 1_000_000)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks/qa_reminder.py")],
            input=payload, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"truncated", proc.stdout)
        self.assertIn(b"render detected", proc.stdout)

    def test_no_crlf_or_bom(self):
        for rel in ("install.ps1", "install.sh",
                    "scripts/windows/Setup-ReelForge.ps1",
                    "scripts/windows/Render-Example.ps1",
                    "scripts/macos/render-example.sh",
                    "hooks/qa_reminder.py",
                    ".claude/commands/doctor.md",
                    ".claude/commands/voice.md"):
            data = (ROOT / rel).read_bytes()
            self.assertNotIn(b"\r\n", data, rel)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), rel)


if __name__ == "__main__":
    unittest.main()
