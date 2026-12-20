"""Traps for the v6.4.30 docs/plugin/CI surface fixes.

Docs: README.pt-BR Claude section parity with EN (clean-machine step 1,
plugin step 2, engine step 3), no grafted Codex doctor sentence, and
the CINEMA render-scope qualifier. Plugin: winget retry decided by
execution, install.ps1 restores $ErrorActionPreference, hook reads
UTF-8 stdin, install.sh prefers the pinned-version reelforge, quoted
Machine PATH entries, render examples probe --version. CI: SHA-pinned
actions, persist-credentials off, constant publish concurrency,
top-level permissions {}, pinned build/twine, Dependabot, explicit
cache-dependency-path.
"""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _section(text, start, end=None):
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j]


class DocsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pt = _read("README.pt-BR.md")

    def test_clean_machine_paragraph_lives_in_claude_step1(self):
        claude = _section(self.pt, "## Instalar dentro do Claude Code",
                          "## Motor cinema")
        self.assertIn("1. **Máquina limpa primeiro**", claude)
        self.assertIn("[transcribe]", claude)
        # Step order: clean machine, plugin, engine.
        self.assertLess(claude.index("1. **Máquina limpa"),
                        claude.index("2. No Claude Code Desktop"))
        self.assertLess(claude.index("2. No Claude Code Desktop"),
                        claude.index("3. Se Python/FFmpeg"))
        # And it no longer sits orphaned after the pip section.
        pip = _section(self.pt, "### Já tem Python", "## Codex Desktop")
        self.assertNotIn("Máquina limpa primeiro", pip)

    def test_claude_step3_engine_transcribe_ffmpeg_doctor(self):
        claude = _section(self.pt, "## Instalar dentro do Claude Code",
                          "## Motor cinema")
        step3 = claude[claude.index("3. Se Python/FFmpeg"):]
        self.assertIn("pip install reelforge-claude-code", step3)
        self.assertIn('pip install "reelforge-claude-code[transcribe]"', step3)
        self.assertIn("FFmpeg/FFprobe", step3)
        self.assertIn("/reelforge-claude-code:doctor", step3)

    def test_codex_section_has_no_grafted_claude_doctor(self):
        codex = _section(self.pt, "## Codex Desktop", "## Fluxo completo")
        self.assertNotIn("/reelforge-claude-code:doctor", codex)
        self.assertIn("reelforge doctor", codex)

    def test_cinema_render_scope_qualifier(self):
        cinema = _read("docs/CINEMA.md")
        self.assertIn("animated gradient", cinema)
        self.assertIn("kinetic title per scene", cinema)
        self.assertRegex(cinema, r"[Ee]asing and camera moves live only in the\s+plan/player metadata")
        self.assertIn("canvas", cinema)
        self.assertIn("illustrative previews, not FFmpeg render output", cinema)
        self.assertNotIn("so\nThe agent", cinema)


class PluginTest(unittest.TestCase):
    def test_winget_retry_decided_by_execution(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = _read(rel)
            block = _section(text, "function Install-WithWinget",
                             "function Get-PythonVersion"
                             if "Setup" in rel else "function Test-ToolRuns")
            self.assertIn("Test-ToolRuns $verifyCommand", block, rel)
            self.assertIn("Get-RealPython", block, rel)
            self.assertNotIn(
                "-not (Get-Command $verifyCommand", block, rel)

    def test_install_ps1_restores_error_action_preference(self):
        text = _read("install.ps1")
        self.assertIn("$__reelforgePrevEAP = $ErrorActionPreference", text)
        # 6.4.34: body inside an invoked scriptblock; EAP restored in
        # its finally, scriptblock variable removed after invocation.
        self.assertIn('$ErrorActionPreference = "Stop"', text)
        self.assertIn("$ErrorActionPreference = $__reelforgePrevEAP", text)
        self.assertTrue(text.rstrip().endswith(
            "Remove-Variable __reelforgeInstaller -ErrorAction SilentlyContinue\n}"))

    def test_hook_reads_utf8_stdin_buffer(self):
        text = _read("hooks/qa_reminder.py")
        self.assertIn(
            'sys.stdin.buffer.read(1_000_001).decode("utf-8")', text)
        self.assertNotIn("json.load(sys.stdin)", text)

    def test_hook_handles_accented_utf8_payload(self):
        payload = json.dumps({
            "tool_input": {"command": "reelforge render vídeo-final.mp4"},
            "tool_response": {}, "cwd": str(ROOT),
        }, ensure_ascii=False).encode("utf-8")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
            input=payload, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(b"hookSpecificOutput", proc.stdout)

    def test_install_sh_prefers_pinned_version_candidate(self):
        text = _read("install.sh")
        version = re.search(r'(?m)^version = "([^"]+)"',
                            _read("pyproject.toml")).group(1)
        self.assertIn(f'PIN = "{version}"', text)
        self.assertIn('"--version"', text)
        self.assertIn("out.stdout.strip() == PIN", text)

    def test_machine_path_shadow_trims_quotes(self):
        text = _read("install.ps1")
        self.assertIn("$cleanEntry = $entry.Trim().Trim('\"')", text)
        self.assertIn("ExpandEnvironmentVariables($cleanEntry)", text)
        # 6.4.34: shadow comparison uses the EXPANDED entry.
        self.assertIn("(& $norm $expandedEntry)", text)

    def test_render_examples_probe_version(self):
        ps = _read("scripts/windows/Render-Example.ps1")
        self.assertIn("& $reelforge --version", ps)
        self.assertIn("not runnable", ps)
        sh = _read("scripts/macos/render-example.sh")
        self.assertIn('"$REELFORGE" --version', sh)
        self.assertIn("not runnable", sh)


class CiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ci = _read(".github/workflows/ci.yml")
        cls.publish = _read(".github/workflows/publish.yml")

    def test_actions_sha_pinned_with_version_comments(self):
        for text in (self.ci, self.publish):
            self.assertRegex(text, r"actions/checkout@[0-9a-f]{40} # v7\.\d+\.\d+")
            self.assertRegex(text, r"actions/setup-python@[0-9a-f]{40} # v7\.\d+\.\d+")
            self.assertNotIn("actions/checkout@v", text)
            self.assertNotIn("actions/setup-python@v", text)

    def test_every_checkout_drops_credentials(self):
        for text in (self.ci, self.publish):
            self.assertEqual(text.count("actions/checkout@"),
                             text.count("persist-credentials: false"))

    def test_publish_concurrency_constant_group(self):
        self.assertIn("group: publish-pypi", self.publish)
        self.assertNotIn("group: publish-${{", self.publish)
        self.assertIn("cancel-in-progress: false", self.publish)

    def test_publish_top_level_permissions_empty(self):
        self.assertRegex(self.publish, r"(?m)^permissions: \{\}$")
        # Job-level grant is untouched.
        self.assertIn("contents: read", self.publish)
        self.assertIn("id-token: write", self.publish)

    def test_build_and_twine_pinned(self):
        self.assertRegex(self.publish, r'"build==\d+\.\d+\.\d+"')
        self.assertRegex(self.publish, r'"twine==\d+\.\d+\.\d+"')

    def test_dependabot_github_actions_weekly(self):
        dep = _read(".github/dependabot.yml")
        self.assertIn('package-ecosystem: "github-actions"', dep)
        self.assertIn('interval: "weekly"', dep)

    def test_cache_dependency_path_explicit(self):
        self.assertEqual(self.ci.count("cache: pip"),
                         self.ci.count("cache-dependency-path: pyproject.toml"))


if __name__ == "__main__":
    unittest.main()
