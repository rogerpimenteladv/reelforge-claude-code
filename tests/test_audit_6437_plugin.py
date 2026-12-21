"""Guards: audit loop v6.4.37 plugin/installer findings."""
import importlib.util
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Plugin6437(unittest.TestCase):
    def test_pip_config_probe_uses_resolved_interpreter_only(self):
        # 1) Probing a raw python/py opened the Store stub, never tried
        # py, and read the wrong config. Env warning stays early; the
        # config-file probe waits for the resolved interpreter.
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertNotIn('foreach ($pyCmd in @("python", "py"))',
                             text, rel)
            self.assertIn("function Show-PipConfigFileWarning($pythonExe)",
                          text, rel)
            self.assertIn("& $pythonExe -m pip config list", text, rel)
            self.assertIn("if (-not $pythonExe -or "
                          "-not (Test-Path -LiteralPath $pythonExe)) { return }",
                          text, rel)
            # Env-var warning stays in the early function; the config
            # probe is split out of it.
            env_fn = text.split("function Show-CustomPipIndexWarning", 1)[1]
            env_fn = env_fn.split("function Show-PipConfigFileWarning",
                                  1)[0]
            self.assertIn("PIP_INDEX_URL", env_fn, rel)
            self.assertNotIn("pip config list", env_fn, rel)
        install = read("install.ps1")
        # Probe call only after $python resolved + ensurepip.
        self.assertLess(install.index("-m ensurepip"),
                        install.index("Show-PipConfigFileWarning $python"))
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        # Install flow: .venv interpreter, after venv creation/ensurepip.
        self.assertLess(setup.index("-m ensurepip"),
                        setup.index('Show-PipConfigFileWarning '
                                    '".venv\\Scripts\\python.exe"'))
        # Check mode: only if the .venv exe exists, never raw python/py.
        self.assertIn('if (Test-Path -LiteralPath $venvPythonCheck) '
                      '{ Show-PipConfigFileWarning $venvPythonCheck }',
                      setup)
        # install.sh: probe repeated after ensurepip if pip was absent.
        sh = read("install.sh")
        self.assertIn("show_pip_config() {", sh)
        self.assertIn('if [ "$PIP_CONFIG_PROBE_OK" -eq 0 ]; '
                      'then show_pip_config; fi', sh)
        self.assertLess(sh.index("-m ensurepip"),
                        sh.index('if [ "$PIP_CONFIG_PROBE_OK" -eq 0 ]'))

    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_profile_repair_symlink_mode_newline(self):
        # 2) Repair must not replace a symlinked profile, lose its
        # mode, or merge lines when the brew line lacks a final \n.
        sh = read("install.sh")
        body = sh.split("<<'PYEOF2'\n", 1)[1].split("\nPYEOF2", 1)[0]
        self.assertIn("path = os.path.realpath(path)", body)
        self.assertLess(body.index("shutil.copymode(path, tmp)"),
                        body.index("os.replace(tmp, path)"))
        self.assertIn("nb is None or ne is None", body)
        self.assertIn("os.unlink(tmp)", body)
        brew = "eval \"$(/opt/homebrew/bin/brew shellenv)\""
        export = "export PATH='/Users/x/.local/bin':$PATH"
        with tempfile.TemporaryDirectory() as td:
            real = pathlib.Path(td) / "real-profile"
            # Export first, brew last WITHOUT trailing newline.
            real.write_text(export + "\n" + brew, encoding="utf-8")
            os.chmod(real, 0o640)
            link = pathlib.Path(td) / "profile"
            link.symlink_to(real)
            subprocess.run([sys.executable, "-", str(link), brew, export],
                           input=body, text=True, check=True)
            self.assertTrue(link.is_symlink(),
                            "repair replaced the symlink itself")
            lines = real.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines, [brew, export],
                             "lines merged or order not repaired")
            self.assertTrue(
                real.read_text(encoding="utf-8").endswith("\n"))
            self.assertEqual(stat.S_IMODE(os.stat(real).st_mode), 0o640,
                             "profile mode not preserved")

    def test_profile_crlf_idempotence_awk(self):
        # 3) A CRLF profile must not duplicate lines on rerun.
        sh = read("install.sh")
        programs = re.findall(r"RF_LINE=\"\$[A-Z_]+\" awk '([^']+)'", sh)
        self.assertEqual(len(programs), 2, programs)
        for prog in programs:
            self.assertIn(r'sub(/\r$/, "", s)', prog)
        line = "export PATH='/Users/x/.local/bin':$PATH"
        with tempfile.TemporaryDirectory() as td:
            profile = pathlib.Path(td) / "profile"
            profile.write_bytes((line + "\r\n").encode("utf-8"))
            for prog in programs:
                rc = subprocess.run(
                    ["awk", prog, str(profile)],
                    capture_output=True,
                    env={**os.environ, "RF_LINE": line}).returncode
                self.assertEqual(rc, 0,
                                 "CRLF line not recognised as present")

    def test_qa_hook_wrapper_misses(self):
        # 4) Empty assignment, timeout no-arg flags, nice --adjustment N.
        spec = importlib.util.spec_from_file_location(
            "qa_reminder_6437", ROOT / "hooks" / "qa_reminder.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)

        def fires(cmd):
            return bool(hook.RENDER.search(hook._mask_quoted(cmd)))

        for cmd in ("FOO= reelforge render out.mp4",
                    "timeout --foreground 10 reelforge render out.mp4",
                    "timeout --preserve-status 10 reelforge render x",
                    "timeout --foreground --preserve-status 10 "
                    "reelforge render x",
                    "nice --adjustment 5 reelforge render x",
                    "nice --adjustment=-5 reelforge render x"):
            self.assertTrue(fires(cmd), cmd)
        for cmd in ("echo reelforge render",
                    "FOO= echo reelforge render",
                    "timeout --foreground 10 echo reelforge render",
                    "nice --adjustment 5 echo reelforge render",
                    "FOO=bar reelforge qa"):
            self.assertFalse(fires(cmd), cmd)

    def test_argument_hint_is_yaml_string(self):
        # 5) Unquoted [details] parses as a YAML list, not a string.
        for name in ("broll cinema distribute mix onboard qa reference "
                     "remake studio styles tracking voice").split():
            text = read(f".claude/commands/{name}.md")
            hint = next(l for l in text.splitlines()
                        if l.startswith("argument-hint:"))
            value = hint.split(":", 1)[1].strip()
            self.assertTrue(value.startswith("'") and
                            value.endswith("'"), (name, hint))
        # Every command's hint is a quoted string, never a YAML list.
        for path in sorted((ROOT / ".claude/commands").glob("*.md")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("argument-hint:"):
                    value = line.split(":", 1)[1].strip()
                    self.assertFalse(value.startswith("["),
                                     (path.name, line))
                    self.assertTrue(value[:1] in "'\"",
                                    (path.name, line))

    def test_install_ps1_first_ensurepip_is_the_protected_call(self):
        # The first "ensurepip" in install.ps1 must be the actual
        # invocation under ErrorActionPreference=Continue, not an
        # earlier comment mention (which broke the 6.4.20 guard).
        ps = read("install.ps1")
        self.assertEqual(ps.index("ensurepip"),
                         ps.index("-m ensurepip") + len("-m "))
        i = ps.index("-m ensurepip")
        self.assertIn('ErrorActionPreference = "Continue"',
                      ps[max(0, i - 400):i])

    def test_qa_hook_separate_argument_wrappers(self):
        # Wrappers whose option takes a separate argument, a trailing
        # --, and interpreter flags before -m must still fire; the
        # echo equivalents must not.
        spec = importlib.util.spec_from_file_location(
            "qa_reminder_6437b", ROOT / "hooks" / "qa_reminder.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)

        def fires(cmd):
            return bool(hook.RENDER.search(hook._mask_quoted(cmd)))

        for cmd in ("timeout -k 5 10 reelforge render x",
                    "timeout -s KILL 10 reelforge render x",
                    "env --unset=FOO reelforge render x",
                    "env -C /tmp reelforge render x",
                    "env --chdir=/tmp reelforge render x",
                    "sudo --preserve-env=PATH reelforge render x",
                    "nice --adjustment 5 -- reelforge render x",
                    "timeout 10 -- reelforge render x",
                    "python -u -m reelforge render x",
                    "python -X utf8 -m reelforge render x"):
            self.assertTrue(fires(cmd), cmd)
            self.assertFalse(fires("echo " + cmd), "echo " + cmd)
        for cmd in ("timeout -k 5 10 echo reelforge render",
                    "timeout -s KILL 10 echo reelforge render",
                    "env --unset=FOO echo reelforge render",
                    "env -C /tmp echo reelforge render",
                    "env --chdir=/tmp echo reelforge render",
                    "sudo --preserve-env=PATH echo reelforge render",
                    "nice --adjustment 5 -- echo reelforge render",
                    "timeout 10 -- echo reelforge render",
                    "python -u -m reelforge qa",
                    "python -X utf8 -m reelforge qa",
                    "python -c x -m reelforge render"):
            self.assertFalse(fires(cmd), cmd)

    def test_setup_venv_without_python_exe_is_recreated(self):
        # A .venv dir without Scripts\python.exe is broken: it must be
        # removed by the junction-safe path before `python -m venv`,
        # never reused with its stale packages.
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("function Remove-BrokenVenv", setup)
        # Definition + broken-python call + missing-python call.
        self.assertGreaterEqual(setup.count("Remove-BrokenVenv"), 3)
        branch = setup.index('} elseif (Test-Path ".venv") {')
        self.assertIn("has no Scripts\\python.exe",
                      setup[branch:branch + 800])
        self.assertIn("Remove-BrokenVenv", setup[branch:branch + 800])
        self.assertLess(branch, setup.index("-m venv .venv"))
        # The safe path: link checks before the recursive delete.
        fn = setup.split("function Remove-BrokenVenv", 1)[1]
        fn = fn.split("\nfunction ", 1)[0]
        self.assertLess(fn.index("LinkType"),
                        fn.index('Remove-Item -Recurse -Force ".venv"'))
        self.assertIn("refusing to delete recursively through them", fn)

    def test_resolved_check_blames_pip_config_redirect(self):
        # When the resolved check fails and pip config was reported,
        # the message must name a config target/prefix/root as the
        # likely cause, not only PATH shadowing.
        ps = read("install.ps1")
        self.assertIn("$pipConfigLines = "
                      "@(Show-PipConfigFileWarning $python)", ps)
        self.assertIn("return $cfg", ps)
        self.assertIn("'(^|\\.)(target|prefix|root)\\s*='", ps)
        self.assertIn("Likely cause: your pip config sets "
                      "target/prefix/root", ps)
        self.assertLess(ps.index("$pipConfigHint"),
                        ps.index("$resolvedCmd = Get-Command reelforge"))
        self.assertIn("does not resolve on PATH.$pipConfigHint", ps)
        self.assertIn("shadowing it on PATH.$pipConfigHint", ps)
        sh = read("install.sh")
        resolved = sh.split('RESOLVED="$(command -v reelforge', 1)[1]
        self.assertIn('case "${PIP_CONFIG_LIST:-}" in', resolved)
        for key in ('*".target="*', '*".prefix="*', '*".root="*'):
            self.assertIn(key, resolved)
        self.assertIn("Likely cause: your pip config sets "
                      "target/prefix/root", resolved)
        self.assertIn("check them for a", resolved)

    def test_machine_path_shadow_checks_ps1(self):
        # 6) PowerShell resolves reelforge.ps1 regardless of PATHEXT.
        install = read("install.ps1")
        self.assertIn('if ($pathExts -notcontains ".PS1") '
                      '{ $pathExts += ".PS1" }', install)
        self.assertLess(install.index('if ($pathExts -notcontains ".PS1")'),
                        install.index("foreach ($ext in $pathExts)"))


if __name__ == "__main__":
    unittest.main()
