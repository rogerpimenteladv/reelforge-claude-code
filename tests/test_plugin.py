import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
class PluginTests(unittest.TestCase):
    def test_manifests_valid_and_versioned(self):
        plugin = json.loads((ROOT/".claude-plugin/plugin.json").read_text())
        market = json.loads((ROOT/".claude-plugin/marketplace.json").read_text())
        self.assertEqual(plugin["name"], "reelforge-claude-code")
        self.assertEqual(market["plugins"][0]["name"], "reelforge-claude-code")
        self.assertEqual(plugin["version"], market["plugins"][0]["version"])
    def test_commands_skills_agents_hooks(self):
        self.assertEqual(len(list((ROOT/".claude/commands").glob("*.md"))), 12)
        self.assertEqual(len(list((ROOT/".claude/skills").glob("*/SKILL.md"))), 4)
        self.assertEqual(len(list((ROOT/".claude/agents").glob("*.md"))), 3)
        hooks = json.loads((ROOT/"hooks/hooks.json").read_text())
        self.assertIn("PostToolUse", hooks["hooks"])
        for f in (ROOT/".claude/commands").glob("*.md"):
            self.assertIn("allowed-tools", f.read_text(), f.name)
if __name__ == "__main__":
    unittest.main()
