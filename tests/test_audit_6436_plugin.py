"""Guards: audit loop v6.4.36 plugin/installer findings."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Plugin6436(unittest.TestCase):
    def test_caption_qa_skill_does_not_preapprove_captions(self):
        # The QA agent preloads this skill while declaring caption
        # regeneration out of scope; the skill must not pre-approve it.
        skill = read(".claude/skills/caption-qa/SKILL.md")
        allowed = next(l for l in skill.splitlines()
                       if l.startswith("allowed-tools:"))
        self.assertNotIn("reelforge captions", allowed)
        self.assertIn("NOT pre-approved", skill)

    def test_pip_no_deps_neutralized_and_config_surfaced(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("PIP_NO_DEPS", text, rel)
            self.assertIn("PIP_FIND_LINKS", text, rel)
            self.assertIn("PIP_TRUSTED_HOST", text, rel)
            self.assertIn("pip config list", text, rel)
            # pip success is not enough: faster_whisper must import.
            self.assertIn("import faster_whisper", text, rel)

    def test_setup_check_mode_not_false_green_core_only(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("[missing] [transcribe] extra", setup)
        self.assertIn("-and $transcribeOk", setup)
        self.assertIn("core-only install", setup)

    def test_install_sh_profile_repair_robust(self):
        sh = read("install.sh")
        self.assertIn('errors="surrogateescape"', sh)
        self.assertIn("def last_idx", sh)
        self.assertIn("os.replace(tmp, path)", sh)
        self.assertIn("could not be repaired", sh)
        self.assertNotIn("PYEOF2' || true", sh)

    def test_hook_fires_in_shell_positions_and_wrappers(self):
        spec = importlib.util.spec_from_file_location(
            "qa_reminder", ROOT / "hooks" / "qa_reminder.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        for cmd in ("if reelforge render a b", "elif reelforge render a",
                    "while reelforge batch x", "until reelforge render a",
                    "then ! reelforge render a",
                    "case x in y) reelforge render a;; esac",
                    "timeout 600 reelforge render a",
                    "caffeinate -i reelforge render a",
                    "nohup reelforge render a"):
            self.assertTrue(
                hook.RENDER.search(hook._mask_quoted(cmd)), cmd)
        self.assertFalse(hook.RENDER.search(
            hook._mask_quoted("echo reelforge render a")))

    def test_render_example_venv_message(self):
        script = read("scripts/macos/render-example.sh")
        self.assertIn(".venv/bin/python -m pip install -e .", script)
        self.assertNotIn("(./install.sh or pip install -e .)", script)


if __name__ == "__main__":
    unittest.main()
