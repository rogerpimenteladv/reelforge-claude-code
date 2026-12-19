"""Guards: audit loop v6.4.36 dashboard findings."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6436(unittest.TestCase):
    def test_builder_version_gate_is_self_contained(self):
        # The copied block and the agent prompt must carry the number:
        # ">= the dashboard version" is unverifiable once pasted away.
        version = re.search(r'version = "([^"]+)"',
                            (ROOT / "pyproject.toml").read_text(
                                encoding="utf-8")).group(1)
        self.assertIn(f">= {version} (versão deste dashboard)", HTML)
        self.assertIn(f"versão {version} (a deste dashboard)", HTML)
        self.assertNotIn(">= a do dashboard", HTML)
        self.assertNotIn("versão indicada no dashboard", HTML)

    def test_doctor_does_not_abort_builder_block(self):
        # doctor exits 1 when ANY capability is missing (cinema/mix/
        # broll filters included); the block must warn and continue,
        # failing only at a command that really needs what is missing.
        self.assertIn("doctor incompleto: confira o JSON missing acima", HTML)
        self.assertRegex(HTML, r"reelforge doctor\\b")
        # Both shells: PowerShell Write-Host and sh echo variants.
        self.assertGreaterEqual(HTML.count("doctor incompleto"), 2)

    def test_linux_gets_shell_block_by_default(self):
        self.assertIn("Mac/Linux · Terminal (zsh/bash)", HTML)
        self.assertIn("/Mac|Linux|iPhone|iPad/i", HTML)

    def test_scene_preview_matches_scene_format(self):
        self.assertIn('"16:9":[640,360]', HTML)
        self.assertIn('"1:1":[480,480]', HTML)
        self.assertIn('"9:16":[360,640]', HTML)
        self.assertIn('s.title+" · "+s.format+', HTML)

    def test_no_time_placeholder_in_audit_log(self):
        import re as _re
        for rel in ("docs/AUDIT-LOOP.md", "CHANGELOG.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            # The historical mention of the filled placeholder is prose;
            # a placeholder timestamp looks like "(2026-12-19 16:xx".
            self.assertIsNone(_re.search(r"\(\d{4}-\d{2}-\d{2} \d{2}:xx", text), rel)

    def test_stats_aria_label_has_role(self):
        self.assertIn('<div class="stats" role="group" '
                      'aria-label="Números ao vivo">', HTML)


if __name__ == "__main__":
    unittest.main()
