"""Guards for the v6.4.45 plugin/installer audit round.

1. Setup-ReelForge.ps1 derived RepoRoot from $PSScriptRoot without
   resolving a symlinked invocation (Render-Example.ps1 already did),
   so a link/stray copy outside the clone created .venv / editable-
   installed into another tree.
2. The video-editing skill description said "in this repository",
   hiding the user's own project (input/work/output) use.
3. install.sh trusted candidate NAME order: a generic python3 that
   is actually 3.12/3.11 lost to python3.13/python3.14, forcing the
   core-only [transcribe] fallback. Every candidate's real version
   is now probed and ranked 3.12 > 3.11 > newest other (install.ps1
   parity), venv/Conda still last resort only.
4. macOS render-example.sh told users to fix .venv skew with
   `source .venv/bin/activate && ./install.sh`, which ends
   INCOMPLETE and does not fix the skew.
5. doctor.md said only-3.13/3.14 always repeats core-only on rerun,
   unqualified: on Windows a Microsoft-Store-only Python is skipped
   and the installer brings 3.12 via winget, so rerunning resolves.
6. install.sh printed the final MCP registration commands with
   POSIX single-quote escaping even for fish login shells, where
   '\\'' is wrong and an apostrophe in the path breaks the paste.
"""
import sys
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


