"""Guards for the v6.4.23 plugin/installer audit findings."""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def tool_entries(path):
    text = path.read_text(encoding="utf-8")
    front = text.split("---")[1]
    m = re.search(r"^(?:allowed-tools|tools): (.+)$", front, re.M)
    return [e.strip() for e in m.group(1).split(", ")] if m else []


class TestPowerShellParity6423(unittest.TestCase):
    def test_every_bash_reelforge_entry_has_powershell_twin(self):
        # v6.4.31: agents use bare tool names + Scope note (their
        # specifiers never restricted anything); parity is checked
        # on commands/skills allowed-tools, agents in 6431 guards.
        files = (list((ROOT / ".claude/commands").glob("*.md"))
                 + list((ROOT / ".claude/skills").glob("*/SKILL.md")))
        self.assertEqual(len(files), 15 + 6)
        for path in files:
            entries = tool_entries(path)
            bash = {e[len("Bash("):-1] for e in entries
                    if e.startswith("Bash(reelforge ")}
            ps = {e[len("PowerShell("):-1] for e in entries
                  if e.startswith("PowerShell(reelforge ")}
            # Empty is fine since 6.4.53 (probe pre-approval
            # removed): everything prompts.
            self.assertEqual(bash, ps, str(path))
            self.assertNotIn("PowerShell(reelforge:*)", entries, str(path))

    def test_no_unrestricted_grep_in_agents(self):
        # Unrestricted Grep reads .env/credentials, bypassing scoped Read.
        for path in (ROOT / ".claude/agents").glob("*.md"):
            self.assertNotIn("Grep", tool_entries(path), str(path))
            self.assertIn("Read(input/**)",
                          path.read_text(encoding="utf-8"), str(path))
            self.assertNotIn("Glob", tool_entries(path), str(path))

    def test_agents_have_tools_their_body_promises(self):
        orch = (ROOT / ".claude/agents/orchestrator.md").read_text(
            encoding="utf-8")
        for sub in ("ecosystem catalog", "ecosystem onboard", "doctor"):
            self.assertIn(f"Bash(reelforge {sub}:*)", orch)
            self.assertIn(f"PowerShell(reelforge {sub}:*)", orch)
        self.assertNotIn("Bash(reelforge ecosystem:*)", orch)
        analyst = (ROOT / ".claude/agents/reference-analyst.md").read_text(
            encoding="utf-8")
        for sub in ("probe", "preview"):
            self.assertIn(f"Bash(reelforge {sub}:*)", analyst)
            self.assertIn(f"PowerShell(reelforge {sub}:*)", analyst)
        self.assertIn("skills: reelforge-claude-code:cinema-films",
                      read(".claude/agents/cinema-director.md"))
        self.assertIn("skills: reelforge-claude-code:video-editing",
                      read(".claude/agents/reelforge-editor.md"))


