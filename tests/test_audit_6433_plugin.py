"""Guards for the v6.4.33 plugin/installer-front audit findings.

1. install.sh persisted only the pip scripts dir; the Homebrew
   prefix found via shellenv lived only in the installer session,
   so brew-installed ffmpeg/ffprobe vanished in new terminals.
2. install.sh created ~/.bash_profile even when only ~/.profile
   existed, shadowing it (bash reads the first of the three), and
   the fish PROFILE_NAME ignored an absolute XDG_CONFIG_HOME.
3. The winget no-scope retry verified ffmpeg only, never ffprobe.
4. PIP_REQUIRE_VIRTUALENV / PIP_USER / PYTHONNOUSERSITE inherited
   from the user broke all three installers with no diagnosis.
5. Agents with Edit had no Write, so they could not create the
   work/output files their scope already implied.
"""
import sys
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIP_ENV_VARS = ("PIP_REQUIRE_VIRTUALENV", "PIP_USER", "PYTHONNOUSERSITE")
PS_INSTALLERS = ("install.ps1", "scripts/windows/Setup-ReelForge.ps1")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class BrewPersistenceTest(unittest.TestCase):
    def setUp(self):
        self.sh = read("install.sh")

    def test_inherited_path_captured_before_find_brew_mutates_it(self):
        self.assertIn('INHERITED_PATH="$PATH"', self.sh)
        self.assertLess(self.sh.index('INHERITED_PATH="$PATH"'),
                        self.sh.index("\nfind_brew\n"))
        self.assertIn('BREW_BIN="$(dirname "$BREW")"', self.sh)

    def test_persist_decision_uses_inherited_path_not_session(self):
        # Superseded in 6.4.34: persistence keys on the exact shellenv
        # line (precedence), not inherited-PATH presence.
        self.assertNotIn('case ":$INHERITED_PATH:" in', self.sh)
        self.assertIn("BREW_PERSIST=1", self.sh)
        self.assertIn("s == line", self.sh)

    def test_shellenv_line_written_to_same_profile_idempotently(self):
        # POSIX and fish forms of the persisted shellenv eval.
        self.assertIn('BREW_LINE="eval \\"\\$(\'$BREW_ESCAPED\' shellenv)\\""',
                      self.sh)
        self.assertIn('BREW_LINE="\'$BREW_ESCAPED\' shellenv | source"',
                      self.sh)
        # Appended to the same $PROFILE as the scripts dir, only when
        # the exact shellenv line is absent (6.4.34: substring or
        # comment mentions no longer count as persisted).
        self.assertNotIn("index(s, bin)", self.sh)
        self.assertIn("s == line", self.sh)
        brew_append = self.sh.index("# Homebrew PATH (added by install.sh)")
        self.assertLess(self.sh.index('PROFILE="$HOME/.zprofile"'),
                        brew_append)
        self.assertIn('>> "$PROFILE"', self.sh[brew_append:brew_append + 200])

    def test_unpersistable_brew_is_incomplete_not_silent(self):
        self.assertIn("Homebrew prefix $BREW_BIN was not persisted",
                      self.sh)
        # Unknown shell and missing HOME both note it.
        self.assertGreaterEqual(
            self.sh.count("Homebrew prefix $BREW_BIN was not persisted"), 3)


