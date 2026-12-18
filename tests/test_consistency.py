"""Loop guard: every surface must agree on counts and version."""
import json, pathlib, re, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class Consistency(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(list(ROOT.glob('.claude/commands/*.md'))), 15)
        self.assertEqual(len(list(ROOT.glob('.claude/skills/*/SKILL.md'))), 6)
        self.assertEqual(len(list(ROOT.glob('.claude/agents/*.md'))), 6)
    def test_version_everywhere(self):
        v = re.search(r'version = "([\d.]+)"', (ROOT/'pyproject.toml').read_text()).group(1)
        for f in ['src/reelforge/__init__.py']:
            self.assertIn(v, (ROOT/f).read_text())
        self.assertEqual(json.loads((ROOT/'.claude-plugin/plugin.json').read_text())['version'], v)
        self.assertEqual(json.loads((ROOT/'.claude-plugin/marketplace.json').read_text())['plugins'][0]['version'], v)
    def test_no_stale_surfaces(self):
        stale = ['<b>50</b> testes','58 unit tests','58 testes','v6.1.1','3.0.0','50 testes','v4.5','Windows-first','12 commands','12 slash','4 skills','3 agents','MCP 8','8 tools']
        for name in ['README.md','README.pt-BR.md','CLAUDE.md','AGENTS.md','docs/index.html','docs/ECOSYSTEM.md']:
            t = (ROOT/name).read_text()
            for s in stale: self.assertNotIn(s, t, f'{s} in {name}')
    def test_modes_and_codex_everywhere(self):
        for name in ['README.md','CLAUDE.md','AGENTS.md','docs/index.html','docs/ECOSYSTEM.md']:
            t = (ROOT/name).read_text()
            self.assertIn('Codex', t, name)
if __name__ == '__main__': unittest.main()