class TestInstallers6423(unittest.TestCase):
    def test_macos_mcp_absolute_and_reopen_not_promised(self):
        sh = read("install.sh")
        self.assertIn('claude mcp add --scope user reelforge -- $EXPECTED_SQ mcp', sh)
        self.assertIn('codex mcp add reelforge -- $EXPECTED_SQ mcp', sh)
        self.assertIn("reopening alone does", sh)
        self.assertIn("does not read ~/.zprofile", sh)
        self.assertNotIn("will not find it\n\"$\n", sh)

    def test_windows_reopen_warning(self):
        ps = read("install.ps1")
        self.assertIn("already open, close and REOPEN it now", ps)
        self.assertIn("does not inherit the new user PATH", ps)

    def test_windows_tools_validated_by_execution(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("function Test-ToolRuns", text, rel)
            self.assertIn('Test-ToolRuns "git" @("--version")', text, rel)
            self.assertIn("Test-ToolRuns $_ @(\"-version\")", text, rel)

        ps = read("install.ps1")
        self.assertIn('Test-ToolRuns "ffmpeg" @("-version")', ps)
        self.assertIn('Test-ToolRuns "ffprobe" @("-version")', ps)
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn('$versionArgs = if ($Name -in @("ffmpeg", "ffprobe"))',
                      setup)
        self.assertIn("Test-ToolRuns $Name $versionArgs", setup)

    def test_setup_check_mode_requires_reelforge_in_venv(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn('".venv\\Scripts\\reelforge.exe"', setup)
        self.assertIn("& $venvReelforge --version", setup)
        self.assertIn("$hasReelforge", setup)
        self.assertIn("and $hasReelforge", setup)
        self.assertIn("Prerequisites are installed, but ReelForge itself "
                      "is not installed in .venv yet", setup)

    def test_doctor_failure_keeps_instructions_and_incomplete(self):
        sh = read("install.sh")
        self.assertIn('"$EXPECTED" doctor </dev/null || DOCTOR_EXIT=$?', sh)
        self.assertNotIn('\n"$EXPECTED" doctor\n', sh)
        self.assertIn('note_incomplete "reelforge doctor failed', sh)
        # Instructions print after the doctor call, before INCOMPLETE exit.
        self.assertLess(sh.index("DOCTOR_EXIT=$?"),
                        sh.rindex("/plugin marketplace add"))
        self.assertLess(sh.rindex("/plugin marketplace add"),
                        sh.rindex("INCOMPLETE INSTALL"))  # 6.4.34 pip_fail helper mentions it earlier
        ps = read("install.ps1")
        self.assertIn("$doctorExit = $LASTEXITCODE", ps)
        self.assertNotIn('Assert-LastExit "reelforge doctor"', ps)
        self.assertIn('$incomplete += "reelforge doctor failed', ps)
        self.assertLess(ps.index("$doctorExit = $LASTEXITCODE"),
                        ps.rindex("/plugin marketplace add"))
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("$doctorExit = $LASTEXITCODE", setup)
        self.assertNotIn('Assert-LastExit "reelforge doctor"', setup)
        self.assertIn('$incomplete += "reelforge doctor failed', setup)
        self.assertLess(setup.index("$doctorExit = $LASTEXITCODE"),
                        setup.index("Done. The CLI lives in"))

    def test_install_ps1_detects_venv_python_on_path(self):
        ps = read("install.ps1")
        self.assertIn("sys.prefix != sys.base_prefix", ps)
        self.assertIn("$isVenv = $true", ps)
        self.assertIn('if (-not $isVenv) { $pipArgs += "--user" }', ps)
        self.assertIn("if ($isVenv) {", ps)
        self.assertNotIn('if (-not $env:VIRTUAL_ENV) { $pipArgs', ps)

    def test_setup_venv_removal_junction_safe(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("LinkType", setup)
        self.assertIn("ReparsePoint", setup)
        self.assertIn("[System.IO.Directory]::Delete($venvItem.FullName, $false)",
                      setup)
        self.assertIn("refusing to delete recursively through them", setup)
        # The recursive delete only remains behind the link checks.
        self.assertLess(setup.index("LinkType"),
                        setup.index('Remove-Item -Recurse -Force ".venv"'))

    def test_brew_install_failures_actionable(self):
        sh = read("install.sh")
        self.assertIn('"$BREW" install python@3.12 </dev/null || {', sh)
        self.assertIn('"$BREW" install ffmpeg </dev/null || {', sh)
        self.assertIn("brew doctor", sh)

    def test_render_example_checks_ffprobe_too(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn("command -v ffmpeg", sh)
        self.assertIn("command -v ffprobe", sh)


class TestHookStdinBuffer6423(unittest.TestCase):
    def test_stdin_buffered_for_fallback_interpreter(self):
        hooks = json.loads(read("hooks/hooks.json"))
        cmd = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertIn("IN=$(head -c 1000001)", cmd)
        self.assertEqual(cmd.count("printf '%s' \"$IN\" |"), 2)

    @unittest.skipUnless(os.name == "posix", "shell hook simulation")
    def test_fallback_gets_payload_when_py_consumes_and_fails(self):
        hooks = json.loads(read("hooks/hooks.json"))
        cmd = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        payload = json.dumps(
            {"tool_input": {"command": "reelforge render a.mp4 out.mp4"},
             "cwd": str(ROOT)})
        with tempfile.TemporaryDirectory() as tmp:
            fake_py = pathlib.Path(tmp) / "py"
            fake_py.write_text("#!/bin/sh\ncat >/dev/null\nexit 1\n",
                               encoding="utf-8")
            fake_py.chmod(0o755)
            # python3 symlink outside /usr/bin so the CLT-stub guard in
            # the hook does not skip it on this Linux test host.
            os.symlink(sys.executable, pathlib.Path(tmp) / "python3")
            env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT),
                       PATH=tmp + os.pathsep + os.environ["PATH"])
            proc = subprocess.run(["sh", "-c", cmd], input=payload,
                                  capture_output=True, text=True,
                                  encoding="utf-8", env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("additionalContext", proc.stdout)


if __name__ == "__main__":
    unittest.main()
