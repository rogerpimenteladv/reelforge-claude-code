"""Guards for the v6.4.41 plugin/installer audit round."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TestAudit6441Plugin(unittest.TestCase):
    def test_get_real_python_collects_all_candidates(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            body = text.split("function Get-RealPython", 1)[1].split("\n    function ", 1)[0].split("\nfunction ", 1)[0]
            self.assertIn("$candidates", body, rel)
            self.assertIn('$rank = if ($version -eq "3.12")', body, rel)
            # No early return of a launcher candidate before PATH scan.
            self.assertNotIn("return $candidate", body, rel)

    def test_session_only_path_is_incomplete(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("function Test-PersistedToolDir", text, rel)
            self.assertIn("via this session's PATH", text, rel)
        sh = read("install.sh")
        self.assertIn("via this session's PATH", sh)
        self.assertIn("note_incomplete \"$tool only resolves", sh)

    def test_literal_path_for_variable_paths(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1",
                    "scripts/windows/Render-Example.ps1"):
            text = read(rel)
            for pat in (r"Test-Path \$", r"Select-String -Path \$",
                        r"Push-Location \$"):
                self.assertIsNone(re.search(pat, text), (rel, pat))
            self.assertIn("-LiteralPath", text, rel)

    def test_extra_install_uses_doctor_interpreter(self):
        for rel in (".claude/commands/doctor.md", ".claude/commands/tracking.md"):
            text = read(rel)
            self.assertIn("python_executable", text, rel)
            self.assertNotIn('py -3.12 -m pip install', text, rel)
            self.assertNotIn('python3.12 -m pip install', text, rel)
        sh = read("install.sh")
        self.assertNotIn('echo "  python3.12 -m pip install', sh)
        self.assertIn('"$PY" -m pip install', sh)

    def test_doctor_reports_python_executable(self):
        self.assertIn('"python_executable": sys.executable',
                      read("src/reelforge/cli.py"))

    def test_doctor_disclosure_complete(self):
        text = read(".claude/commands/doctor.md")
        self.assertIn("administrator approval", text)
        self.assertIn("auto-accepted", text)
        self.assertIn("does not install Homebrew", text)
        self.assertIn("ensurepip (the Python-bundled pip", text)

    def test_setup_reused_venv_conda_base(self):
        text = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("pyvenv.cfg", text)
        self.assertIn(".venv depends on a Conda environment", text)

    def test_render_example_symlink_outputs(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn('[ -L "$smoke_out" ]', sh)
        self.assertIn("work/example.mp4", sh.split("for smoke_out in", 1)[1][:200])
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertIn("$smokeItem.LinkType", ps)
        self.assertIn("work\\example.mp4", ps)


if __name__ == "__main__":
    unittest.main()
