"""Guards for the v6.4.29 plugin/installer/CI fixes (orchestrator)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Plugin6429(unittest.TestCase):
    def test_install_ps1_machine_path_shadow(self):
        s = read("install.ps1")
        self.assertIn('GetEnvironmentVariable("Path", "Machine")', s)
        self.assertIn("Machine PATH shadow", s)

    def test_install_ps1_wm_settingchange_broadcast(self):
        s = read("install.ps1")
        self.assertIn("SendMessageTimeout", s)
        self.assertIn("0x001A", s)  # WM_SETTINGCHANGE

    def test_winget_user_scope_python_ffmpeg(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            s = read(rel)
            self.assertIn('Install-WithWinget "Python.Python.3.12" '
                          '"Python 3.12" "user"', s, rel)
            self.assertIn('Install-WithWinget "Gyan.FFmpeg" "FFmpeg" "user"',
                          s, rel)
            self.assertIn("may prompt for administrator", s, rel)
        self.assertIn("usually no admin required", read("install.ps1"))

    def test_venv_install_is_incomplete(self):
        self.assertIn("Installed into a venv", read("install.ps1"))
        sh = read("install.sh")
        self.assertIn("VENV_INSTALL=1", sh)
        self.assertIn("Installed into a venv: PATH was not persisted", sh)

    def test_doctor_shadow_logic(self):
        s = read(".claude/commands/doctor.md")
        self.assertNotIn("does not\n  shadow it", s)
        self.assertIn("still shadows this global", s)

    def test_reference_analyst_scope(self):
        s = read(".claude/agents/reference-analyst.md")
        self.assertIn("execute only analysis steps", s)  # v6.4.32

    def test_publish_workflow_hardening(self):
        s = read(".github/workflows/publish.yml")
        self.assertIn("concurrency:", s)
        self.assertIn("cancel-in-progress: false", s)
        self.assertNotIn("lstrip", s)
        self.assertEqual(s.count("removeprefix"), 2)
        self.assertIn("twine check", s)
        self.assertRegex(
            s, r"pypa/gh-action-pypi-publish@[0-9a-f]{40}")
        self.assertIn("only allowed from main", s)

    def test_ci_cache_and_artifacts(self):
        s = read(".github/workflows/ci.yml")
        self.assertGreaterEqual(s.count("cache: pip"), 2)
        self.assertRegex(s, r"actions/upload-artifact@[0-9a-f]{40}")
        self.assertIn("if: failure()", s)


if __name__ == "__main__":
    unittest.main()
