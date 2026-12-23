"""Guards: audit loop v6.4.38 plugin/installer findings.

1) install.sh credential redaction: the sed had no g flag, so a
   value carrying two credentialed URLs leaked the second password.
2) Install-WithWinget retried winget without a scope (possibly an
   admin prompt) even when a working binary existed behind a broken
   shim; reinstalling never fixes that shadow.
3) install.sh profile order: an A/B/A scripts-dir flip-flop left the
   stale B export last in the profile, so it won in new terminals
   even though the current install is A.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PS_INSTALLERS = ("install.ps1", "scripts/windows/Setup-ReelForge.ps1")
MARKER = "# ReelForge PATH (added by install.sh)"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def profile_body():
    sh = read("install.sh")
    return sh.split("<<'PYEOF2'\n", 1)[1].split("\nPYEOF2", 1)[0]


def run_profile_repair(profile, brew, export):
    subprocess.run([sys.executable, "-", str(profile), brew, export],
                   input=profile_body(), text=True, check=True,
                   capture_output=True)


class SedRedactionGlobalTest(unittest.TestCase):
    def test_both_redactions_use_g_flag(self):
        sh = read("install.sh")
        exprs = re.findall(r"sed '(s#://[^']*)'", sh)
        self.assertEqual(len(exprs), 14, exprs)
        for expr in exprs:
            self.assertTrue(expr.endswith("#g"), expr)

    @unittest.skipUnless(shutil.which("sed"), "sed not available")
    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_second_credentialed_url_also_redacted(self):
        sh = read("install.sh")
        exprs = re.findall(r"sed '(s#://[^']*)'", sh)[:2]
        value = ("https://user:secret1@mirror.example "
                 "https://user2:secret2@other.example")
        out = value
        for expr in exprs:
            out = subprocess.run(["sed", expr], input=out, text=True,
                                 capture_output=True, check=True).stdout
        self.assertNotIn("secret1", out)
        self.assertNotIn("secret2", out)
        self.assertEqual(out.count("://***@"), 2, out)


class WingetShadowRetryTest(unittest.TestCase):
    def test_shadowed_working_binary_skips_no_scope_retry(self):
        for rel in PS_INSTALLERS:
            text = read(rel)
            # Retry only when some binary has NO working copy: the
            # old condition retried on any verification failure.
            self.assertNotRegex(
                text, r"if \(\$scope[^\n]*-not \$verifyRuns\) \{", rel)
            self.assertIn("-not $verifyRuns -and $retryUseful) {",
                          text, rel)
            # Shadowed-only failure: no retry, tell the user to
            # remove/reorder the broken entry instead.
            self.assertIn("-not $verifyRuns -and "
                          "$shadowedTools.Count -gt 0) {", text, rel)
            self.assertIn("Not retrying winget without a scope",
                          text, rel)
            self.assertIn("Remove/reorder the broken PATH entry",
                          text, rel)
            self.assertIn("even as administrator, will not fix "
                          "the shadow", text, rel)
            # Per-binary diagnosis: shadowed collects, anything
            # neither ok nor shadowed (missing) makes retry useful,
            # so ffmpeg-shadowed + ffprobe-missing still retries.
            self.assertIn('$toolDiagnosis = "missing"', text, rel)
            self.assertLess(text.index('$toolDiagnosis = "missing"'),
                            text.index("if (-not (Test-ToolRuns "
                                       "$verifyCommand $verifyArgs))"),
                            rel)
            self.assertIn('if ($toolDiagnosis -eq "shadowed") '
                          '{ $shadowedTools += $verifyCommand }',
                          text, rel)
            self.assertIn('elseif ($toolDiagnosis -ne "ok") '
                          '{ $retryUseful = $true }', text, rel)

    def test_test_tool_runs_publishes_diagnosis_in_caller_scope(self):
        for rel in PS_INSTALLERS:
            text = read(rel)
            for value in ("missing", "ok", "shadowed"):
                self.assertIn(
                    'Set-Variable -Name toolDiagnosis -Value "%s" '
                    '-Scope 1' % value, text, rel)
            # Caller scope, never a global leaking into the user's
            # session under `irm ... | iex`.
            self.assertNotIn("$global:toolDiagnosis", text, rel)
            # The shadow warning naming both paths is kept.
            self.assertIn("shadows the working $name at", text, rel)


class ProfileFlipFlopTest(unittest.TestCase):
    A = "export PATH='/Users/x/Library/Python/3.11/bin':$PATH"
    B = "export PATH='/Users/x/Library/Python/3.12/bin':$PATH"
    BREW = 'eval "$(/opt/homebrew/bin/brew shellenv)"'

    def test_repair_runs_without_brew_line(self):
        sh = read("install.sh")
        # The current-export ordering must be repaired even when no
        # brew line is being persisted this run.
        self.assertIn('if [ -n "$PROFILE" ] && [ -n "$EXPORT_LINE" ] '
                      '&& [ -f "$PROFILE" ]; then', sh)
        body = profile_body()
        self.assertIn('errors="surrogateescape"', body)
        self.assertIn("path = os.path.realpath(path)", body)
        self.assertLess(body.index("shutil.copymode(path, tmp)"),
                        body.index("os.replace(tmp, path)"))

    def test_flip_flop_current_export_ends_last(self):
        with tempfile.TemporaryDirectory() as td:
            profile = pathlib.Path(td) / "profile"
            # A installed, then B, now A again; a latin-1 comment
            # must survive byte-for-byte.
            profile.write_bytes(
                ("# coment\xe1rio\n" + MARKER + "\n" + self.A + "\n"
                 + self.BREW + "\n" + MARKER + "\n" + self.B + "\n"
                 ).encode("latin-1"))
            run_profile_repair(profile, self.BREW, self.A)
            raw = profile.read_bytes()
            self.assertIn(b"# coment\xe1rio\n", raw)
            lines = raw.decode("latin-1").splitlines()
            self.assertEqual(lines.count(self.A), 1, lines)
            self.assertEqual(lines[-1], self.A, lines)
            self.assertEqual(lines[-2], MARKER, lines)
            self.assertLess(lines.index(self.BREW),
                            lines.index(self.A), lines)
            self.assertLess(lines.index(self.B),
                            lines.index(self.A), lines)
            # Flip back to B: B must end last again.
            run_profile_repair(profile, self.BREW, self.B)
            lines = profile.read_bytes().decode(
                "latin-1").splitlines()
            self.assertEqual(lines.count(self.B), 1, lines)
            self.assertEqual(lines[-1], self.B, lines)
            self.assertLess(lines.index(self.A),
                            lines.index(self.B), lines)

    def test_already_last_is_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            profile = pathlib.Path(td) / "profile"
            content = (self.BREW + "\n" + MARKER + "\n" + self.A
                       + "\n").encode("utf-8")
            profile.write_bytes(content)
            run_profile_repair(profile, self.BREW, self.A)
            self.assertEqual(profile.read_bytes(), content)

    def test_commented_old_export_does_not_trigger_move(self):
        with tempfile.TemporaryDirectory() as td:
            profile = pathlib.Path(td) / "profile"
            content = (MARKER + "\n" + self.A + "\n#" + self.B
                       + "\n").encode("utf-8")
            profile.write_bytes(content)
            run_profile_repair(profile, self.BREW, self.A)
            self.assertEqual(profile.read_bytes(), content)

    def test_fish_flip_flop_and_crlf(self):
        fish_a = "fish_add_path '/Users/x/.local/bin'"
        fish_b = "fish_add_path '/opt/homebrew/bin'"
        with tempfile.TemporaryDirectory() as td:
            profile = pathlib.Path(td) / "config.fish"
            profile.write_bytes(
                (MARKER + "\n" + fish_a + "\n" + MARKER + "\n"
                 + fish_b + "\n").encode("utf-8"))
            run_profile_repair(profile, "", fish_a)
            lines = profile.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[-1], fish_a, lines)
            self.assertLess(lines.index(fish_b),
                            lines.index(fish_a), lines)
            # CRLF profile: moved lines keep CRLF endings.
            profile.write_bytes(
                (MARKER + "\r\n" + self.A + "\r\n" + MARKER
                 + "\r\n" + self.B + "\r\n").encode("utf-8"))
            run_profile_repair(profile, self.BREW, self.A)
            raw = profile.read_bytes()
            self.assertTrue(raw.endswith(
                (self.A + "\r\n").encode("utf-8")), raw)
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))


if __name__ == "__main__":
    unittest.main()
