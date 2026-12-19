"""Guards for the v6.4.23 docs audit round.

Classes of error locked here:
- B-roll matching sold as "semantic" when the code matches phrase
  tokens/keywords, not embeddings;
- QA selling loudness/caption-size parameters as measured pass/fail
  evidence, and the approval sheet described as a frame at every cut
  instead of one midpoint frame per segment;
- the studio design-rules checklist sold as planner-enforced;
- voice consent sold as guaranteed when the plan only flags
  requires_consent_manifest and the CLI never verifies a manifest,
  plus an OpenVoice template writing chunks where join_command
  never reads them;
- PT-BR README flow/pipeline-image parity drift vs the EN README;
- "Portuguese-first docs" when the technical docs are in English;
- "zero dependencies" with no core/optional-extras qualifier;
- shipped YouTube chapters (reelforge seo) still listed as Next;
- timeline export attributed to distribute instead of qa.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = {"CHANGELOG.md", "docs/AUDIT-LOOP.md", "docs/PROMPT-BANK.md"}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def norm(text):
    return re.sub(r"\s+", " ", text)


def md_files():
    out = []
    for p in sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").glob("*.md")):
        rel = p.relative_to(ROOT).as_posix()
        if rel not in EXCLUDE:
            out.append((rel, p.read_text(encoding="utf-8")))
    return out


NEGATIONS = ("no ", "not ", "never ", "without ", "sem ", "não ", "nunca ")


class BrollMatchingTest(unittest.TestCase):
    def test_no_semantic_claim_outside_negation(self):
        for rel, text in md_files():
            for m in re.finditer(r"semantic|semântic\w*", text, re.I):
                window = norm(text[max(0, m.start() - 40):m.start()]).lower()
                self.assertTrue(
                    any(n in window for n in NEGATIONS),
                    f"{rel}: unnegated semantic claim near {m.group(0)!r}",
                )

    def test_keyword_token_wording_present(self):
        self.assertIn("keyword/token phrase matching (no embeddings)",
                      norm(read("README.md")))
        self.assertIn("casamento por palavras-chave da frase (tokens, "
                      "sem embeddings)", norm(read("README.pt-BR.md")))
        self.assertIn("keyword/token phrase-matching plan (no embeddings)",
                      norm(read("docs/ROADMAP.md")))


class QaEvidenceTest(unittest.TestCase):
    def test_approval_sheet_is_midpoint_frame_per_segment(self):
        for rel, text in md_files():
            flat = norm(text).lower()
            for bad in ("frame at every cut", "frame per cut",
                        "frame em cada corte"):
                self.assertNotIn(bad, flat, f"{rel}: {bad!r}")
        self.assertIn("one frame per segment (midpoint)",
                      norm(read("README.md")))
        self.assertIn("um frame por segmento (ponto médio)",
                      norm(read("README.pt-BR.md")))
        self.assertIn("one frame per segment, midpoint",
                      norm(read("docs/WORKFLOWS.md")))

    def test_loudness_and_caption_size_are_targets_not_measured(self):
        self.assertIn("caption-size and loudness targets (parameter "
                      "check, not measured)", norm(read("README.md")))
        self.assertIn("alvos de tamanho da legenda e loudness (checagem "
                      "de parâmetro, não medidos)",
                      norm(read("README.pt-BR.md")))
        self.assertIn("loudness target -14 LUFS (parameter check, not "
                      "measured)", norm(read("docs/WORKFLOWS.md")))


class StudioChecklistTest(unittest.TestCase):
    def test_design_rules_are_checklist_not_enforced(self):
        studio = norm(read("docs/STUDIO.md"))
        self.assertIn("Design rules the checklist encodes — the agent "
                      "must verify each one", studio)
        self.assertNotIn("planner enforces", studio)


class VoiceConsentTest(unittest.TestCase):
    def test_consent_qualified_as_procedural_unverified(self):
        voice = norm(read("docs/VOICE.md"))
        self.assertIn("consent is procedural", voice)
        self.assertIn("CLI does not verify that a consent manifest "
                      "exists", voice)
        self.assertNotIn("guarantees the workflow, consent", voice)
        readme = norm(read("README.md"))
        self.assertIn("consent is procedural", readme)
        self.assertIn("does not verify that a consent manifest exists",
                      readme)
        pt = norm(read("README.pt-BR.md"))
        self.assertIn("consentimento é procedimental", pt)
        self.assertIn("CLI não verifica se o manifesto existe", pt)
        self.assertNotIn("garante workflow, consentimento", pt)

    def test_openvoice_template_writes_where_join_reads(self):
        voice = read("docs/VOICE.md")
        self.assertNotIn("work/voice/voice-", voice)
        self.assertNotIn('default="work/voice"', voice)
        self.assertNotIn("--out-dir work/voice", voice)
        self.assertIn('default="work"', voice)
        self.assertIn("work/voice-000.wav", voice)
        self.assertIn("join_command reads", norm(voice))


class PtParityTest(unittest.TestCase):
    def test_pt_flow_mirrors_en_clean_machine_and_delivery(self):
        en = norm(read("README.md"))
        pt = norm(read("README.pt-BR.md"))
        self.assertIn("Clean-machine installer first", en)
        self.assertIn("final video + caption pack", en)
        self.assertIn("Instalador de máquina limpa primeiro", pt)
        self.assertIn("vídeo final + pacote de legenda", pt)

    def test_pt_has_pipeline_image(self):
        self.assertIn("assets/pipeline.svg", read("README.md"))
        self.assertIn("assets/pipeline.svg", read("README.pt-BR.md"))


class PortugueseFirstTest(unittest.TestCase):
    PHRASE = ("Portuguese-first prompt bank, dashboard and PT README; "
              "technical docs in English")

    def test_qualified_wording_present(self):
        self.assertIn(self.PHRASE, norm(read("docs/COMPARISON.md")))
        self.assertIn(self.PHRASE, norm(read("docs/BRAINSTORM.md")))

    def test_no_portuguese_first_docs_claim(self):
        for rel, text in md_files():
            flat = norm(text)
            self.assertNotRegex(
                flat, r"Portuguese-first[^.]{0,60}\bdocs and examples\b",
                f"{rel}: Portuguese-first docs claim")


class ZeroDependenciesTest(unittest.TestCase):
    def test_zero_dependencies_always_qualified(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/COMPARISON.md"):
            flat = norm(read(rel))
            for m in re.finditer(r"[Zz]ero (?:Python )?depend\w*|"
                                 r"[Zz]ero dependências(?: Python)?", flat):
                window = flat[m.start():m.start() + 140]
                self.assertTrue(
                    ("in the core" in window or "no core" in window)
                    and "[transcribe]" in window
                    and "[tracking]" in window,
                    f"{rel}: unqualified zero-dependencies near "
                    f"{window[:80]!r}",
                )


class BrainstormChaptersTest(unittest.TestCase):
    def test_basic_chapters_shipped_next_is_improvement_only(self):
        text = read("docs/BRAINSTORM.md")
        shipped, _, rest = text.partition("## Next")
        self.assertIn("YouTube chapter markers (basic)", norm(shipped))
        self.assertIn("`reelforge seo` emits chapters", norm(shipped))
        nxt = norm(rest)
        self.assertIn("Chapter markers, improved:", nxt)
        self.assertNotIn("**Chapter markers** for YouTube", nxt)


class ArchitectureExportTest(unittest.TestCase):
    def test_timeline_export_belongs_to_qa_not_distribute(self):
        arch = norm(read("docs/ARCHITECTURE.md"))
        self.assertIn("`qa` (approval + self-check + timeline export)",
                      arch)
        self.assertIn("`distribute` (cover/SEO)", arch)
        self.assertNotIn("distribute` (cover/SEO/export)", arch)


if __name__ == "__main__":
    unittest.main()
