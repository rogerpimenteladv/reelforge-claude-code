"""v6.4.35 dashboard guards: SEO chapters, builder prompt order/flags,
honest QA card, MCP card wording. Found in the 2026-12-19 audit round:
chapters text contradicted distribute.py (first chapter is always at
00:00 and invalid lists are omitted), the equivalent prompt ordered
retakes after captions/studio and omitted --studio on qa/mix, the QA
card implied licenses/AI label/safe zones/probe were qa checks, and
the MCP card had a truncated phrase."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASH = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6435(unittest.TestCase):
    def test_seo_chapters_match_distribute(self):
        new = ("capítulos a cada ~20s de fala, o primeiro em 00:00; "
               "omitidos quando não formam lista válida do YouTube "
               "(≥3 capítulos, ≥10s entre eles e o último também "
               "com ≥10s até o fim da fala)")
        # card Capa + pacote SEO and the Entrega step
        self.assertEqual(DASH.count(new), 2)
        self.assertNotIn("o primeiro só se houver palavra após os 20s", DASH)

    def test_builder_prompt_retakes_before_captions_studio(self):
        self.assertIn(
            'Monte o plano antes da pausa (analyze, plan com --source input/source.mp4 para a duração exata, igual ao Bloco 1${track?", retakes/tracking":""}, '
            'captions${studio?", studio":""}', DASH)
        self.assertNotIn(
            'captions${studio?", studio":""}${track?", retakes/tracking":""}',
            DASH)

    def test_builder_prompt_edl_clean_note_extended(self):
        self.assertIn(
            "captions/studio/kinetic/broll/approval/QA/SEO usam "
            "work/edl-clean.json (EDL sem retakes; cada etapa quando "
            "ligada)", DASH)
        self.assertNotIn("captions/QA/SEO usam work/edl-clean.json", DASH)

    def test_builder_prompt_qa_and_mix_studio_flag(self):
        self.assertIn(
            '${studio?" e --studio work/studio.json":""} no reelforge qa',
            DASH)
        self.assertIn(
            'if($("#mixChk").checked&&studio)exec.push("no reelforge mix '
            'render passe --studio work/studio.json para incluir os cues '
            'de SFX do studio plan', DASH)

    def test_qa_card_honest(self):
        self.assertIn(
            "Licenças, rótulo de IA, zonas seguras e probe final fazem "
            "parte do fluxo (manifesto, lembrete, preview e probe — não "
            "são checagens do reelforge qa)", DASH)
        self.assertNotIn("probe final fazem parte do plano", DASH)

    def test_mcp_card_phrase(self):
        self.assertIn("sem copiar nada no clone", DASH)
        self.assertNotIn("sem copiar comando no clone", DASH)


if __name__ == "__main__":
    unittest.main()
