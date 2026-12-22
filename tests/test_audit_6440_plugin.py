"""Audit 6.4.40 plugin/installer guards."""
import sys
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SH = (ROOT / "install.sh").read_text(encoding="utf-8")
PS = (ROOT / "install.ps1").read_text(encoding="utf-8")
SETUP = (ROOT / "scripts/windows/Setup-ReelForge.ps1").read_text(
    encoding="utf-8")
DOCTOR = (ROOT / ".claude/commands/doctor.md").read_text(encoding="utf-8")
REF = (ROOT / ".claude/skills/reference-superiority/SKILL.md").read_text(
    encoding="utf-8")
DIST = (ROOT / ".claude/skills/distribution/SKILL.md").read_text(
    encoding="utf-8")


def allowed_tools(text):
    line = next(l for l in text.splitlines()
                if l.startswith("allowed-tools:"))
    return set(re.findall(r"reelforge ([a-z0-9-]+)", line))


class TestSetupPlainReelforge(unittest.TestCase):
    def test_plain_executed_and_compared(self):
        self.assertIn("function Test-PlainReelforge($expectedVersion)",
                      SETUP)
        body = SETUP.split("function Test-PlainReelforge")[1]
        body = body.split("function Test-Tool")[0]
        self.assertIn("& $cmd.Source --version", body)
        self.assertIn('$ErrorActionPreference = "Continue"', body)
        self.assertIn("} catch {", body)
        self.assertIn('Status = "missing"', body)
        self.assertIn('Status = "broken"', body)
        self.assertIn('Status = "stale"', body)
        self.assertIn("$version -ne $expectedVersion", body)

    def test_both_modes_use_it_and_exit_2(self):
        # Check mode and install mode both go through the function;
        # existence alone ($plainOk = [bool]$plainCmd) is gone.
        self.assertEqual(
            SETUP.count("$plain = Test-PlainReelforge $cloneVersion"), 2)
        self.assertNotIn("$plainOk = [bool]$plainCmd", SETUP)
        self.assertIn("$plainOk = $plain.Ok", SETUP)
        self.assertIn("-and $plainOk", SETUP)
        self.assertIn("[broken]  plain 'reelforge'", SETUP)
        self.assertIn("[stale]   plain 'reelforge'", SETUP)
        self.assertIn("[broken] Plain 'reelforge'", SETUP)
        self.assertIn("[stale] Plain 'reelforge'", SETUP)
        # Install mode: broken/stale land in $incomplete -> exit 2.
        tail = SETUP.split("$plain = Test-PlainReelforge $cloneVersion")[-1]
        self.assertIn("$incomplete +=", tail)
        self.assertIn("exit 2", tail)


