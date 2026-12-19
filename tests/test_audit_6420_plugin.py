"""Guards for the v6.4.20 plugin/installer audit findings."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TestPlugin6420(unittest.TestCase):
    def test_install_ps1_no_duplicate_git_block(self):
        self.assertEqual(read("install.ps1").count('Install-WithWinget "Git.Git"'), 1)

    def test_install_sh_git_stub_validated_by_execution(self):
        sh = read("install.sh")
        self.assertIn("git --version", sh)
        self.assertIn("xcode-select -p", sh)
        self.assertNotIn('need_brew "Git"', sh)

    def test_installers_do_not_persist_venv_path(self):
        self.assertIn("VIRTUAL_ENV", read("install.ps1"))
        self.assertIn('[ -z "$IN_VENV" ]', read("install.sh"))

    def test_install_ps1_empty_user_path_no_leading_semicolon(self):
        ps = read("install.ps1")
        self.assertIn('$newUserPath = if ($userPath.TrimEnd(";"))', ps)
        self.assertNotIn('($userPath.TrimEnd(";") + ";" + $scripts)', ps)

    def test_install_ps1_ensurepip_protected(self):
        ps = read("install.ps1")
        i = ps.index("ensurepip")
        self.assertIn('ErrorActionPreference = "Continue"', ps[max(0, i - 400):i])

    def test_no_bare_pip_in_commands(self):
        for p in (ROOT / ".claude/commands").glob("*.md"):
            t = p.read_text(encoding="utf-8")
            self.assertNotRegex(t, r"(?<!-m )`pip install", p.name)
            self.assertNotIn("`pip install", t, p.name)

    def test_tracking_extra_exists(self):
        self.assertIn('tracking = ["opencv-python', read("pyproject.toml"))

    def test_allowed_tools_scoped_not_identical(self):
        lines = []
        for p in sorted((ROOT / ".claude/commands").glob("*.md")):
            m = re.search(r"^allowed-tools:.*$", p.read_text(encoding="utf-8"), re.M)
            self.assertIsNotNone(m, p.name)
            lines.append(m.group(0))
        self.assertGreater(len(set(lines)), 5)
        doctor = read(".claude/commands/doctor.md")
        self.assertNotIn("Write(", doctor.split("---")[1])

    def test_agents_read_scoped(self):
        for p in (ROOT / ".claude/agents").glob("*.md"):
            t = p.read_text(encoding="utf-8")
            # v6.4.31: tools: is a bare-name allowlist (specifiers
            # do not restrict); scope lives in the honest Scope note.
            line = next(l for l in t.splitlines()
                        if l.startswith("tools:"))
            self.assertNotIn("(", line, p.name)
            self.assertIn("Read(input/**)", t, p.name)

    def test_skills_have_scoped_read(self):
        for p in (ROOT / ".claude/skills").glob("*/SKILL.md"):
            self.assertIn("Read(input/**)", p.read_text(encoding="utf-8"), str(p))

    def test_no_orphan_qa_fragment(self):
        for name in ("reference", "remake"):
            t = read(f".claude/commands/{name}.md")
            self.assertNotIn("\n and the QA loop", t)
            self.assertIn("clone) and the QA loop until pass.", t)

    def test_caption_qa_command_clean(self):
        t = read(".claude/skills/caption-qa/SKILL.md")
        self.assertIn("reelforge approval --source input/source.mp4 --edl work/edl.json -o work/approval.html`", t)

    def test_hook_py_fallback(self):
        hook = read("hooks/hooks.json")
        self.assertIn('py -3 \\"$H\\"', hook)
        self.assertIn('"timeout": 10', hook)

    def test_example_scripts_do_not_overwrite_real_work(self):
        self.assertIn("example-edl.json", read("scripts/windows/Render-Example.ps1"))
        self.assertIn("example-edl.json", read("scripts/macos/render-example.sh"))
        self.assertIn("ffprobe", read("scripts/windows/Render-Example.ps1"))

    def test_python_version_preference(self):
        self.assertIn('"-3.12", "-3.11", "-3"', read("install.ps1"))
        self.assertIn("python3.12 python3.11 python3", read("install.sh"))


if __name__ == "__main__":
    unittest.main()