class BashProfileChoiceTest(unittest.TestCase):
    def setUp(self):
        self.sh = read("install.sh")

    def test_existing_profile_not_shadowed(self):
        # Order: existing .bash_profile, then .bash_login, then an
        # existing .profile (append there), only then create
        # .bash_profile.
        order = [self.sh.index('if [ -f "$HOME/.bash_profile" ]'),
                 self.sh.index('elif [ -f "$HOME/.bash_login" ]'),
                 self.sh.index('elif [ -f "$HOME/.profile" ]'),
                 self.sh.index('PROFILE="$HOME/.profile"')]
        self.assertEqual(order, sorted(order))
        self.assertIn('PROFILE_NAME="~/.profile"', self.sh)

    def test_fish_profile_name_respects_absolute_xdg(self):
        self.assertIn(
            'PROFILE_NAME="$XDG_CONFIG_HOME/fish/config.fish"', self.sh)

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_profile_choice_behavior(self):
        start = self.sh.index("  LOGIN_SHELL=$(basename")
        end = self.sh.index("\n  esac", start) + len("\n  esac")
        snippet = self.sh[start:end] + '\necho "$PROFILE|$PROFILE_NAME"\n'
        with tempfile.TemporaryDirectory() as home:
            Path(home, ".profile").write_text("# mine\n", encoding="utf-8")
            env = dict(os.environ, HOME=home, SHELL="/bin/bash")
            out = subprocess.run(["sh", "-c", snippet], env=env,
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            # Only .profile exists: append there, never create a
            # shadowing .bash_profile.
            self.assertEqual(out.stdout.strip(),
                             f"{home}/.profile|~/.profile")
            xdg = os.path.join(home, "xdg")
            env = dict(os.environ, HOME=home, SHELL="/usr/bin/fish",
                       XDG_CONFIG_HOME=xdg)
            out = subprocess.run(["sh", "-c", snippet], env=env,
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(
                out.stdout.strip(),
                f"{xdg}/fish/config.fish|{xdg}/fish/config.fish")


class WingetRetryVerifiesBothTest(unittest.TestCase):
    def test_ffmpeg_and_ffprobe_both_gate_the_retry(self):
        for rel in PS_INSTALLERS:
            text = read(rel)
            self.assertIn(
                'Install-WithWinget "Gyan.FFmpeg" "FFmpeg" "user" '
                '@("ffmpeg", "ffprobe")', text, rel)
            block = text[text.index("function Install-WithWinget"):]
            block = block[:block.index("\nfunction ", 1)] \
                if "\nfunction " in block[1:] else block
            # Every named binary is executed; any failure clears
            # $verifyRuns, and the retry keys off that.
            self.assertIn("foreach ($verifyCommand in @($verifyCommand))",
                          block, rel)
            self.assertIn("Test-ToolRuns $verifyCommand $verifyArgs",
                          block, rel)
            self.assertIn("if (-not (Test-ToolRuns $verifyCommand "
                          "$verifyArgs)) { $verifyRuns = $false }",
                          block, rel)
            self.assertLess(block.index("foreach ($verifyCommand"),
                            block.index("-not $verifyRuns"), rel)


class PipEnvClearingTest(unittest.TestCase):
    def test_install_sh_clears_vars_for_every_pip_invocation(self):
        sh = read("install.sh")
        invocations = [line for line in sh.splitlines()
                       if '"$PY" -m pip' in line
                       or '"$PY" -m ensurepip' in line]
        # 6.4.34 consolidated pip calls into a helper (5 lines).
        self.assertGreaterEqual(len(invocations), 5)
        for line in invocations:
            self.assertIn("env -u ", line, line)
            for var in PIP_ENV_VARS:
                self.assertIn(f"-u {var}", line, line)
        # Cleared per-invocation only, never unset in the user shell.
        self.assertNotIn("unset PIP_REQUIRE_VIRTUALENV", sh)

    def test_ps_installers_save_clear_and_restore(self):
        for rel in PS_INSTALLERS:
            text = read(rel)
            self.assertIn("function Clear-InstallerPipEnv", text, rel)
            self.assertIn("function Restore-InstallerPipEnv($saved)",
                          text, rel)
            for var in PIP_ENV_VARS:
                self.assertIn(f'"{var}"', text, rel)
            # Exact restore: unset stays unset, set value returns.
            self.assertIn('Test-Path "Env:$name"', text, rel)
            self.assertIn('Remove-Item "Env:$name"', text, rel)
            self.assertIn('Set-Item "Env:$name" $saved[$name]', text, rel)
            # Restore also runs on throw paths (finally).
            self.assertRegex(
                text, r"finally \{\s*\n\s*Restore-InstallerPipEnv", rel)

    def test_ps_clear_wraps_only_the_pip_section(self):
        text = read("install.ps1")
        clear = text.index("$__reelforgeSavedPipEnv = Clear-InstallerPipEnv")
        # 6.4.34: body runs inside an invoked scriptblock (indented),
        # and clearing starts before the first Python probe.
        first_pip = text.index("$pipMajor = Get-PipMajor")
        last_pip = text.rindex("@pipArgs")
        restore = text.rindex("Restore-InstallerPipEnv $__reelforgeSavedPipEnv")
        self.assertLess(clear, first_pip)
        self.assertLess(last_pip, restore)

        text = read("scripts/windows/Setup-ReelForge.ps1")
        clear = text.index("$savedPipEnv = Clear-InstallerPipEnv")
        first_pip = text.index('".venv\\Scripts\\python.exe" -m pip --version')
        last_pip = text.rindex("Invoke-PipRedacted @(")
        restore = text.index("Restore-InstallerPipEnv $savedPipEnv\n"
                             "    $savedPipEnv = $null")
        self.assertLess(clear, first_pip)
        self.assertLess(last_pip, restore)


class AgentWriteToolTest(unittest.TestCase):
    def test_edit_agents_can_also_write_work_and_output(self):
        for name in ("reelforge-editor", "cinema-director", "voice-clone"):
            text = read(f".claude/agents/{name}.md")
            tools = next(line for line in text.splitlines()
                         if line.startswith("tools:"))
            self.assertIn("Edit", tools, name)
            self.assertIn("Write", tools, name)
            self.assertIn("`Write(work/**)`", text, name)
            self.assertIn("`Write(output/**)`", text, name)
            self.assertIn("`Edit(work/**)`", text, name)
            self.assertIn("`Edit(output/**)`", text, name)


if __name__ == "__main__":
    unittest.main()