class TestCredentialRedaction(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_sh_masks_query_and_fragment(self):
        self.assertEqual(
            SH.count(r"s#\([?#]\)[^[:space:]]*#\1***#g"), 5)
        out = subprocess.run(
            ["sed", "-e",
             r"s#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g",
             "-e", r"s#\([?#]\)[^[:space:]]*#\1***#g"],
            input=("https://user:p@ss@host/x?token=abc "
                   "https://host/y#token=zzz"),
            capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "https://***@host/x?*** https://host/y#***")
        self.assertNotIn("abc", out)
        self.assertNotIn("zzz", out)

    def test_ps_masks_query_and_fragment(self):
        # install.ps1 has a third chain (pip-config hint, 6.4.55).
        for text, want in ((PS, 3), (SETUP, 2)):
            self.assertEqual(
                text.count(r"-replace '([?#])\S*', '$1***'"), want)
            # The last-@ credential redaction from 6.4.39 stays.
            self.assertEqual(
                text.count(r"-replace '://\S*@([^\s/]*)', '://***@$1'"),
                want)


class TestCondaNotPermanent(unittest.TestCase):
    def test_sh_detects_and_prefers_non_conda(self):
        self.assertIn("conda-meta", SH)
        self.assertIn("CONDA_PREFIX", SH)
        self.assertIn("sys.prefix == sys.base_prefix and not conda", SH)
        # Only-Conda is treated like a venv: no persisted PATH.
        self.assertIn("conda deactivate", SH)
        self.assertIn("VENV_INSTALL=1", SH)

    def test_ps_detects_and_prefers_non_conda(self):
        for text in (PS, SETUP):
            self.assertIn("function Test-CondaPython($exe)", text)
            self.assertIn("conda-meta", text)
            self.assertIn("CONDA_PREFIX", text)
            self.assertIn("(Test-CondaPython $candidate)", text)
            self.assertIn("$fallback", text)

    def test_install_ps_only_conda_is_venv(self):
        self.assertIn("} elseif (Test-CondaPython $python) {", PS)
        self.assertIn("conda deactivate", PS)

    def test_setup_warns_conda_base_dependency(self):
        self.assertIn("Test-CondaPython $pythonExe", SETUP)
        self.assertIn("depends on that Conda environment", SETUP)
        self.assertIn("Test-CondaPython $real", SETUP)


class TestPythonCandidatesAndPipInput(unittest.TestCase):
    def test_sh_candidates_include_313_314_after_311(self):
        self.assertIn(
            "for cand in python3.12 python3.11 python3.13 "
            "python3.14 python3; do", SH)

    def test_ps_pip_no_input(self):
        self.assertIn(
            '$pipArgs = @("-m", "pip", "install", "--no-input", '
            '"--upgrade")', PS)

    def test_setup_pip_no_input_all_three(self):
        self.assertEqual(SETUP.count("pip install --no-input"), 3)
        self.assertNotIn("pip install --upgrade pip", SETUP)
        self.assertNotIn('pip install -e ".[transcribe]"', SETUP)
        self.assertNotIn("pip install -e .\n", SETUP)


class TestDoctorDisclosure(unittest.TestCase):
    def test_scope_disclosed_before_installer_lines(self):
        disclosure = DOCTOR.index("disclose its full scope")
        self.assertLess(disclosure, DOCTOR.index("install.ps1"))
        self.assertLess(disclosure, DOCTOR.index("install.sh"))
        for needle in ("Git, Python 3.12 and FFmpeg", "winget",
                       "Homebrew", "reelforge-claude-code[transcribe]==",
                       "persist PATH", "approves that scope"):
            self.assertIn(needle, DOCTOR)

    def test_installers_not_preapproved(self):
        line = next(l for l in DOCTOR.splitlines()
                    if l.startswith("allowed-tools:"))
        self.assertNotIn("install.ps1", line)
        self.assertNotIn("install.sh", line)
        self.assertIn("reelforge doctor", line)


class TestSkillAllowedTools(unittest.TestCase):
    def test_reference_superiority_reduced_to_body_flow(self):
        tools = allowed_tools(REF)
        self.assertEqual(tools, {"doctor"})  # probe prompts since 6.4.53
        for banned in ("ecosystem", "voice", "3d", "cinema", "tracking",
                       "mix", "styles", "cover", "seo", "export",
                       "retakes"):
            self.assertNotIn(banned, tools)

    def test_distribution_no_export(self):
        self.assertNotIn("export", allowed_tools(DIST))
        self.assertEqual(allowed_tools(DIST), set())  # probe prompts since 6.4.53


class TestPathSeparatorValidation(unittest.TestCase):
    def test_ps_scripts_dir_validated_before_registry(self):
        self.assertIn("$scriptsPathPersistable", PS)
        self.assertIn(r"$scripts -match '[;\r\n]'", PS)
        self.assertIn(r"$scripts -match '%[^%\r\n;]+%'", PS)
        self.assertIn("ExpandString", PS)
        # Validation happens before the registry write, and the write
        # is gated on it; invalid -> INCOMPLETE, never success.
        self.assertLess(PS.index("$scriptsPathPersistable = $false"),
                        PS.index("CreateSubKey"))
        self.assertIn("if ($scriptsPathPersistable) {", PS)
        self.assertIn("PATH was not persisted: the scripts dir", PS)
        self.assertIn("Manually reinstall Python/ReelForge", PS)

    def test_sh_scripts_and_brew_validated_before_profile(self):
        self.assertIn("SCRIPTS_PATH_OK", SH)
        self.assertIn("BREW_PATH_OK", SH)
        self.assertIn('case "$SCRIPTS" in', SH)
        self.assertIn('case "$BREW_BIN" in', SH)
        self.assertLess(SH.index("SCRIPTS_PATH_OK="),
                        SH.index("Added $SCRIPTS to PATH"))
        self.assertIn("PATH was not persisted: the scripts dir", SH)
        self.assertIn("was not persisted: it contains ':'", SH)
        self.assertIn("Manually reinstall Python/ReelForge", SH)
        # Session prepend / resolved check are gated too.
        self.assertIn('if [ -n "$SCRIPTS_PATH_OK" ]; then\ncase ":$PATH:"',
                      SH)


if __name__ == "__main__":
    unittest.main()
