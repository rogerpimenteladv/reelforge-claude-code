"""Guards for v6.4.51 dashboard + plugin findings (audit 2026-12-20)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = (ROOT / "docs/index.html").read_text(encoding="utf-8")

CLEAR = ["PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT",
         "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO",
         "PYTHONCOERCECLOCALE"]
WARN = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy",
        "https_proxy", "all_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "PIP_CACHE_DIR"]


class TestDashboard6451(unittest.TestCase):
    def test_builder_prompt_qa_analysis_and_tracking_render(self):
        self.assertIn("passe --edl ${edl} --analysis work/analysis.json --captions work/captions.ass e --caption-size", DASH)
        self.assertIn("render/captions/studio/kinetic/broll/approval/QA/SEO "
                      "usam work/edl-clean.json", DASH)

    def test_benchmark_stars_marked_approx(self):
        for cell in ("<td>~1.403</td>", "<td>~10.821</td>", "<td>~1.581</td>"):
            self.assertIn(cell, DASH)

    def test_print_dashver_and_scene_hint(self):
        self.assertIn(".scenePreviewHint{display:none!important}", DASH)
        self.assertIn(".demoState,.dashVer,.install code,", DASH)
        self.assertIn('class="scenePreviewHint"', DASH)

    def test_caption_gallery_onload_kick(self):
        self.assertIn("im.onload=()=>{s.drawn=false;if(s.el&&s.el._rfKick)"
                      "s.el._rfKick()}", DASH)

    def test_scene_more_focus_not_lost(self):
        self.assertIn('id="sceneCount" tabindex="-1"', DASH)
        self.assertIn('$("#sceneCount").focus()', DASH)

    def test_label_in_name(self):
        self.assertIn('aria-label="Buscar (Ctrl/⌘ K) — abrir busca rápida"', DASH)
        self.assertIn('aria-label="EN — Idioma atual: português. '
                      'Trocar para inglês"', DASH)
        self.assertIn('"PT — Current language: English. '
                      'Switch to Portuguese"', DASH)


class TestPlugin6451(unittest.TestCase):
    def test_mcp_env_safepath(self):
        mcp = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
        env = mcp["mcpServers"]["reelforge"]["env"]
        # No PYTHONNOUSERSITE (6.4.52 correction): the installer
        # pip-installs with --user, so disabling the user site
        # would hide the reelforge package from its own MCP server.
        self.assertEqual(env, {"PYTHONSAFEPATH": "1"})
        codex = (ROOT / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("[mcp_servers.reelforge.env]", codex)
        self.assertIn('PYTHONSAFEPATH = "1"', codex)
        self.assertNotIn('PYTHONNOUSERSITE = "1"', codex)

    def test_hook_env_parity(self):
        hook = (ROOT / "hooks/hooks.json").read_text(encoding="utf-8")
        for var in ["PY_PYTHON", "PY_PYTHON3", "PYTHONHASHSEED",
                    "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC",
                    "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONWARNINGS",
                    "PYTHONNOUSERSITE"] + CLEAR:
            self.assertIn(var, hook)

    def test_installers_warn_and_clear_lists(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for var in CLEAR + WARN:
                self.assertIn(var, text, f"{var} missing in {rel}")

    def test_render_examples_clear_list(self):
        for rel in ("scripts/macos/render-example.sh",
                    "scripts/windows/Render-Example.ps1"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for var in CLEAR:
                self.assertIn(var, text, f"{var} missing in {rel}")

    def test_doctor_disclosure_and_single_quote_installer(self):
        doc = (ROOT / ".claude/commands/doctor.md").read_text(encoding="utf-8")
        for var in CLEAR + ["HTTP_PROXY", "SSL_CERT_FILE", "PIP_CACHE_DIR"]:
            self.assertIn(var, doc)
        self.assertIn("'${CLAUDE_PLUGIN_ROOT}/install.ps1'", doc)
        self.assertIn("'${CLAUDE_PLUGIN_ROOT}/install.sh'", doc)
        self.assertNotIn('"${CLAUDE_PLUGIN_ROOT}/install', doc)


if __name__ == "__main__":
    unittest.main()
