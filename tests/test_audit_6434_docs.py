"""Guards for the v6.4.34 docs fixes.

Textual guards only: no version or unit-test count is hard-coded, so
the orchestrator's version/count bump does not break this file.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def status_section(text, heading, next_heading):
    start = text.index(heading)
    end = text.index(next_heading, start)
    return flat(text[start:end])


class VoiceQaGates(unittest.TestCase):
    def test_voice_doc_lists_sample_rate_and_rms_gates(self):
        voice = flat(read("docs/VOICE.md"))
        # voice.py gates: rate < 16000 and rms < 0.03 ("signal too quiet").
        self.assertIn("16 kHz", voice)
        self.assertIn("signal too quiet", voice)
        self.assertIn("RMS", voice)
        self.assertIn("0.03", voice)


class BrollFolderCreation(unittest.TestCase):
    def test_broll_docs_create_folder_before_examples(self):
        for rel in ("docs/MOTION-BROLL-3D.md", "docs/STUDIO.md"):
            with self.subTest(doc=rel):
                text = read(rel)
                self.assertIn("mkdir -p assets/broll", text)
                self.assertIn(
                    "New-Item -ItemType Directory -Force assets/broll", text)
                # Creation is a prerequisite, stated before the first
                # runnable broll example that reads the folder (a mere
                # command mention in a table does not count).
                example = re.search(
                    r"reelforge broll (?:scan|plan) --folder", text)
                self.assertIsNotNone(example)
                self.assertLess(text.index("mkdir -p assets/broll"),
                                example.start())


class ReadmeParity(unittest.TestCase):
    def test_top_links_mirrored_en_pt(self):
        en, pt = read("README.md"), read("README.pt-BR.md")
        en_top = en[:en.index("## Install")]
        pt_top = pt[:pt.index("## Instalação")]
        for doc in ("docs/STUDIO.md", "docs/BENCHMARK.md",
                    "docs/SCENE-LIBRARY.md", "docs/PROMPT-BANK.md",
                    "docs/COMPARISON.md"):
            with self.subTest(doc=doc):
                self.assertIn(doc, en_top)
                self.assertIn(doc, pt_top)

    def test_honest_status_counts_mirrored_en_pt(self):
        en = status_section(read("README.md"),
                            "## Honest status", "## Contributing")
        pt = status_section(read("README.pt-BR.md"),
                            "## Status honesto", "## Contribuindo")
        for phrase in ("15 slash commands", "6 skills", "6 agents",
                       "9 tools", "52 cinema templates", "24 styles",
                       "868", "dashboard"):
            with self.subTest(en_phrase=phrase):
                self.assertIn(phrase, en)
        for phrase in ("15 comandos", "6 skills", "6 agentes",
                       "9 ferramentas", "52 templates cinema",
                       "24 estilos", "868", "dashboard"):
            with self.subTest(pt_phrase=phrase):
                self.assertIn(phrase, pt)
        # Same unit-test count in both languages, whatever it is.
        en_tests = re.search(r"(\d+) unit tests", en)
        pt_tests = re.search(r"(\d+) testes", pt)
        self.assertIsNotNone(en_tests)
        self.assertIsNotNone(pt_tests)
        self.assertEqual(en_tests.group(1), pt_tests.group(1))


class CiStatusNotStale(unittest.TestCase):
    def test_no_hardcoded_ci_run_range(self):
        en = status_section(read("README.md"),
                            "## Honest status", "## Contributing")
        pt = status_section(read("README.pt-BR.md"),
                            "## Status honesto", "## Contribuindo")
        for section in (en, pt):
            self.assertIsNone(re.search(r"runs #\d+", section))
            self.assertIsNone(re.search(r"#\d+\s*-\s*#\d+", section))
        # Staleness-proof wording plus the cause, in both languages.
        self.assertIn("currently red", en)
        self.assertIn("guard tests require hardened workflow", en)
        self.assertIn("no workflows permission", en)
        self.assertIn("atualmente vermelho", pt)
        self.assertIn("guard tests exigem workflows endurecidos", pt)
        self.assertIn("sem permissão workflows", pt)


if __name__ == "__main__":
    unittest.main()
