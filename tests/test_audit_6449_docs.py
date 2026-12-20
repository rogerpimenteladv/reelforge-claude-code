import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return " ".join((ROOT / rel).read_text(encoding="utf-8").split())


class Audit6449DocsTests(unittest.TestCase):
    def test_studio_layers_are_alternatives_not_a_stack(self):
        text = read("docs/STUDIO.md")
        self.assertIn("never both competing in the same trecho", text)
        self.assertIn("lower-third only for the introduction", text)
        self.assertIn("counter only for the phrase", text)
        self.assertIn("ajuste aos tempos do seu vídeo", text)
        self.assertNotIn(
            "--captions work/captions.ass --overlay-ass work/kinetic.ass",
            text,
        )

    def test_retakes_are_propose_not_apply(self):
        text = read("docs/TRACKING-AUDIO.md")
        self.assertIn("propose-not-apply by default", text)
        self.assertIn("without `--edl` and `-o`", text)
        self.assertIn("only reports the proposed removals", text)
        self.assertIn("writes a new cleaned EDL copy", text)
        self.assertIn("never edits the original EDL in place", text)

    def test_plugin_routes_pin_engine_to_current_version(self):
        readme = read("README.md")
        version = re.search(r"\*\*v([0-9]+\.[0-9]+\.[0-9]+)\*\*", readme).group(1)
        pin = f"reelforge-claude-code=={version}"
        transcribe_pin = f"reelforge-claude-code[transcribe]=={version}"
        for rel in (
            "README.md",
            "README.pt-BR.md",
            "docs/FLOW.md",
            "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md",
        ):
            self.assertIn(pin, read(rel), rel)
        for rel in ("README.md", "README.pt-BR.md", "docs/FLOW.md"):
            self.assertIn(transcribe_pin, read(rel), rel)
        flow = read("docs/FLOW.md")
        self.assertIn("unpinned is fine on this Codex/engine-only route", flow)
        self.assertIn("no Claude Code plugin is loaded", flow)

    def test_ci_claims_are_qualified(self):
        qualifier = (
            "CI matrix Windows/macOS/Ubuntu; render smoke passes; "
            "badge currently red (guard tests require hardened workflows "
            "the integration cannot push) — see README honest status"
        )
        for rel in (
            "docs/BRAINSTORM.md",
            "docs/BENCHMARK.md",
            "docs/COMPARISON.md",
        ):
            self.assertIn(qualifier, read(rel), rel)

    def test_benchmark_consent_and_photoreal_qualifiers(self):
        text = read("docs/BENCHMARK.md")
        self.assertIn("procedural consent", text)
        self.assertIn("CLI does not verify the consent manifest", text)
        self.assertIn("depends on user-supplied assets/HDRI", text)
        self.assertIn("suitable GPU/render setup", text)


if __name__ == "__main__":
    unittest.main()
