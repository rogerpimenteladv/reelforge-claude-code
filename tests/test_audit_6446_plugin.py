"""Guards for the v6.4.46 plugin/installer audit round.

1. A module in the cwd could hijack every Python the installers
   run (probes, pip, reelforge): PYTHONSAFEPATH=1 (env form of
   `python -P`) is now set for the installers' own invocations
   and restored afterwards (PowerShell) / process-local (sh).
2. PYTHONUSERBASE moved the user site away from the persisted
   PATH: warned (redacted), cleared for the install, disclosed
   in doctor.md.
3. PIP_CONSTRAINT / PIP_BUILD_CONSTRAINT / PIP_REQUIRE_HASHES /
   PIP_ONLY_BINARY / PIP_NO_BINARY / PIP_PREFER_BINARY /
   PIP_NO_BUILD_ISOLATION could break/redirect the pinned
   install: warned (redacted) and cleared in all 3 installers;
   PIP_PROXY is warn-only (may be the only route to an index).
4. The PowerShell venv/Conda fallback was first-found, not ranked
   by version; no installer probed architecture, so an emulated
   (Rosetta/x86-on-ARM64/32-bit) Python could win silently.
   Native-arch 64-bit ranks first everywhere, with a warning.
5. Windows persisted-PATH checks only tested directory presence,
   not the Machine-then-User resolution order a new process
   actually uses; install.sh counted any profile mention (echo,
   comment, after return/exit) as persisted.
6. The QA hook missed renders with options before the verb
   (`reelforge mix --sfx y render`).
7. install.sh could persist a relative PY/BREW path.
8. Setup reused a .venv without scanning for inner junctions/
   symlinks; render-example.sh looped forever on a symlink
   cycle; input/work/output as a regular file died raw.
9. doctor.md did not disclose the irm|iex session PATH, the fish
   universal variable, or brew upgrading dependencies; manual
   pip commands used double quotes ($/backtick expand); tracking
   had no skew warning; install.ps1 MCP commands did not say
   "paste in PowerShell"; allowed-tools scope was unstated.
10. The editor agent's scope included `title` and the QA agent's
    included `doctor`, but their preloaded skills did not.
"""
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CLEARED = ("PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT",
           "PIP_REQUIRE_HASHES", "PIP_ONLY_BINARY", "PIP_NO_BINARY",
           "PIP_PREFER_BINARY", "PIP_NO_BUILD_ISOLATION",
           "PYTHONUSERBASE")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


