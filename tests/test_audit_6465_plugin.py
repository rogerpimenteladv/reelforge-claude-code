"""Guards v6.4.65 plugin/installers (front 4)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


BUILD = ("CXX CPPFLAGS AR LD RANLIB STRIP RUSTC RUSTC_WRAPPER RUSTFLAGS "
         "SDKROOT DEVELOPER_DIR MACOSX_DEPLOYMENT_TARGET").split()
GIT = ("GIT_TRACE2 GIT_TRACE2_EVENT GIT_TRACE2_PERF "
       "GIT_TRACE2_CONFIG_PARAMS GIT_PAGER PAGER GIT_OBJECT_DIRECTORY "
       "GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_INDEX_FILE GIT_COMMON_DIR "
       "GIT_CONFIG_NOSYSTEM GIT_SSL_NO_VERIFY GIT_ALLOW_PROTOCOL "
       "GIT_EXEC_PATH GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS "
       "GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM "
       "GIT_CONFIG_PARAMETERS GIT_PROXY_COMMAND GIT_DIR GIT_WORK_TREE "
       "GIT_TEMPLATE_DIR GIT_SSL_CAINFO").split()
BREW = ("HOMEBREW_PREFIX HOMEBREW_CELLAR HOMEBREW_REPOSITORY "
        "HOMEBREW_TEMP HOMEBREW_CACHE HOMEBREW_LOGS HOMEBREW_EDITOR "
        "HOMEBREW_BROWSER HOMEBREW_FORCE_BREWED_GIT "
        "HOMEBREW_FORCE_BREWED_CURL HOMEBREW_NO_AUTO_UPDATE").split()
PS = ("install.ps1", "scripts/windows/Setup-ReelForge.ps1")


class Installer6465Tests(unittest.TestCase):
    def test_build_and_git_denylist_all_installers(self):
        sh = read("install.sh")
        for var in BUILD + GIT:
            self.assertIn(var, sh, var)
        for rel in PS:
            text = read(rel)
            for var in BUILD + GIT:
                self.assertIn(f'"{var}"', text, f"{rel} {var}")
        doctor = read(".claude/commands/doctor.md")
        for var in BUILD + BREW:
            self.assertIn(var, doctor, var)

    def test_brew_env_cleared(self):
        sh = read("install.sh")
        for var in BREW:
            self.assertIn(var, sh, var)
        self.assertIn("unset " + " ".join(BREW), sh)

    def test_machine_shadow_skips_unc(self):
        ps = read("install.ps1")
        i = ps.index("Machine PATH precedes")
        seg = ps[i:i + 2000]
        self.assertIn("if ($expandedEntry -notmatch '^[A-Za-z]:[\\\\/]')",
                      seg)
        self.assertLess(seg.index("notmatch"), seg.index("Test-Path"))

    def test_scripts_dir_drive_letter_only(self):
        ps = read("install.ps1")
        self.assertIn("$scripts -notmatch '^[A-Za-z]:[\\\\/]'", ps)
        self.assertIn('"APPDATA", "LOCALAPPDATA", "USERPROFILE"', ps)

    def test_redaction_newline_bidi_cap(self):
        for rel in PS:
            text = read(rel)
            self.assertNotIn(r"-replace '[\x00-\x08\x0b-\x1f\x7f]', ''",
                             text, rel)
            self.assertIn(r"\u202a-\u202e", text, rel)
            self.assertIn("Substring(0, 500)", text, rel)

    def test_pathext_from_registry(self):
        for rel in PS:
            text = read(rel)
            self.assertIn('GetEnvironmentVariable("PATHEXT", "Machine")',
                          text, rel)
            self.assertNotIn("$env:PATHEXT", text, rel)

    def test_profile_not_regular_refused(self):
        sh = read("install.sh")
        self.assertIn('[ ! -f "$PROFILE" ]', sh)
        self.assertIn("1048576", sh)
        self.assertIn("st_nlink", sh)

    def test_hook_denylist_and_mcp_disclosure(self):
        hooks = read("hooks/hooks.json")
        for var in ("PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE",
                    "PYTHONDEBUG"):
            self.assertIn(var, hooks, var)
        self.assertIn("Inherited `PYTHONPATH`/`PYTHONHOME`",
                      read(".claude/commands/doctor.md"))

    def test_exe_machine_header_only(self):
        for rel in PS:
            text = read(rel)
            self.assertNotIn("ReadAllBytes", text, rel)
            self.assertIn("OpenRead($path)", text, rel)

    def test_render_example_push_in_try(self):
        text = read("scripts/windows/Render-Example.ps1")
        self.assertLess(text.index("try {"),
                        text.index("Push-Location"))
        self.assertIn("if ($__rfPushed) { Pop-Location }", text)


if __name__ == "__main__":
    unittest.main()
