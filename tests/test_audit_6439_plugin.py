"""Audit 6.4.39 plugin/installer guards."""
import sys
import importlib.util
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SH = (ROOT / "install.sh").read_text(encoding="utf-8")
PS = (ROOT / "install.ps1").read_text(encoding="utf-8")
SETUP = (ROOT / "scripts/windows/Setup-ReelForge.ps1").read_text(
    encoding="utf-8")


class TestInstallSh(unittest.TestCase):
    def test_python_prefers_non_venv(self):
        self.assertIn("PY_FALLBACK", SH)
        self.assertIn("sys.prefix == sys.base_prefix", SH)

    @unittest.skipIf(sys.platform.startswith("win"),
                     "POSIX shell semantics (install.sh is macOS-only)")
    def test_credential_redaction_last_at(self):
        out = subprocess.run(
            ["sed", r"s#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g"],
            input="https://user:p@ss@host/x https://a:b@h2/y",
            capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "https://***@host/x https://***@h2/y")
        self.assertNotIn("[^/@]*@", SH)

    def test_stdin_protection(self):
        for needle in ('"$BREW" install python@3.12 </dev/null',
                       '"$BREW" install ffmpeg </dev/null',
                       '"$BREW" install git </dev/null',
                       "ensurepip --upgrade </dev/null",
                       "pip install --no-input",
                       '"$EXPECTED" doctor </dev/null'):
            self.assertIn(needle, SH)

    def test_scripts_candidate_executable(self):
        self.assertIn("os.X_OK", SH)

    def test_fish_move(self):
        self.assertIn("fish_add_path --move", SH)
        self.assertIn(r"fish_add_path (?:--move )?", SH)

    def test_profile_repair_marker_only(self):
        self.assertIn("is_managed_at", SH)
        self.assertIn("lines[i - 1].strip() == MARKER", SH)


class TestPowerShell(unittest.TestCase):
    def test_redaction_last_at(self):
        for text in (PS, SETUP):
            self.assertIn(r"-replace '://\S*@([^\s/]*)', '://***@$1'",
                          text)
            self.assertNotIn("[^/@]*@", text)

    def test_broadcast_return_checked(self):
        self.assertIn("$broadcast -eq [IntPtr]::Zero", PS)

    def test_python_prefers_non_venv(self):
        for text in (PS, SETUP):
            # v6.4.41: collect-all candidates, venv/Conda fallback only.
            self.assertIn("$fallback", text)
            self.assertIn("Test-VenvPython $candidate", text)

    def test_setup_no_false_green(self):
        self.assertIn("Setup does NOT change your PATH", SETUP)
        self.assertIn("$plainOk", SETUP)
        self.assertIn("-and $plainOk", SETUP)
        self.assertIn("$installedVersion", SETUP)
        self.assertIn("Plain 'reelforge' does not resolve on PATH",
                      SETUP)


class TestHookWrappers(unittest.TestCase):
    def _render(self, command):
        spec = importlib.util.spec_from_file_location(
            "qa_reminder", ROOT / "hooks/qa_reminder.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return bool(module.RENDER.search(module._mask_quoted(command)))

    def test_wrappers_fire(self):
        for command in ("stdbuf -oL reelforge render x",
                        "setsid reelforge render x",
                        "xargs -n1 reelforge render",
                        "xargs -0 reelforge render",
                        r"find . -name x -exec reelforge render {} \;"):
            self.assertTrue(self._render(command), command)

    def test_mentions_do_not_fire(self):
        for command in ("echo reelforge render",
                        "stdbuf -oL echo reelforge render"):
            self.assertFalse(self._render(command), command)


if __name__ == "__main__":
    unittest.main()
