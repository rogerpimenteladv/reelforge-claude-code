"""Guards for the v6.4.22 plugin/installer audit findings."""
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = re.search(r'version = "([^"]+)"',
                    (ROOT / "pyproject.toml").read_text(encoding="utf-8")).group(1)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def load_hook():
    spec = importlib.util.spec_from_file_location(
        "qa_reminder_6422", ROOT / "hooks" / "qa_reminder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def hook_fires(command):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
        input=json.dumps({"tool_input": {"command": command},
                          "cwd": str(ROOT)}),
        capture_output=True, text=True, encoding="utf-8")
    return bool(proc.stdout.strip())


class TestInstallers6422(unittest.TestCase):
    def test_resolved_path_and_pinned_version_verified(self):
        ps = read("install.ps1")
        self.assertIn("$expectedExe = Join-Path $scripts \"reelforge.exe\"", ps)
        self.assertIn("$resolvedCmd.Source", ps)
        self.assertIn("shadowing it on PATH", ps)
        self.assertIn('& $expectedExe --version', ps)
        self.assertIn(f'$installedVersion -ne "{VERSION}"', ps)
        sh = read("install.sh")
        self.assertIn('EXPECTED="$SCRIPTS/reelforge"', sh)
        self.assertIn('RESOLVED="$(command -v reelforge', sh)
        self.assertIn('"$EXPECTED" --version', sh)
        self.assertIn(f'"$INSTALLED_VERSION" != "{VERSION}"', sh)

    def test_windows_path_prepended_segment_exact(self):
        ps = read("install.ps1")
        self.assertNotIn('-notlike "*$scripts*"', ps)
        self.assertIn("(@($scripts) + $restUserPath) -join", ps)
        self.assertIn("(@($scripts) + $restSessionPath) -join", ps)
        self.assertIn("Put $scripts first on your user PATH", ps)

    def test_virtualenv_python_wins_or_aborts(self):
        ps = read("install.ps1")
        self.assertIn('Join-Path $env:VIRTUAL_ENV "Scripts\\python.exe"', ps)
        self.assertIn("deactivate", ps)
        sh = read("install.sh")
        self.assertIn('PY="$VIRTUAL_ENV/bin/python"', sh)
        self.assertIn("deactivate", sh)
        # No --break-system-packages inside a venv.
        self.assertIn('if [ -n "$IN_VENV" ]; then PIP_BREAK=""', sh)

    def test_git_winget_user_scope_and_incomplete_exit(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn('"--scope", $scope', text, rel)
            self.assertIn('Install-WithWinget "Git.Git" "Git" "user" "git"',
                          text, rel)
            self.assertIn("INCOMPLETE", text, rel)
            self.assertIn("exit 2", text, rel)
        self.assertIn("INCOMPLETE INSTALL", read("install.sh"))
        self.assertIn("exit 2", read("install.sh"))

    def test_setup_checks_git_and_prefers_312_311(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn('$hasGit = Test-Tool "git"', setup)
        self.assertIn('"-3.12", "-3.11", "-3"', setup)
        self.assertIn('[version]"3.12"', setup)
        self.assertIn("newer than 3.12", setup)

    def test_git_ok_clt_only_for_apple_git(self):
        sh = read("install.sh")
        self.assertIn('if [ "$git_path" = "/usr/bin/git" ]', sh)
        self.assertIn("xcode-select -p", sh)

    def test_pip_upgraded_only_when_absent_or_old_ensurepip_propagated(self):
        for rel in ("install.ps1", "install.sh",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("ensurepip", text, rel)
            self.assertNotIn("ensurepip --upgrade >/dev/null 2>&1 || true",
                             text, rel)
            self.assertRegex(text, r"pipMajor -lt 23|PIP_MAJOR\" -lt 23",
                             rel)
        self.assertIn("ensurepip failed", read("install.ps1"))
        self.assertIn("ensurepip failed", read("install.sh"))

    def test_manual_pip_commands_clean_machine(self):
        for rel, extra in ((".claude/commands/doctor.md", "transcribe"),
                           (".claude/commands/tracking.md", "tracking")):
            text = read(rel)
            # Extra installs target the interpreter doctor reports,
            # never an assumed py -3.12/python3.12 (v6.4.41).
            self.assertIn("python_executable", text, rel)
            self.assertIn(
                f"'<python_executable>' -P -m pip install "
                f"'reelforge-claude-code[{extra}]=={VERSION}'", text, rel)
            self.assertNotIn("py -3.12 -m pip install", text, rel)
            self.assertNotIn("python3.12 -m pip install", text, rel)
            self.assertNotIn("py -3 -m pip", text, rel)
            self.assertNotIn("python3 -m pip", text, rel)
        self.assertIn(
            "$PY_SQ -P -m pip install "
            f"'reelforge-claude-code[transcribe]=={VERSION}'",
            read("install.sh"))

    def test_zprofile_commented_line_does_not_count(self):
        sh = read("install.sh")
        self.assertNotIn('grep -Fq "$EXPORT_LINE"', sh)
        self.assertIn('RF_LINE="$EXPORT_LINE" awk', sh)

    def test_render_example_requires_nonempty_output(self):
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertIn('(Get-Item -LiteralPath "output\\example-final.mp4").Length -le 0',
                      ps)

    def test_mcp_absolute_path_launchd_honest(self):
        self.assertIn("launchd", read(".codex/config.toml"))
        self.assertIn("absolute path", read(".codex/config.toml"))
        self.assertIn("launchd", read("install.sh"))
        self.assertIn('codex mcp add reelforge -- $EXPECTED_SQ mcp',
                      read("install.sh"))
        self.assertIn("launchd", read(".claude/commands/doctor.md"))

    def test_extras_have_ceilings(self):
        pyproject = read("pyproject.toml")
        self.assertIn('tracking = ["opencv-python>=4.8,<4.13"]', pyproject)
        self.assertIn('transcribe = ["faster-whisper>=1.0,<1.2"]', pyproject)


class TestAllowedTools6422(unittest.TestCase):
    def test_no_broad_reelforge_anywhere(self):
        for path in (ROOT / ".claude").rglob("*.md"):
            self.assertNotIn("Bash(reelforge:*)",
                             path.read_text(encoding="utf-8"), str(path))

    def test_studio_allowed_tools_complete(self):
        line = re.search(r"^allowed-tools:.*$",
                         read(".claude/commands/studio.md"), re.M).group(0)
        self.assertIn("Bash(reelforge doctor:*)", line)
        # probe/voice qa prompt since 6.4.53: wildcard path
        # readers bypass the scoped Read(input/**) boundary.
        self.assertNotIn("Bash(reelforge probe:*)", line)
        self.assertNotIn("Bash(reelforge voice qa:*)", line)
        # Writers prompt since 6.4.52 (wildcard cannot restrict -o).
        for sub in ("plan", "captions", "studio", "kinetic",
                    "motion", "qa", "title", "retakes", "cover",
                    "seo", "export"):
            self.assertNotIn(f"Bash(reelforge {sub}:*)", line, sub)
        # Mutating/render subcommands and voice consent/plan are
        # NOT pre-approved (prompt = consent gate, audit 6.4.52).
        for sub in ("extract-audio", "transcribe", "preview",
                    "render", "broll", "3d", "approval", "cinema",
                    "mix", "tracking"):
            self.assertNotIn(f"Bash(reelforge {sub}:*)", line, sub)
        self.assertNotIn("Bash(reelforge voice:*)", line)
        self.assertNotIn("Bash(reelforge voice plan:*)", line)

    def test_skills_and_agents_scoped_by_subcommand(self):
        for path in list((ROOT / ".claude/skills").glob("*/SKILL.md")) + \
                list((ROOT / ".claude/agents").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            # Every pre-approved Bash entry on the allowed-tools
            # line is scoped to a subcommand (or an exact read-only
            # form); skills with none left (probe removed 6.4.53)
            # simply prompt for everything.
            for line in text.splitlines():
                if line.startswith("allowed-tools:"):
                    for entry in re.findall(r"Bash\(([^)]+)\)", line):
                        self.assertRegex(
                            entry,
                            r"^reelforge [a-z0-9-]+( [a-z0-9-]+)?(:\*| --help)?$",
                            f"{path}: {entry}")
        # Ecosystem installs stay consent-gated: only catalog/onboard.
        for rel in (".claude/commands/onboard.md",
                    ".claude/commands/reference.md",
                    ".claude/commands/remake.md"):
            text = read(rel)
            self.assertIn("Bash(reelforge ecosystem catalog:*)", text, rel)
            self.assertIn("Bash(reelforge ecosystem onboard:*)", text, rel)
            self.assertNotIn("Bash(reelforge ecosystem:*)", text, rel)


class TestHook6422(unittest.TestCase):
    def test_split_is_quote_aware(self):
        mod = load_hook()
        self.assertEqual(
            mod._split_segments('echo "x; reelforge render y" && ls'),
            ['echo "x; reelforge render y" ', ' ls'])
        self.assertEqual(
            mod._split_segments("reelforge render 'a;b.mp4' out"),
            ["reelforge render 'a;b.mp4' out"])

    def test_quoted_mention_does_not_fire_real_render_does(self):
        self.assertFalse(hook_fires('echo "x; reelforge render y"'))
        self.assertFalse(hook_fires("echo 'reelforge render x'"))
        self.assertTrue(hook_fires('reelforge render "a;b.mp4" out.mp4'))
        self.assertTrue(hook_fires(
            'reelforge render "a;--dry-run" out.mp4'))
        self.assertTrue(hook_fires(
            '"C:\\\\tools\\\\reelforge.exe" render a.mp4 out.mp4'))
        self.assertFalse(hook_fires(
            "reelforge render a.mp4 out.mp4 --dry-run"))
        self.assertTrue(hook_fires(
            "reelforge render a.mp4 out.mp4 --dry-run; "
            "reelforge batch in out"))

    def test_matcher_covers_powershell_when_exposed(self):
        hooks = json.loads(read("hooks/hooks.json"))
        matcher = hooks["hooks"]["PostToolUse"][0]["matcher"]
        self.assertEqual(matcher, "Bash|PowerShell|mcp__.*reelforge.*")
        self.assertIn("Bash|PowerShell",
                      read(".claude/commands/doctor.md"))


if __name__ == "__main__":
    unittest.main()
