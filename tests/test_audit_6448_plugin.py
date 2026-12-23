"""Guards for audit round 6.4.48 (plugin/installers front)."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = chr(92)


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


NEW_VARS = ("PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8",
            "PYTHONMALLOC", "PYTHONWARNINGS")


class Plugin6448(unittest.TestCase):
    def test_hook_survives_deeply_nested_json(self):
        payload = "[" * 100_000 + "]" * 100_000
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
            input=payload.encode("utf-8"), capture_output=True,
            timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr[:500])

    def test_hook_wrapper_caps_stdin_before_python(self):
        hooks = json.loads(read("hooks", "hooks.json"))
        command = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertIn("head -c 1000001", command)
        self.assertNotIn("IN=$(cat)", command)

    def test_windows_installers_drop_relative_path_entries(self):
        # Fully-qualified check: drive-letter only (v6.4.68: a UNC
        # PATH entry would execute a network binary in the tool
        # probes, SMB/NTLM included, so UNC is dropped like a
        # relative entry). The regex must carry exactly 2
        # backslashes in the character class; fewer breaks C:\\
        # entries and lets \\bin through.
        expected = "'^[A-Za-z]:[" + B + B + "/]'"
        rx = expected.strip("'")
        for sample, ok in (("C:" + B + "Python", True),
                           ("C:/Python", True),
                           (B * 2 + "server" + B + "share", False),
                           (".", False), ("tools" + B + "bin", False),
                           (B + "bin", False), ("C:", False)):
            self.assertEqual(bool(re.match(rx, sample)), ok, sample)
        for text in (read("install.ps1"),
                     read("scripts", "windows",
                          "Setup-ReelForge.ps1")):
            self.assertGreaterEqual(text.count(expected), 2)
            self.assertIn("ExpandEnvironmentVariables($entry", text)
            self.assertIn("-notmatch " + expected, text)

    def test_startup_killing_env_vars_cleared_everywhere(self):
        for text in (read("install.sh"), read("install.ps1"),
                     read("scripts", "windows", "Setup-ReelForge.ps1"),
                     read(".claude", "commands", "doctor.md")):
            for var in NEW_VARS:
                self.assertIn(var, text)
        # install.sh: warn list AND unset list.
        sh = read("install.sh")
        for var in NEW_VARS:
            self.assertGreaterEqual(sh.count(var), 2, var)
        # Windows: clear + restore + warn lists.
        for text in (read("install.ps1"),
                     read("scripts", "windows",
                          "Setup-ReelForge.ps1")):
            for var in NEW_VARS:
                self.assertGreaterEqual(text.count(var), 3, var)

    def test_cinema_skill_and_agent_honest_about_transitions(self):
        for text in (read(".claude", "skills", "cinema-films",
                          "SKILL.md"),
                     read(".claude", "agents", "cinema-director.md")):
            self.assertNotIn("easing on every movement", text)
            self.assertNotIn("match cut or morph between scenes",
                             text)
            self.assertIn("no match cut/morph", text)
            self.assertIn("plan metadata", text)

    def test_render_example_directory_output_named(self):
        sh = read("scripts", "macos", "render-example.sh")
        self.assertIn('[ -e "$smoke_out" ] && [ ! -f "$smoke_out" ]',
                      sh)
        self.assertIn("not a regular file (directory or special "
                      "file)", sh)
        ps = read("scripts", "windows", "Render-Example.ps1")
        self.assertIn("elseif ($smokeItem.PSIsContainer)", ps)
        self.assertIn("not a regular file (directory)", ps)


if __name__ == "__main__":
    unittest.main()
