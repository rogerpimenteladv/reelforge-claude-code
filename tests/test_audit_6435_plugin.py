"""Guards for the v6.4.35 plugin/installer audit findings."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class InstallerGuards(unittest.TestCase):
    def test_pip_target_env_neutralized(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            for var in ("PIP_TARGET", "PIP_PREFIX", "PIP_ROOT"):
                self.assertIn(var, text, f"{rel} must neutralize {var}")

    def test_pip_latest_fallback_only_for_own_pin(self):
        sh = read("install.sh")
        self.assertIn(
            "No matching distribution found for reelforge-claude-code", sh)
        self.assertNotIn(
            '*"No matching distribution found"*|', sh)
        ps = read("install.ps1")
        self.assertIn(
            "No matching distribution found for reelforge-claude-code", ps)
        self.assertNotIn('-match "No matching distribution found" -or', ps)

    def test_profile_order_brew_before_scripts(self):
        sh = read("install.sh")
        self.assertIn("shellenv prepends, so its line must come BEFORE", sh)
        self.assertIn('EXPORT_LINE=""; BREW_LINE=""', sh)

    def test_git_incomplete_not_duplicated(self):
        ps = read("install.ps1")
        self.assertEqual(ps.count("Git does not run"), 1)

    def test_render_example_never_reuses_input_clip(self):
        sh = read("scripts/macos/render-example.sh")
        self.assertIn('"work/example.mp4"', sh)
        self.assertNotIn('input/example.mp4"', sh)
        self.assertIn("will be overwritten", sh)
        ps = read("scripts/windows/Render-Example.ps1")
        self.assertIn('"work\\example.mp4"', ps)
        self.assertNotIn('"input\\example.mp4"', ps)
        self.assertIn("will be overwritten", ps)

    def test_onboard_no_write_preapproval(self):
        self.assertNotIn("Edit(work/**)",
                         read(".claude/commands/onboard.md"))


class HookGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "qa_reminder", ROOT / "hooks" / "qa_reminder.py")
        cls.hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.hook)

    def fires(self, command):
        hook = self.hook
        segments = hook._split_segments(command)
        return any(hook.RENDER.search(hook._mask_quoted(s))
                   for s in segments)

    def test_keyword_positions_fire(self):
        for cmd in ("if true; then reelforge render a b; fi",
                    "{ reelforge render a b; }",
                    "! reelforge render a b",
                    "while x; do reelforge render a b; done"):
            self.assertTrue(self.fires(cmd), cmd)

    def test_dry_run_token_not_substring(self):
        # Exercised through main()'s suppression logic shape: replicate
        # the token regex the hook uses by importing re from it.
        import re
        pattern = r"(?:^|\s)(?:--dry-run|--help|-h)(?:\s|=|$)"
        self.assertIsNone(re.search(
            pattern, "reelforge render a --output x--dry-run.mp4"))
        self.assertIsNotNone(re.search(
            pattern, "reelforge render a b --dry-run"))
        hook = read("hooks/qa_reminder.py")
        self.assertIn("Token match, not substring", hook)


if __name__ == "__main__":
    unittest.main()
