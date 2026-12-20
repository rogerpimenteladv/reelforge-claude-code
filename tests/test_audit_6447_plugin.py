"""Guards for audit round 6.4.47 (plugin/installers front)."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


NEW_VARS = ("PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME",
            "PYTHONOPTIMIZE", "PYTHONDEBUG", "PY_PYTHON", "PY_PYTHON3",
            "PIP_EXISTS_ACTION", "PIP_NO_COMPILE")


class Plugin6447(unittest.TestCase):
    def test_env_vars_cleared_everywhere(self):
        for text in (read("install.sh"), read("install.ps1"),
                     read("scripts", "windows", "Setup-ReelForge.ps1"),
                     read(".claude", "commands", "doctor.md")):
            for var in NEW_VARS:
                self.assertIn(var, text)

    def test_install_sh_drops_relative_path_entries(self):
        text = read("install.sh")
        self.assertIn("_clean_path", text)
        self.assertLess(text.index("_clean_path"),
                        text.index("find_brew()"))

    def test_find_brew_native_prefix_first(self):
        text = read("install.sh")
        self.assertIn('_brew_order="/opt/homebrew/bin/brew', text)
        self.assertIn('for cand in $_brew_order "$(command -v brew',
                      text)

    def test_arch_mismatch_is_incomplete(self):
        sh = read("install.sh")
        self.assertIn('note_incomplete "$ARCH_MISMATCH"', sh)
        self.assertIn("Rosetta", sh)
        ps = read("install.ps1")
        self.assertIn("$script:ArchMismatch", ps)
        self.assertIn("Get-ExeMachine", ps)
        setup = read("scripts", "windows", "Setup-ReelForge.ps1")
        self.assertIn("$archOk", setup)
        self.assertIn("Get-ExeMachine", setup)
        self.assertIn("created from a $($createdInfo.Machine)", setup)

    def test_winget_source_pinned(self):
        for text in (read("install.ps1"),
                     read("scripts", "windows", "Setup-ReelForge.ps1")):
            self.assertIn('"--source", "winget"', text)
            self.assertIn("--source winget", text)
            self.assertNotIn("winget install -e --id $id --accept", text)
            self.assertNotIn(
                "winget install --id $id --exact --accept", text)

    def test_render_example_warns_before_removing(self):
        self.assertIn("will be removed/regenerated",
                      read("scripts", "macos", "render-example.sh"))
        self.assertIn("will be removed/regenerated",
                      read("scripts", "windows", "Render-Example.ps1"))

    def test_hook_interrupted_and_capped(self):
        hook = read("hooks", "qa_reminder.py")
        self.assertIn('response.get("interrupted")', hook)
        self.assertIn("read(1_000_001)", hook)
        payload = json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": "reelforge render x"},
            "tool_response": {"interrupted": True, "stderr": ""}})
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
            input=payload, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
