"""Guards for the v6.4.34 plugin/installer-front audit findings.

1. install.sh Homebrew persistence judged PATH presence (not
   precedence) and accepted any substring mention of the prefix.
2. install.ps1 under irm|iex leaked functions/variables into the
   user's session.
3. Least-privilege: qa/doctor/onboard pre-approvals and agent scopes
   claiming read-only while preview/approval write artifacts.
4. PYTHONHOME/PYTHONPATH not neutralized; custom pip index/config
   silently redirected installs.
5. pip "latest" fallback fired on ANY failure, masking real errors.
6. Registry Path: OpenSubKey $null, undisposed key, REG_SZ %VAR%
   never converted, shadow check on the unexpanded entry.
7. QA hook missed time/command/exec/nice, sudo -u, quoted assignments
   and & $rf; hooks.json trusted the first silent exit 0.
8. render-example version regex disabled the skew guard silently;
   a symlinked macOS script cd'ed outside the clone.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_VARS = ("PIP_REQUIRE_VIRTUALENV", "PIP_USER", "PYTHONNOUSERSITE",
            "PYTHONHOME", "PYTHONPATH")
INDEX_VARS = ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_CONFIG_FILE")
PS_INSTALLERS = ("install.ps1", "scripts/windows/Setup-ReelForge.ps1")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def load_hook():
    spec = importlib.util.spec_from_file_location(
        "qa_reminder_6434", ROOT / "hooks" / "qa_reminder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BrewPersistenceTest(unittest.TestCase):
    def setUp(self):
        self.sh = read("install.sh")

    def test_persist_whenever_brew_found_not_path_presence(self):
        # Presence on the inherited PATH proves nothing about
        # precedence; shellenv prepends, so persist whenever brew
        # exists and the exact line is absent.
        self.assertNotIn('case ":$INHERITED_PATH:" in', self.sh)
        block = self.sh[self.sh.index('BREW_PERSIST=""'):]
        block = block[:block.index("\nfi\n")]
        self.assertIn('if [ -n "$BREW" ] && [ -n "$BREW_BIN" ]; then', block)
        self.assertIn("BREW_PERSIST=1", block)

    def test_idempotence_by_exact_shellenv_line(self):
        self.assertNotIn("index(s, bin)", self.sh)
        self.assertIn('RF_LINE="$BREW_LINE" awk', self.sh)
        self.assertIn("if (s == line) found = 1", self.sh)

    @unittest.skipUnless(shutil.which("awk"), "needs awk")
    def test_exact_line_awk_behavior(self):
        line = next(l for l in self.sh.splitlines()
                    if 'RF_LINE="$BREW_LINE" awk' in l)
        program = re.search(r"'([^']*)'", line).group(1)
        brew_line = 'eval "$(\'/opt/homebrew/bin/brew\' shellenv)"'
        cases = [
            (brew_line + "\n", True),
            ("  " + brew_line + "\n", True),
            ("# " + brew_line + "\n", False),          # commented out
            ('export PATH="$PATH:/opt/homebrew/bin"\n', False),  # append
            ('export PATH="/opt/homebrew/bin-extra:$PATH"\n', False),
            ("", False),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp, ".zprofile")
            for content, want in cases:
                profile.write_text(content, encoding="utf-8")
                out = subprocess.run(
                    ["awk", program, str(profile)],
                    capture_output=True, text=True, timeout=30,
                    env={**__import__("os").environ,
                         "RF_LINE": brew_line})
                # awk exits 0 only when the exact line was found.
                self.assertEqual(out.returncode == 0, want, content)


class InstallPs1ScriptblockTest(unittest.TestCase):
    def setUp(self):
        self.ps = read("install.ps1")

    def test_body_wrapped_and_invoked_with_cleanup(self):
        self.assertIn("$__reelforgeInstaller = {", self.ps)
        self.assertIn("try {\n    & $__reelforgeInstaller\n} finally {",
                      self.ps)
        self.assertIn(
            "Remove-Variable __reelforgeInstaller "
            "-ErrorAction SilentlyContinue", self.ps)

    def test_no_top_level_function_definitions(self):
        for line in self.ps.splitlines():
            self.assertFalse(line.startswith("function "), line)

    def test_exit_and_return_semantics_preserved_inside(self):
        body = self.ps[self.ps.index("$__reelforgeInstaller = {"):]
        self.assertIn("if ($PSCommandPath) { exit 2 }", body)
        self.assertIn("$global:LASTEXITCODE = 2", body)
        self.assertRegex(body, r"\$global:LASTEXITCODE = 2\s*\n\s*return")

    def test_brace_balance_outside_strings_and_here_string(self):
        # Small PowerShell-aware scanner: braces inside strings,
        # comments and the Add-Type here-string do not count.
        text = self.ps
        i, n, depth = 0, len(text), 0
        while i < n:
            if text.startswith("@'\n", i):
                end = text.index("\n'@", i)
                i = end + 3
                continue
            ch = text[i]
            if ch == "#":
                end = text.find("\n", i)
                i = n if end < 0 else end
                continue
            if ch in "'\"":
                quote = ch; i += 1
                while i < n:
                    if quote == '"' and text[i] == "`":
                        i += 2; continue
                    if text[i] == quote:
                        if i + 1 < n and text[i + 1] == quote:
                            i += 2; continue
                        i += 1; break
                    i += 1
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                self.assertGreaterEqual(depth, 0, text[max(0, i-80):i+80])
            i += 1
        self.assertEqual(depth, 0)

    @unittest.skipUnless(shutil.which("pwsh"), "needs pwsh to parse")
    def test_pwsh_parses_installers(self):
        for rel in PS_INSTALLERS + ("scripts/windows/Render-Example.ps1",):
            script = (
                "$t=$null;$e=$null;"
                "[void][System.Management.Automation.Language.Parser]::"
                f"ParseFile('{ROOT / rel}',[ref]$t,[ref]$e);"
                "if($e){$e|ForEach-Object{$_.Message};exit 1}")
            out = subprocess.run(["pwsh", "-NoProfile", "-Command", script],
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, rel + out.stdout + out.stderr)


class LeastPrivilegeTest(unittest.TestCase):
    def allowed(self, rel):
        return next(l for l in read(rel).splitlines()
                    if l.startswith("allowed-tools:"))

    def test_qa_command_has_no_edit(self):
        allowed = self.allowed(".claude/commands/qa.md")
        self.assertNotIn("Edit(", allowed)
        # qa writes qa.json: prompts since 6.4.52.
        self.assertNotIn("Bash(reelforge qa:*)", allowed)
        self.assertIn("Read(work/**)", allowed)

    def test_doctor_command_has_no_read(self):
        allowed = self.allowed(".claude/commands/doctor.md")
        self.assertNotIn("Read(", allowed)
        self.assertIn("Bash(reelforge doctor:*)", allowed)

    def test_onboard_plans_and_hands_off_only(self):
        text = read(".claude/commands/onboard.md")
        self.assertNotIn("Edit(output/**)", self.allowed(
            ".claude/commands/onboard.md"))
        self.assertNotIn("execute the full workflow", text)
        self.assertIn("only plans and offers", text)
        self.assertIn("hand off", text)
        self.assertIn("reelforge-editor", text)

    def test_agents_scope_honest_about_writes(self):
        analyst = read(".claude/agents/reference-analyst.md")
        self.assertIn("execute only analysis steps, with frame extraction", analyst)
        self.assertIn("not read-only", analyst)
        self.assertNotIn("read-only scope", analyst)
        qa = read(".claude/agents/reelforge-qa.md")
        self.assertNotIn("reelforge captions:*", qa)
        self.assertIn("not read-only", qa)
        self.assertIn("Caption regeneration", qa)
        self.assertIn("out of scope", qa)


class PythonEnvNeutralizedTest(unittest.TestCase):
    def test_install_sh_every_pip_and_probe(self):
        sh = read("install.sh")
        pip_lines = [l for l in sh.splitlines()
                     if '"$PY" -m pip' in l or '"$PY" -m ensurepip' in l]
        self.assertGreaterEqual(len(pip_lines), 4)
        for line in pip_lines:
            for var in ENV_VARS:
                self.assertIn(f"-u {var}", line, line)
        probes = [l for l in sh.splitlines()
                  if ('-c \'import sys' in l or 'SCRIPTS="$(' in l
                      or '"$EXPECTED" --version' in l
                      or '"$EXPECTED" doctor' in l)]
        self.assertGreaterEqual(len(probes), 6)
        for line in probes:
            self.assertIn("-u PYTHONHOME", line, line)
            self.assertIn("-u PYTHONPATH", line, line)

    def test_ps_clear_restore_lists_and_early_clear(self):
        for rel in PS_INSTALLERS:
            text = read(rel)
            for var in ENV_VARS:
                self.assertIn(f'"{var}"', text, rel)
            self.assertEqual(
                text.count(
                    '@("PIP_NO_DEPS", "PIP_REQUIRE_VIRTUALENV", "PIP_USER", '
                    '"PIP_TARGET", "PIP_PREFIX", "PIP_ROOT", '
                    '"PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT", '
                    '"PIP_REQUIRE_HASHES", "PIP_ONLY_BINARY", '
                    '"PIP_NO_BINARY", "PIP_PREFER_BINARY", '
                    '"PIP_NO_BUILD_ISOLATION", "PIP_EXISTS_ACTION", '
                    '"PIP_NO_COMPILE", "PIP_NO_INDEX", "PIP_LOG", "PIP_REQUIREMENT", "PIP_EDITABLE", "PIP_CONFIG_SETTINGS", "PIP_SRC", "PIP_REPORT", "PIP_DRY_RUN", "PIP_PRE", "PIP_PYTHON", "PIP_PLATFORM", "PIP_ABI", "PIP_IMPLEMENTATION", "PIP_PYTHON_VERSION", "PIP_IGNORE_REQUIRES_PYTHON", "PIP_FORCE_REINSTALL", "PIP_IGNORE_INSTALLED", "PIP_UPGRADE", "PIP_UPGRADE_STRATEGY", "PIP_BREAK_SYSTEM_PACKAGES", "PIP_GLOBAL_OPTION", "PIP_INSTALL_OPTION", "PIP_KEYRING_PROVIDER", "PIP_VERBOSE", "PIP_QUIET", "PIP_TIMEOUT", "PIP_RETRIES", "PIP_NO_CACHE_DIR", "PIP_ROOT_USER_ACTION", "PIP_USE_FEATURE", "PIP_USE_DEPRECATED", "PIP_CHECK_BUILD_DEPENDENCIES", "PIP_HASH", "PIP_NO_INPUT", "PIP_ISOLATED", "PIP_NO_CLEAN", "PIP_COMPILE", "PIP_NO_WARN_CONFLICTS", "PIP_NO_WARN_SCRIPT_LOCATION", "PIP_PROGRESS_BAR", "PIP_DEBUG", "PIP_USE_PEP517", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_COLOR", "PIP_NO_PYTHON_VERSION_WARNING", "FFREPORT", "OPENSSL_CONF", "OPENSSL_MODULES", "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND", "GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE_CURL", "PYTHONNOUSERSITE", '
                    '"PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE", '
                    '"PYTHONSAFEPATH", "PYTHONINSPECT", '
                    '"PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", '
                    '"PYTHONOPTIMIZE", "PYTHONDEBUG", '
                    '"PYTHONHASHSEED", "PYTHONIOENCODING", '
                    '"PYTHONUTF8", "PYTHONMALLOC", '
                    '"PYTHONWARNINGS", "PY_PYTHON", '
                    '"PY_PYTHON3", "PYTHONPYCACHEPREFIX", '
                    '"PYTHONDEVMODE", "PYTHONBREAKPOINT", '
                    '"PYTHONLEGACYWINDOWSFSENCODING", '
                    '"PYTHONLEGACYWINDOWSSTDIO", '
                    '"PYTHONCOERCECLOCALE", "CC", "CFLAGS", "LDFLAGS", '
                    '"ARCHFLAGS", "CL", "LINK", "INCLUDE", "LIB", '
                    '"TMPDIR", "TEMP", "TMP", "CXX", "CPPFLAGS", "AR", "LD", "RANLIB", "STRIP", "RUSTC", "RUSTC_WRAPPER", "RUSTFLAGS", "SDKROOT", "DEVELOPER_DIR", "MACOSX_DEPLOYMENT_TARGET", "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF", "GIT_TRACE2_CONFIG_PARAMS", "GIT_PAGER", "PAGER", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CONFIG_NOSYSTEM", "GIT_SSL_NO_VERIFY", "GIT_ALLOW_PROTOCOL", "GIT_EXEC_PATH", "GIT_SSH_COMMAND", "GIT_SSH", "GIT_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_PARAMETERS", "GIT_PROXY_COMMAND", "GIT_DIR", "GIT_WORK_TREE", "GIT_TEMPLATE_DIR", "GIT_SSL_CAINFO")'),
                2, rel)
        ps = read("install.ps1")
        # Cleared before the first Python probe, not just before pip.
        # Warn (reads env) then clear, both before first probe.
        self.assertLess(ps.index("Show-CustomPipIndexWarning\n"
                                 "    $__reelforgeSavedPipEnv = "
                                 "Clear-InstallerPipEnv"),
                        ps.index("function Test-Python"))
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertLess(setup.index("$savedPipEnv = Clear-InstallerPipEnv"),
                        setup.index('$hasPython = Test-Tool "python"'))
        # Restored before check-mode exits and in the install finally.
        self.assertRegex(setup, r"Restore-InstallerPipEnv \$savedPipEnv"
                                r"\s*\n\s*exit 0")
        self.assertRegex(setup, r"Restore-InstallerPipEnv \$savedPipEnv"
                                r"\s*\n\s*exit 2")
        self.assertRegex(setup, r"finally \{\s*\n\s*"
                                r"Restore-InstallerPipEnv")

    def test_custom_pip_index_warns_without_blocking(self):
        for rel in ("install.sh",) + PS_INSTALLERS:
            text = read(rel)
            for var in INDEX_VARS:
                self.assertIn(var, text, rel)
            self.assertIn("instead of plain PyPI", text, rel)
            self.assertIn("***@", text, rel)  # credentials redacted
        for rel in PS_INSTALLERS:
            text = read(rel)
            fn = text[text.index("function Show-CustomPipIndexWarning"):]
            fn = fn[:fn.index("\n    }\n") if rel == "install.ps1"
                    else fn.index("\n}\n")]
            self.assertNotIn("throw", fn, rel)
            self.assertNotIn("exit", fn, rel)


class PipFallbackOnlyVersionMissingTest(unittest.TestCase):
    def test_install_sh_classification(self):
        sh = read("install.sh")
        self.assertIn("pip_version_missing()", sh)
        self.assertIn('"No matching distribution found for '
                      'reelforge-claude-code"', sh)
        self.assertIn('"Could not find a version that satisfies the '
                      'requirement reelforge-claude-code"', sh)
        # 6.4.55: fail closed -- latest only on explicit opt-in.
        self.assertIn("REELFORGE_ALLOW_LATEST", sh)
        self.assertIn("NOT falling back to latest", sh)
        self.assertIn("pip_fail_incomplete", sh)
        self.assertIn("INCOMPLETE INSTALL", sh)
        self.assertNotIn("not installable yet; trying latest", sh)

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
    def test_install_sh_classifier_behavior(self):
        sh = read("install.sh")
        start = sh.index("pip_version_missing() {")
        fn = sh[start:sh.index("\n}\n", start) + 3]
        for output, want in (
                ("ERROR: No matching distribution found for "
                 "reelforge-claude-code[transcribe]==6.4.35", 0),
                ("ERROR: Could not find a version that satisfies the "
                 "requirement reelforge-claude-code==6.4.35", 0),
                # A dependency without a wheel names the dependency:
                # NOT a missing pin, no unpinned-latest fallback.
                ("ERROR: No matching distribution found for "
                 "faster-whisper==1.0", 1),
                ("ERROR: 401 Unauthorized", 1),
                ("ERROR: Failed to establish a new connection", 1)):
            out = subprocess.run(
                ["sh", "-c", fn + 'PIP_OUT="$1"; pip_version_missing',
                 "sh", output],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, want, output)

    def test_install_ps1_classification(self):
        ps = read("install.ps1")
        self.assertIn("function Invoke-PipInstall($spec)", ps)
        self.assertIn("2>&1", ps)
        self.assertIn("function Test-PipVersionMissing($result)", ps)
        self.assertIn('"No matching distribution found for '
                      'reelforge-claude-code', ps)
        self.assertRegex(
            ps, r"elseif \(Test-PipVersionMissing \$pipResult\) \{")
        self.assertRegex(
            ps, r"if \(\$pipResult\.ExitCode -ne 0 -and "
                r"\(Test-PipVersionMissing \$pipResult\)\) \{")
        self.assertIn('throw "INCOMPLETE INSTALL: pip install', ps)
        self.assertNotIn("not installable yet; trying latest", ps)


class RegistryPathTest(unittest.TestCase):
    def setUp(self):
        self.ps = read("install.ps1")

    def test_create_subkey_null_guard_and_dispose(self):
        self.assertNotIn(".OpenSubKey(", self.ps)
        self.assertIn('CreateSubKey("Environment")', self.ps)
        self.assertIn("if (-not $envKey) { throw", self.ps)
        self.assertRegex(self.ps, r"\} finally \{\s*\n\s*"
                                  r"\$envKey\.Dispose\(\)")

    def test_kind_normalized_when_percent_present(self):
        self.assertIn("GetValueKind", self.ps)
        self.assertIn("$kindNeedsFix", self.ps)
        self.assertRegex(
            self.ps, r"if \(\$newUserPath -ne \$userPath -or "
                     r"\$kindNeedsFix\) \{")
        self.assertIn("RegistryValueKind]::ExpandString", self.ps)

    def test_shadow_compares_expanded_entry(self):
        self.assertIn("$expandedEntry = "
                      "[Environment]::ExpandEnvironmentVariables"
                      "($cleanEntry)", self.ps)
        self.assertIn("(& $norm $expandedEntry) -ne (& $norm $scripts)",
                      self.ps)
        self.assertNotIn("(& $norm $cleanEntry)", self.ps)


class QaHookPrefixesTest(unittest.TestCase):
    def test_prefix_matrix(self):
        hook = load_hook()
        cases = [
            ("reelforge render a b", True),
            ("time reelforge render a", True),
            ("time -p reelforge render a", True),
            ("command reelforge render a", True),
            ("exec reelforge render a", True),
            ("nice reelforge render a", True),
            ("nice -n 10 reelforge render a", True),
            ("sudo reelforge render a", True),
            ("sudo -u user reelforge render a", True),
            ("sudo -E reelforge render a", True),
            ("sudo --user=user reelforge render a", True),
            ("sudo --user user reelforge render a", True),
            ('FOO="a b" reelforge render a', True),
            ("FOO='a b' reelforge render a", True),
            ("FOO=1 BAR=2 reelforge batch a", True),
            ("env FOO=1 reelforge render a", True),
            ("FOO=1 sudo -u user time reelforge render a", True),
            ("& $rf render a", True),
            ("& ${rf} render a", True),
            ("$rf render a", True),
            ("sudo python3 -m reelforge render a", True),
            ("cd x && time reelforge render a", True),
            ("echo reelforge render", False),
            ("time echo reelforge render", False),
            ("command -v reelforge render", False),
            ("sudo -u user echo reelforge render", False),
            ('FOO="a b" echo reelforge render', False),
            ("& $other render a", False),
            ('echo "x; reelforge render y"', False),
        ]
        for command, want in cases:
            got = bool(hook.RENDER.search(hook._mask_quoted(command)))
            self.assertEqual(got, want, command)

    def test_hooks_json_validates_candidates(self):
        cmd = json.loads(read("hooks/hooks.json"))["hooks"][
            "PostToolUse"][0]["hooks"][0]["command"]
        validate = ("-c 'import sys; raise SystemExit(0 if "
                    "sys.version_info >= (3, 8) else 1)'")
        self.assertEqual(cmd.count(validate), 2, cmd)
        self.assertIn(f'py -3 {validate}', cmd)
        self.assertIn(f'"$p" {validate}', cmd)
        # Validation gates the loop candidate before it is trusted.
        self.assertLess(cmd.index(f'"$p" {validate}'),
                        cmd.index('"$p" "$H"'))

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX sh")
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_silent_stub_does_not_end_search(self):
        cmd = json.loads(read("hooks/hooks.json"))["hooks"][
            "PostToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp, "bin"); bin_dir.mkdir()
            stub = bin_dir / "python3"
            stub.write_text("#!/bin/sh\n"
                            "if [ \"$1\" = \"-c\" ]; then exit 1; fi\n"
                            "exit 0\n", encoding="utf-8")
            stub.chmod(0o755)
            (bin_dir / "python").symlink_to(sys.executable)
            env = dict(os.environ,
                       PATH=f"{bin_dir}:/usr/bin:/bin",
                       CLAUDE_PLUGIN_ROOT=str(ROOT))
            payload = json.dumps(
                {"tool_input": {"command": "reelforge render a b"},
                 "cwd": str(ROOT)})
            out = subprocess.run(["sh", "-c", cmd], input=payload,
                                 capture_output=True, text=True,
                                 env=env, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("additionalContext", out.stdout)


class RenderExampleVersionTest(unittest.TestCase):
    def test_tolerant_regex_and_fail_on_unparseable(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn("version[[:space:]]*=[[:space:]]*", sh)
        self.assertIn("could not parse version from pyproject.toml", sh)
        self.assertNotIn('if [ -n "$CLONE_VERSION" ]', sh)
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertIn("'^version\\s*=\\s*\"([^\"]+)\"'", ps)
        self.assertNotIn("if ($cloneVersion -and", ps)

    def test_macos_symlink_resolution_and_clone_check(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn('while [ -L "$SCRIPT_PATH" ]', sh)
        self.assertIn("readlink", sh)
        self.assertIn("[ ! -f pyproject.toml ]", sh)
        self.assertIn("[ ! -f examples/transcript.json ]", sh)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_symlinked_script_parses_spaced_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp, "clone")
            (clone / "scripts" / "macos").mkdir(parents=True)
            (clone / "examples").mkdir()
            (clone / "examples" / "transcript.json").write_text(
                "{}", encoding="utf-8")
            shutil.copy(ROOT / "scripts" / "macos" / "render-example.sh",
                        clone / "scripts" / "macos" / "render-example.sh")
            bin_dir = Path(tmp, "bin"); bin_dir.mkdir()
            for name, body in (
                    ("ffmpeg", "exit 0"), ("ffprobe", "exit 0"),
                    ("reelforge",
                     'if [ "$1" = "--version" ]; then echo 1.0.0; fi')):
                tool = bin_dir / name
                tool.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                tool.chmod(0o755)
            link = Path(tmp, "render-example")
            link.symlink_to(clone / "scripts" / "macos"
                            / "render-example.sh")
            env = dict(os.environ,
                       PATH=f"{bin_dir}:/usr/bin:/bin")
            # Spaced version line: tolerant regex parses it, skew fires.
            (clone / "pyproject.toml").write_text(
                'version  =  "9.9.9"\n', encoding="utf-8")
            out = subprocess.run(["bash", str(link)], capture_output=True,
                                 text=True, env=env, timeout=30)
            self.assertEqual(out.returncode, 1)
            self.assertIn("version skew", out.stdout + out.stderr)
            self.assertIn("9.9.9", out.stdout + out.stderr)
            # Unparseable version: refuse instead of disabling the guard.
            (clone / "pyproject.toml").write_text(
                "[project]\nname = \"x\"\n", encoding="utf-8")
            out = subprocess.run(["bash", str(link)], capture_output=True,
                                 text=True, env=env, timeout=30)
            self.assertEqual(out.returncode, 1)
            self.assertIn("could not parse version",
                          out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
