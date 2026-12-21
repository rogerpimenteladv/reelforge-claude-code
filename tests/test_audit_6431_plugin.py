"""Guards for the v6.4.31 plugin/installer-front audit findings."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class AgentToolsTest(unittest.TestCase):
    def test_agent_tools_are_bare_names_with_honest_scope(self):
        for path in sorted((ROOT / ".claude/agents").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            line = next(l for l in text.splitlines()
                        if l.startswith("tools:"))
            self.assertNotIn("(", line, path.name)
            self.assertIn("instruction, not a tool restriction", text,
                          path.name)
            self.assertNotIn("read-only on purpose", text, path.name)

    def test_title_preapproved_in_studio_commands(self):
        for name in ("studio", "edit-video", "reference", "remake"):
            text = read(f".claude/commands/{name}.md")
            # title writes an .ass: prompts since 6.4.52.
            self.assertNotIn("Bash(reelforge title:*)", text, name)
            self.assertNotIn("PowerShell(reelforge title:*)", text, name)


class McpDuplicationTest(unittest.TestCase):
    def test_duplication_disclosed(self):
        for rel in (".claude/commands/doctor.md", "install.sh",
                    "install.ps1"):
            self.assertIn("dedup is by", read(rel), rel)


class InstallerTest(unittest.TestCase):
    def test_install_sh_profile_precedence_and_fish_escape(self):
        text = read("install.sh")
        self.assertIn(".bash_login", text)
        self.assertIn("ZDOTDIR", text)
        self.assertIn("XDG_CONFIG_HOME", text)

    def test_install_sh_brew_validated_by_execution(self):
        text = read("install.sh")
        self.assertIn('"$cand" --version', text)
        self.assertIn("older than 3.11", text)

    def test_install_ps1_pathext_shadow(self):
        text = read("install.ps1")
        self.assertIn("PATHEXT", text)
        self.assertIn('"reelforge" + $ext.ToLower()', text)

    def test_hook_timeout_and_darwin_gate(self):
        data = json.loads(read("hooks/hooks.json"))
        hook = data["hooks"]["PostToolUse"][0]["hooks"][0]
        self.assertEqual(hook.get("timeout"), 10)
        self.assertIn("Darwin", hook["command"])
        self.assertIn('"{"*)', hook["command"])

    def test_smoke_version_skew(self):
        self.assertIn("version skew",
                      read("scripts/macos/render-example.sh"))
        self.assertIn("version skew",
                      read("scripts/windows/Render-Example.ps1"))

    def test_setup_venv_preflight(self):
        text = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("Preflight BEFORE any use", text)
        self.assertIn("is a file, not a directory", text)

    def test_consent_wording_in_skills(self):
        ref = read(".claude/skills/reference-superiority/SKILL.md")
        self.assertIn("explicit consent", ref)
        self.assertIn("max iterations", ref)
        voice = read(".claude/skills/voice-cloning/SKILL.md")
        self.assertIn("explicit consent", voice)
        self.assertIn("never copy AGPL", voice)


if __name__ == "__main__":
    unittest.main()