class TestSafePathAndEnvVars(unittest.TestCase):
    def test_install_sh(self):
        sh = read("install.sh")
        self.assertIn("export PYTHONSAFEPATH=1", sh)
        for var in CLEARED + ("PIP_PROXY",):
            self.assertIn(var, sh)
        self.assertIn("PYTHONUSERBASE PIP_CONSTRAINT", sh)
        # Warning loop runs before the unset, values redacted.
        self.assertLess(sh.index("for pip_var in"),
                        sh.index("unset PIP_NO_DEPS"))
        self.assertIn("://***@", sh)

    def test_powershell_installers(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            ps = read(rel)
            for var in CLEARED + ("PIP_PROXY", "PYTHONSAFEPATH"):
                self.assertIn(var, ps, rel)
            self.assertIn('Set-Item "Env:PYTHONSAFEPATH" "1"', ps, rel)
            # Warn before clearing, or cleared vars are unreportable.
            warn = ps.rindex("Show-CustomPipIndexWarning\n")
            clear = ps.index("Clear-InstallerPipEnv\n", warn)
            self.assertLess(warn, clear, rel)

    def test_doctor_discloses(self):
        doctor = flat(read(".claude/commands/doctor.md"))
        self.assertIn("PYTHONUSERBASE", doctor)
        self.assertIn("PIP_NO_BUILD_ISOLATION", doctor)
        self.assertIn("PYTHONSAFEPATH=1", doctor)


class TestArchRankingPowerShell(unittest.TestCase):
    def test_both_ps_installers_rank_fallback_and_arch(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            ps = read(rel)
            self.assertIn("function Get-HostArch", ps, rel)
            self.assertIn("function Get-PythonInfo", ps, rel)
            self.assertIn("platform.machine()", ps, rel)
            self.assertIn("struct.calcsize('P')*8", ps, rel)
            self.assertIn("$fallback = @()", ps, rel)
            self.assertIn("$fallback += $entry", ps, rel)
            self.assertNotIn("if (-not $fallback) { $fallback = $candidate }",
                             ps, rel)
            self.assertIn("Sort-Object ArchRank, Rank,", ps, rel)
            self.assertIn("does not match this machine's architecture",
                          ps, rel)


@unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
class TestInstallShArchRanking(unittest.TestCase):
    CANDIDATES = ("python3.12", "python3.11", "python3.13",
                  "python3.14", "python3")

    def _host_machine(self):
        machine = platform.machine().lower()
        return {"amd64": "x86_64", "aarch64": "arm64"}.get(
            machine, machine)

    def _choose(self, specs):
        """specs: name -> (version, permanent, machine, bits)."""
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
                    version, permanent, machine, bits = specs[name]
                    path.write_text(
                        "#!/bin/sh\n"
                        'case "$2" in\n'
                        f'  *version_info.major*) echo "{version}|{machine}|{bits}" ;;\n'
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
            return out.stdout.strip().splitlines()[-1]

    def test_native_311_beats_emulated_312(self):
        host = self._host_machine()
        if not host:
            self.skipTest("unknown host machine")
        self.assertEqual(
            self._choose({
                "python3.12": ("3.12", True, "ppc64", "64"),
                "python3.11": ("3.11", True, host, "64")}),
            "python3.11|")

    def test_fallback_ranked_by_arch_then_version(self):
        host = self._host_machine()
        if not host:
            self.skipTest("unknown host machine")
        self.assertEqual(
            self._choose({
                "python3.12": ("3.12", False, "ppc64", "64"),
                "python3.11": ("3.11", False, host, "64")}),
            "python3.11|python3.11")

    def test_unknown_arch_counts_compatible(self):
        # Older fakes/probes printing only the version still rank
        # purely by version (no arch penalty).
        self.assertEqual(
            self._choose({
                "python3.13": ("3.13", True, "", ""),
                "python3": ("3.12", True, "", "")}),
            "python3|")


class TestPersistedPathSimulation(unittest.TestCase):
    def test_windows_machine_then_user_order(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            ps = read(rel)
            self.assertIn("function Get-PersistedToolResolution", ps, rel)
            body = ps[ps.index("function Get-PersistedToolResolution"):]
            self.assertLess(body.index('"Machine"'),
                            body.index('"User"'), rel)
            self.assertIn("Machine-then-User", ps, rel)
            self.assertIn("ExpandEnvironmentVariables", body, rel)

    def test_install_sh_reachable_profile_form(self):
        sh = read("install.sh")
        self.assertIn("REACHABLE", sh)
        self.assertIn(r"/^export[ \t]+PATH=/", sh)
        self.assertIn(r"/^fish_add_path([ \t]|$)/", sh)
        self.assertIn("shellenv", sh)
        self.assertIn(r"/^(return|exit)([ \t;]|$)/", sh)


class TestHookOptionsBeforeRender(unittest.TestCase):
    def _fires(self, command):
        payload = json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "tool_response": {},
            "cwd": str(ROOT),
        })
        out = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "qa_reminder.py")],
            input=payload, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return "render detected" in out.stdout

    def test_options_before_verb_fire(self):
        for command in (
                "reelforge --verbose render in.mp4 out.mp4",
                "reelforge --config cfg.json batch jobs.json",
                "reelforge mix --sfx whoosh render in.mp4 out.mp4",
                "reelforge cinema --template hero render plan.json",
                "reelforge tracking --smooth 3 render in.mp4 out.mp4",
                "reelforge broll --license manifest.json render in.mp4",
                "reelforge --verbose mix --duck -12 render in.mp4",
                "python -P -m reelforge mix render in.mp4 out.mp4",
                "python -m reelforge --verbose render in.mp4 out.mp4",
        ):
            self.assertTrue(self._fires(command), command)

    def test_mentions_and_dry_run_do_not_fire(self):
        for command in (
                'echo "reelforge mix render in.mp4"',
                "echo reelforge render in.mp4",
                "reelforge mix --dry-run render in.mp4",
                "reelforge --verbose render --dry-run in.mp4",
                "reelforge mix render --help",
                "reelforge doctor --verbose",
                "reelforge plan --output work/edl.json",
        ):
            self.assertFalse(self._fires(command), command)


@unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
class TestCanonicalizeRelativePaths(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_abs_path(self):
        sh = read("install.sh")
        start = sh.index("abs_path() {")
        end = sh.index("\n}\n", start) + len("\n}\n")
        snippet = sh[start:end] + 'abs_path "$1"\n'
        with tempfile.TemporaryDirectory() as tmp:
            sub = pathlib.Path(tmp, "bin")
            sub.mkdir()
            target = sub / "python3.12"
            target.write_text("#!/bin/sh\n", encoding="utf-8")
            out = subprocess.run(
                ["sh", "-c", snippet, "sh", "bin/python3.12"],
                cwd=tmp, capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.strip(),
                             str(pathlib.Path(tmp).resolve()
                                 / "bin" / "python3.12"))

    def test_py_and_brew_canonicalized_before_persist(self):
        sh = read("install.sh")
        self.assertIn('BREW="$(abs_path "$BREW")"', sh)
        self.assertIn('PY="$(abs_path "$PY")"', sh)
        self.assertIn('PY_FALLBACK="$(abs_path "$PY_FALLBACK")"', sh)


class TestReparseAndRenderExample(unittest.TestCase):
    def test_setup_scans_reused_venv(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("function Get-VenvInnerReparse", setup)
        self.assertIn("-Attributes ReparsePoint", setup)
        self.assertIn("contains junctions/symlinks inside it", setup)
        self.assertIn("$reparseOk", setup)

    def test_render_example_mac_symlink_cap_and_regular_file(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn('LINK_HOPS=$((LINK_HOPS + 1))', sh)
        self.assertIn('"$LINK_HOPS" -gt 40', sh)
        self.assertIn("too many symlink hops (>40)", sh)
        self.assertIn("exists but is not a directory", sh)
        self.assertIn("nothing was overwritten", sh)

    def test_render_example_windows_regular_file(self):
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertIn("exists but is not a directory (regular file)", ps)
        self.assertIn("too many symlink hops (>40)", ps)


class TestDoctorTrackingDisclosures(unittest.TestCase):
    def test_doctor(self):
        doctor = flat(read(".claude/commands/doctor.md"))
        self.assertIn("irm ... | iex", doctor)
        self.assertIn("CURRENT PowerShell session's PATH", doctor)
        self.assertIn("fish UNIVERSAL variable", doctor)
        self.assertIn("fish_user_paths", doctor)
        self.assertIn("upgrade outdated dependencies", doctor)
        self.assertIn("'<python_executable>' -P -m pip install", doctor)
        self.assertIn("backtick in the path expands", doctor)
        self.assertIn("allowed-tools", doctor)
        self.assertIn("6.4.68", doctor)

    def test_tracking(self):
        tracking = flat(read(".claude/commands/tracking.md"))
        self.assertIn("CLI/plugin skew", tracking)
        self.assertIn("'<python_executable>' -P -m pip install", tracking)
        self.assertIn("backtick in the path expands", tracking)
        self.assertIn("allowed-tools", tracking)
        self.assertIn("6.4.68", tracking)

    def test_install_ps1_mcp_paste_in_powershell(self):
        ps = read("install.ps1")
        self.assertIn("Paste these MCP registration commands in "
                      "PowerShell", ps)


class TestAgentSkillAlignment(unittest.TestCase):
    def test_editor_title_in_preloaded_skill(self):
        skill = read(".claude/skills/video-editing/SKILL.md")
        self.assertNotIn("Bash(reelforge title:*)", skill)
        self.assertNotIn("PowerShell(reelforge title:*)", skill)

    def test_qa_doctor_in_preloaded_skill(self):
        skill = read(".claude/skills/caption-qa/SKILL.md")
        self.assertIn("Bash(reelforge doctor:*)", skill)
        self.assertIn("PowerShell(reelforge doctor:*)", skill)
        agent = read(".claude/agents/reelforge-qa.md")
        self.assertIn("Bash(reelforge doctor:*)", agent)

    def test_every_skill_states_allowed_tools_scope(self):
        for name in ("video-editing", "caption-qa", "cinema-films",
                     "distribution", "reference-superiority",
                     "voice-cloning"):
            skill = read(f".claude/skills/{name}/SKILL.md")
            self.assertIn("allowed-tools", skill, name)
            self.assertIn("Scope note", skill, name)


class TestAsciiAndPins(unittest.TestCase):
    def test_scripts_ascii(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    "scripts/windows/Render-Example.ps1",
                    "scripts/macos/render-example.sh"):
            data = (ROOT / rel).read_bytes()
            self.assertTrue(all(b < 128 for b in data), rel)

    def test_version_pins_unchanged(self):
        for rel in ("install.sh", "install.ps1",
                    ".claude/commands/doctor.md",
                    ".claude/commands/tracking.md"):
            self.assertIn("6.4.68", read(rel), rel)


if __name__ == "__main__":
    unittest.main()
