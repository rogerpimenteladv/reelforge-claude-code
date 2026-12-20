"""Guards for the v6.4.44 plugin/installer audit round."""
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TestAudit6444Plugin(unittest.TestCase):
    def test_setup_namespaced_commands_need_plugin_install(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("/plugin marketplace add rogerpimenteladv/reelforge-claude-code", setup)
        self.assertIn("/plugin install reelforge-claude-code@reelforge", setup)
        # check mode must not claim everything without the plugin caveat
        self.assertIn("does not install or verify the Claude Code plugin", setup)

    def test_store_python_never_permanent(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("function Test-StorePython", text, rel)
            self.assertIn("microsoft", text.lower(), rel)
            self.assertIn("windowsapps", text.lower(), rel)
            self.assertIn("Skipping Microsoft Store Python", text, rel)

    def test_hook_matcher_covers_mcp_and_no_double_run(self):
        hooks = json.loads(read("hooks/hooks.json"))
        entry = hooks["hooks"]["PostToolUse"][0]
        self.assertIn("mcp__", entry["matcher"])
        self.assertIn("reelforge", entry["matcher"])
        cmd = entry["hooks"][0]["command"]
        self.assertIn('RC=$?', cmd)
        self.assertIn('if [ "$RC" -eq 0 ]', cmd)

    def test_qa_reminder_mcp_render_fires_plan_and_dry_do_not(self):
        def run(payload):
            proc = subprocess.run(
                [sys.executable, str(ROOT / "hooks/qa_reminder.py")],
                input=json.dumps(payload), capture_output=True, text=True,
                encoding="utf-8", timeout=30)
            return proc.stdout
        out = run({"tool_name": "mcp__plugin_reelforge-claude-code_reelforge__reelforge_render",
                   "tool_input": {}, "cwd": "/tmp"})
        self.assertIn("additionalContext", out)
        out = run({"tool_name": "mcp__plugin_reelforge-claude-code_reelforge__reelforge_cinema_plan",
                   "tool_input": {}})
        self.assertEqual(out, "")
        out = run({"tool_name": "mcp__x_reelforge__render",
                   "tool_input": {"dry_run": True}})
        self.assertEqual(out, "")

    def test_render_example_warns_before_removal(self):
        ps1 = read("scripts/windows/Render-Example.ps1")
        warn = ps1.index("already exists and will be overwritten")
        loop = ps1.index("foreach ($smokeOut")
        self.assertLess(warn, loop)
        self.assertEqual(ps1.count("already exists and will be overwritten"), 1)
        sh = read("scripts/macos/render-example.sh")
        self.assertLess(sh.index("already exists and will be overwritten"),
                        sh.index("for smoke_out"))
        self.assertEqual(sh.count("already exists and will be overwritten"), 1)

    def test_agents_md_pip_pin_and_skill_namespaced(self):
        agents = read("AGENTS.md")
        # Codex/engine-only route: unpinned on purpose (no plugin
        # version to match); the pin lives on the plugin route.
        self.assertIn("unpinned on purpose", agents)
        self.assertNotIn("reelforge-claude-code==", agents)
        director = read(".claude/agents/cinema-director.md")
        self.assertIn("reelforge-claude-code:cinema-films skill", director)

    def test_doctor_homebrew_qualified(self):
        doctor = read(".claude/commands/doctor.md")
        self.assertNotIn("it fails without it", doctor)
        self.assertIn("only needed if", doctor)
        self.assertIn("INCOMPLETE, exit 2", doctor)


if __name__ == "__main__":
    unittest.main()
