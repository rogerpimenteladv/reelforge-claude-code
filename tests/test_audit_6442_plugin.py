"""Audit 6.4.42 plugin/installer guards (content structure)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class InstallShTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sh = read("install.sh")

    def test_expected_defined_before_path_ok_block(self):
        self.assertLess(
            self.sh.index('EXPECTED="$SCRIPTS/reelforge"'),
            self.sh.index('if [ -n "$SCRIPTS_PATH_OK" ]; then\n'
                          'case ":$PATH:"'))

    def test_tool_persistence_exact_login_profile_only(self):
        self.assertNotIn('grep -Fq "$tool_dir"', self.sh)
        self.assertIn("Only the LOGIN shell's profile counts",
                      self.sh)
        self.assertIn('awk -v dir="$tool_dir"', self.sh)

    def test_py_pinned_absolute_before_brew_path_changes(self):
        self.assertIn('PY="$(command -v "$PY")"', self.sh)
        self.assertIn('PY_FALLBACK="$(command -v "$PY_FALLBACK")"',
                      self.sh)
        self.assertLess(self.sh.index('PY="$(command -v "$PY")"'),
                        self.sh.index("IN_VENV=\"\""))

    def test_mcp_commands_single_quoted(self):
        self.assertIn("EXPECTED_SQ=", self.sh)
        self.assertIn("codex mcp add reelforge -- $EXPECTED_SQ mcp",
                      self.sh)
        self.assertIn(
            "claude mcp add --scope user reelforge -- "
            "$EXPECTED_SQ mcp", self.sh)
        self.assertNotIn('-- \\"$EXPECTED\\" mcp', self.sh)


class InstallPs1Test(unittest.TestCase):
    def test_mcp_commands_single_quoted(self):
        ps1 = read("install.ps1")
        self.assertIn("$expectedSq = \"'\" + "
                      "$expectedExe.Replace(\"'\", \"''\") + \"'\"",
                      ps1)
        self.assertIn("codex mcp add reelforge -- $expectedSq mcp",
                      ps1)
        self.assertNotIn('`"$expectedExe`" mcp', ps1)


class DoctorDisclosureTest(unittest.TestCase):
    def test_full_scope_disclosed(self):
        doctor = read(".claude/commands/doctor.md")
        for phrase in ("latest unpinned release",
                       "rewriting/reordering",
                       "normalizing its value type",
                       "venv or Conda environment is active",
                       "ensurepip (the Python-bundled pip"):
            self.assertIn(phrase, doctor)
        self.assertNotIn("pip itself is upgraded to the latest",
                         doctor)


class RenderExampleTest(unittest.TestCase):
    def test_windows_clone_guard_and_skew_message(self):
        ps1 = read("scripts/windows/Render-Example.ps1")
        self.assertIn("$scriptItem.LinkType", ps1)
        self.assertIn("examples\\transcript.json", ps1)
        self.assertIn("(from PATH) reports", ps1)
        self.assertIn("Reinstall into that venv", ps1)

    def test_parent_dir_links_removed_both_platforms(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn("for smoke_dir in input work output", sh)
        self.assertLess(sh.index("for smoke_dir in input work"),
                        sh.index("mkdir -p input work output"))
        ps1 = read("scripts/windows/Render-Example.ps1")
        self.assertIn('foreach ($smokeDir in @("input", "work", '
                      '"output"))', ps1)
        self.assertLess(ps1.index("foreach ($smokeDir"),
                        ps1.index("New-Item -ItemType Directory"))


class TrackingAllowedToolsTest(unittest.TestCase):
    def test_doctor_preapproved(self):
        tracking = read(".claude/commands/tracking.md")
        self.assertIn("Bash(reelforge doctor:*)", tracking)
        self.assertIn("PowerShell(reelforge doctor:*)", tracking)


if __name__ == "__main__":
    unittest.main()
