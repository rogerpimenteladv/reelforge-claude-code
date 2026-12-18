import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
class PluginTests(unittest.TestCase):
    def test_manifests_valid_and_versioned(self):
        plugin = json.loads((ROOT/".claude-plugin/plugin.json").read_text(encoding='utf-8'))
        market = json.loads((ROOT/".claude-plugin/marketplace.json").read_text(encoding='utf-8'))
        self.assertEqual(plugin["name"], "reelforge-claude-code")
        self.assertEqual(market["plugins"][0]["name"], "reelforge-claude-code")
        self.assertEqual(plugin["version"], market["plugins"][0]["version"])
    def test_commands_skills_agents_hooks(self):
        self.assertEqual(len(list((ROOT/".claude/commands").glob("*.md"))), 15)
        self.assertEqual(len(list((ROOT/".claude/skills").glob("*/SKILL.md"))), 6)
        self.assertEqual(len(list((ROOT/".claude/agents").glob("*.md"))), 6)
        hooks = json.loads((ROOT/"hooks/hooks.json").read_text(encoding='utf-8'))
        self.assertIn("PostToolUse", hooks["hooks"])
        for f in (ROOT/".claude/commands").glob("*.md"):
            self.assertIn("allowed-tools", f.read_text(encoding='utf-8'), f.name)
if __name__ == "__main__":
    unittest.main()