class TestSetupSymlinkRoot(unittest.TestCase):
    def test_setup_resolves_link_chain_and_validates_clone(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertNotIn(
            '$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot', setup)
        self.assertIn("$scriptPath = $PSCommandPath", setup)
        self.assertIn("for ($hop = 0; $hop -lt 40; $hop++)", setup)
        self.assertIn("$scriptItem.LinkType -and $scriptItem.Target",
                      setup)
        self.assertIn("[System.IO.Path]::IsPathRooted($target)", setup)
        self.assertIn(
            "$RepoRoot = Resolve-Path -LiteralPath "
            '(Join-Path $scriptDir "..\\..")', setup)
        self.assertIn(
            'Test-Path -LiteralPath (Join-Path $RepoRoot '
            '"pyproject.toml")', setup)
        self.assertIn(
            'Test-Path -LiteralPath (Join-Path $RepoRoot '
            '"install.ps1")', setup)
        self.assertIn("not via a stray copy or broken symlink", setup)
        # Validation happens before the plugin-cache refusal / any use.
        self.assertLess(setup.index("pyproject.toml/install.ps1"),
                        setup.index("plugins\\\\cache"))

    def test_edited_scripts_are_pure_ascii(self):
        # PS 5.1 reads BOM-less .ps1 as ANSI; keep scripts ASCII.
        for rel in ("scripts/windows/Setup-ReelForge.ps1",
                    "install.sh",
                    "scripts/macos/render-example.sh"):
            data = (ROOT / rel).read_bytes()
            self.assertTrue(all(b < 128 for b in data), rel)


class TestSkillDescriptionScope(unittest.TestCase):
    def test_video_editing_covers_user_project(self):
        skill = read(".claude/skills/video-editing/SKILL.md")
        desc = next(line for line in skill.splitlines()
                    if line.startswith("description:"))
        self.assertIn(
            "in the user's project (input/work/output) "
            "or this repository", desc)
        self.assertNotIn("render a video in this repository", desc)


@unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
class TestInstallShPythonRanking(unittest.TestCase):
    CANDIDATES = ("python3.12", "python3.11", "python3.13",
                  "python3.14", "python3")

    def _choose(self, specs):
        """Run install.sh's candidate-ranking snippet against fakes.

        specs: name -> (version, permanent). Unspecified names get a
        broken stub shadowing any real interpreter on PATH.
        """
        sh = read("install.sh")
        start = sh.index('  PY_FALLBACK=""')
        end_marker = '  [ -n "$PY" ] || PY="$PY_FALLBACK"'
        end = sh.index(end_marker) + len(end_marker)
        snippet = ('PY=""\n' + sh[start:end]
                   + '\nprintf "%s|%s" "$PY" "$PY_FALLBACK"\n')
        with tempfile.TemporaryDirectory() as tmp:
            for name in self.CANDIDATES:
                path = pathlib.Path(tmp, name)
                if name in specs:
                    version, permanent = specs[name]
                    path.write_text(
                        "#!/bin/sh\n"
                        'case "$2" in\n'
                        f'  *version_info.major*) echo "{version}" ;;\n'
                        f"  *conda*) exit {0 if permanent else 1} ;;\n"
                        "  *) exit 1 ;;\n"
                        "esac\n", encoding="utf-8")
                else:
                    path.write_text("#!/bin/sh\nexit 1\n",
                                    encoding="utf-8")
                path.chmod(0o755)
            env = dict(os.environ,
                       PATH=tmp + os.pathsep + "/usr/bin:/bin")
            env.pop("VIRTUAL_ENV", None)
            env.pop("CONDA_PREFIX", None)
            out = subprocess.run(["sh", "-c", snippet], env=env,
                                 capture_output=True, text=True,
                                 timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            return out.stdout.strip()

    def test_generic_python3_312_beats_313(self):
        self.assertEqual(
            self._choose({"python3.13": ("3.13", True),
                          "python3": ("3.12", True)}),
            "python3|")

    def test_generic_python3_311_beats_314(self):
        self.assertEqual(
            self._choose({"python3.14": ("3.14", True),
                          "python3": ("3.11", True)}),
            "python3|")

    def test_named_312_still_beats_generic_311(self):
        self.assertEqual(
            self._choose({"python3.12": ("3.12", True),
                          "python3": ("3.11", True)}),
            "python3.12|")

    def test_newest_other_wins_among_rest(self):
        # Generic python3 is 3.14, named candidate only 3.13.
        self.assertEqual(
            self._choose({"python3.13": ("3.13", True),
                          "python3": ("3.14", True)}),
            "python3|")

    def test_permanent_beats_venv_312(self):
        # venv/Conda stays last resort even at the best version.
        self.assertEqual(
            self._choose({"python3.12": ("3.12", False),
                          "python3.13": ("3.13", True)}),
            "python3.13|python3.12")

    def test_fallback_ranked_by_real_version(self):
        self.assertEqual(
            self._choose({"python3.13": ("3.13", False),
                          "python3": ("3.12", False)}),
            "python3|python3")

    def test_too_old_generic_ignored(self):
        self.assertEqual(
            self._choose({"python3.13": ("3.13", True),
                          "python3": ("3.9", True)}),
            "python3.13|")

    def test_candidate_list_unchanged_for_older_guards(self):
        self.assertIn(
            "for cand in python3.12 python3.11 python3.13 "
            "python3.14 python3; do", read("install.sh"))


class TestRenderExampleSkewAdvice(unittest.TestCase):
    def test_only_venv_pip_editable_path(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertNotIn("source .venv/bin/activate && ./install.sh",
                         sh)
        self.assertIn(
            "Reinstall into that venv: "
            ".venv/bin/python -m pip install -e .", sh)
        self.assertIn("does not fix this venv's skew", flat(sh))


class TestDoctorStoreQualification(unittest.TestCase):
    def test_313_314_case_qualified_non_store(self):
        doctor = flat(read(".claude/commands/doctor.md"))
        self.assertIn("only a non-Store 3.13/3.14", doctor)
        self.assertNotIn("with only 3.13/3.14 it will use", doctor)
        self.assertIn("Microsoft Store build, the installer skips it",
                      doctor)
        self.assertIn("brings Python 3.12 via winget", doctor)
        self.assertIn("rerunning the installer there does resolve it",
                      doctor)


@unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
class TestInstallShFishQuoting(unittest.TestCase):
    def _quote(self, login_shell, expected):
        sh = read("install.sh")
        start = sh.index("# Quote for the LOGIN shell")
        end = sh.index("\nfi\n", start) + len("\nfi\n")
        snippet = sh[start:end] + 'printf "%s" "$EXPECTED_SQ"\n'
        env = dict(os.environ, LOGIN_SHELL=login_shell,
                   EXPECTED=expected)
        out = subprocess.run(["sh", "-c", snippet], env=env,
                             capture_output=True, text=True,
                             timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_fish_apostrophe_and_backslash(self):
        self.assertEqual(
            self._quote("fish", "/tmp/o'brien\\reelforge"),
            r"'/tmp/o\'brien\\reelforge'")

    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_posix_apostrophe_unchanged(self):
        self.assertEqual(
            self._quote("zsh", "/tmp/o'brien\\reelforge"),
            r"'/tmp/o'\''brien\reelforge'")

    def test_login_shell_computed_before_profile_block(self):
        sh = read("install.sh")
        first = sh.index('LOGIN_SHELL=$(basename "${SHELL:-zsh}")')
        profile = sh.index(
            'if [ -n "$HOME" ] && { [ -n "$BREW_PERSIST" ]')
        self.assertLess(first, profile)
        # Final MCP commands still paste the quoted absolute path.
        self.assertIn("codex mcp add reelforge -- $EXPECTED_SQ mcp",
                      sh)
        self.assertIn(
            "claude mcp add --scope user reelforge -- "
            "$EXPECTED_SQ mcp", sh)


if __name__ == "__main__":
    unittest.main()
