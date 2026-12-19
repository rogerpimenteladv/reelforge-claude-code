"""Guards for the v6.4.28 audit-loop plugin/installer fixes."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TestInstallPs1_6428(unittest.TestCase):
    def test_exit_only_when_run_as_file(self):
        ps = read("install.ps1")
        self.assertIn("if ($PSCommandPath) { exit 2 }", ps)
        # No bare exit that would close an irm|iex session.
        for line in ps.splitlines():
            self.assertNotEqual(line.strip(), "exit 2")

    def test_user_path_raw_registry_value(self):
        ps = read("install.ps1")
        self.assertIn("DoNotExpandEnvironmentNames", ps)
        self.assertIn("RegistryValueKind]::ExpandString", ps)
        self.assertNotIn(
            'SetEnvironmentVariable("Path", $newUserPath, "User")', ps)


class TestInstallSh6428(unittest.TestCase):
    def test_login_shell_profile(self):
        sh = read("install.sh")
        self.assertIn('LOGIN_SHELL=$(basename "${SHELL:-zsh}")', sh)
        self.assertIn('PROFILE="$HOME/.bash_profile"', sh)
        self.assertIn('PROFILE="$HOME/.bash_login"', sh)
        self.assertIn('fish/config.fish', sh)
        self.assertIn("fish_add_path", sh)
        self.assertIn("unknown login shell", sh)


class TestAgents6428(unittest.TestCase):
    def test_skill_preloads(self):
        self.assertIn("skills: reelforge-claude-code:voice-cloning",
                      read(".claude/agents/voice-clone.md"))
        # v6.4.32: reference-analyst must NOT preload it (render grants)
        self.assertNotIn("skills: reelforge-claude-code:reference-superiority",
                         read(".claude/agents/reference-analyst.md"))
        self.assertIn("skills: reelforge-claude-code:caption-qa",
                      read(".claude/agents/reelforge-qa.md"))


class TestHook6428(unittest.TestCase):
    def run_hook(self, payload):
        return subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
            input=payload, capture_output=True, text=True, timeout=30)

    def test_non_dict_payloads_never_crash(self):
        for payload in ("[]", '"x"', "42",
                        json.dumps({"tool_input": "nope"}),
                        json.dumps({"tool_input": ["x"]})):
            result = self.run_hook(payload)
            self.assertEqual(result.returncode, 0, payload)
            self.assertEqual(result.stdout.strip(), "", payload)

    def test_sudo_and_cli_module_renders_fire(self):
        for command in ("sudo reelforge render a.mp4",
                        "python -m reelforge.cli render a.mp4",
                        "python3 -m reelforge render a.mp4"):
            result = self.run_hook(json.dumps(
                {"tool_input": {"command": command}}))
            self.assertEqual(result.returncode, 0, command)
            self.assertIn("hookSpecificOutput", result.stdout, command)


if __name__ == "__main__":
    unittest.main()
