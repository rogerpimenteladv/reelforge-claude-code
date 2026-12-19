"""Loop guard v6.4.22 (dashboard front): builder em dois blocos fail-fast
com pausa de aprovação, grafo ligado, geometria sem empilhar, avisos de
interação, claims qualificados, prompts honestos, acessibilidade, demos
com saída própria, chips grade-only, I18N de botões, links relativos e
ecossistema linkado com licença.

Found 2026-12-18: builder era um bloco só sem fail-fast nem pausa, o
grafo não ligava analyze->qa/broll catalog/seo edl/preview final, os
defaults empilhavam brand+lower-third+legenda na mesma faixa, punch-in
com contain/blur e tracking com fit!=cover não avisavam, §12/§13
prometiam "superando/até passar" sem qualificar, prompts vendiam match
semântico/manifesto assinado/QA do MP4, karaoke-box do simulador não
tinha caixa dourada, og/cada-camada/easing exageravam, tabelas sem
tblwrap, âncoras sob a nav, cards não focáveis, canvas ignorava
reduced-motion, modal sem foco, demos sem -o/--title/feedback, chips
sem dizer grade-only e com tooltip congelado, botões fora do I18N,
links docs/*.md quebrados a partir de docs/ e os 13 repos sem link/
licença.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASH = (ROOT / "docs/index.html").read_text(encoding="utf-8")
BANK = (ROOT / "docs/PROMPT-BANK.md").read_text(encoding="utf-8")
PROMPTS_SRC = ((ROOT / "src/reelforge/prompts.py").read_text(encoding="utf-8")
               + (ROOT / "src/reelforge/prompts_extra.py").read_text(encoding="utf-8"))


class Dashboard6422(unittest.TestCase):
    def test_builder_two_blocks_fail_fast_approval_pause(self):
        for needle in ['id="cmds1"', 'id="cmds2"', 'id="copyCmds1"',
                       'id="copyCmds2"', 'id="osSel"',
                       "$ErrorActionPreference = 'Stop'", '"( set -e',
                       "PAUSA DE APROVAÇÃO", "work/approval.html"]:
            self.assertIn(needle, DASH, needle)
        self.assertNotIn('id="cmds"', DASH)

    def test_builder_graph_is_wired(self):
        for needle in ["reelforge analyze work/transcript.json -o work/analysis.json",
                       "reelforge qa --edl ${edl} --analysis work/analysis.json",
                       "reelforge broll plan --catalog work/catalog.json",
                       "reelforge seo work/transcript.json --edl ${edl}",
                       "reelforge approval --source ${renderSource}",
                       'reelforge preview ${current} --times ${previewTimes.join(",")}${nonVert?" --no-safe-zones":""} --out-dir work/preview-final',
                       "tipografia ASS manual, arquivo separado sempre 1080×1920, mesmo com outro preset, para queimar sobre um frame escolhido"]:
            self.assertIn(needle, DASH, needle)
        self.assertNotIn("broll plan --folder", DASH)

    def test_geometry_defaults_do_not_stack(self):
        self.assertIn('id="lowerChk">', DASH)  # off by default
        self.assertNotIn('id="lowerChk" checked', DASH)
        self.assertIn("sem --brand: brand e lower-third ocupam a mesma faixa", DASH)
        self.assertNotIn('--brand \\"Sua marca\\"', DASH)
        self.assertIn("--start 3.2", DASH)
        self.assertIn("kinetic é overlay no centro da tela: pode cair sobre o rosto", DASH)

    def test_interaction_warnings(self):
        self.assertIn("punch-in × fit=", DASH)
        self.assertIn("perde o ${fit}", DASH)
        self.assertIn("tracking × fit=", DASH)
        self.assertIn("prefira fit=cover", DASH)

    def test_superiority_and_onboard_qualified(self):
        self.assertNotIn("superando", DASH)
        self.assertEqual(DASH.count("até passar"), DASH.count("até passar ou você parar"))
        self.assertIn("meta do fluxo, não garantia", DASH)
        self.assertIn("só imprime o plano em JSON", DASH)
        self.assertIn("provedores não embutidos (locais: XTTS, F5-TTS, OpenVoice; nuvem: ElevenLabs)", DASH)
        self.assertIn("sem trava técnica na CLI", DASH)

    def test_prompts_honest_everywhere(self):
        for text, name in [(DASH, "dashboard"), (BANK, "bank"),
                           (PROMPTS_SRC, "source")]:
            self.assertNotIn("Manifesto assinado", text, name)
            self.assertNotIn("Match semântico automático", text, name)
            self.assertIn("palavras-chave", text, name)
            self.assertIn("QA do plano", text, name)
        self.assertIn("não confere o MP4", BANK)

    def test_embedded_prompts_match_source(self):
        import sys
        sys.path.insert(0, str(ROOT / "src"))
        from reelforge.prompts import PROMPTS
        m = re.search(r"const PROMPTS = (\[.*?\]);\n", DASH, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(json.loads(m.group(1)), PROMPTS)

    def test_codex_order_brew_and_install_lead(self):
        self.assertIn("Ordem única nos dois apps", DASH)
        self.assertIn("Homebrew só é necessário se faltar Python 3.11+/FFmpeg", DASH)
        self.assertIn("quando possível (se o pip falhar no extra", DASH)
        self.assertNotIn("extra <code>[transcribe]</code> incluído", DASH)

    def test_karaoke_box_golden_and_chip_select_sync(self):
        self.assertIn('style==="karaoke-box"&&on', DASH)
        self.assertIn("background:#ffd700", DASH)
        # chip -> select and select -> chip
        self.assertIn('$("#style").value=style', DASH)
        self.assertIn('x.dataset.s===style', DASH)

    def test_og_layers_easing_qualified(self):
        self.assertIn("checklist público de recursos (adoção à parte", DASH)
        self.assertIn("núcleo Python zero dependências (extras opcionais à parte)", DASH)
        self.assertNotIn("Cada camada é JSON/ASS", DASH)
        self.assertIn("os renders de cinema/tracking/mix geram MP4", DASH)  # v6.4.32
        self.assertNotIn("easing em todo movimento", DASH)
        self.assertIn("não aplica easing por movimento", DASH)

    def test_accessibility(self):
        self.assertIn('class="tblwrap"', DASH)
        self.assertIn("scroll-margin-top:76px", DASH)
        # v6.4.29: cards no longer use role=button (heading semantics);
        # real inner buttons carry the action instead.
        self.assertIn('promptCopy', DASH)
        self.assertIn('capToggle', DASH)
        # real <button>s handle Enter/Space natively (v6.4.29+)
        self.assertIn("scenePrev", DASH)
        for fid in ["osSel", "preset", "fit", "style", "q", "sceneQ"]:
            self.assertIn(f'<label for="{fid}"', DASH, fid)
        self.assertGreaterEqual(
            DASH.count('matchMedia("(prefers-reduced-motion: reduce)")'), 3)
        self.assertIn("lastFocus=document.activeElement", DASH)
        self.assertIn('$("#sceneModalClose").focus()', DASH)
        self.assertIn("lastFocus.focus()", DASH)

    def test_demos_own_output_title_feedback(self):
        self.assertIn('output/cinema-\'+kind+\'.mp4', DASH)
        self.assertIn('--title "SEU PRODUTO" -o output/cinema-', DASH)
        self.assertIn("comando copiado (saída própria:", DASH)
        self.assertIn("el.dataset.demo=kind", DASH)

    def test_chips_grade_only_tooltip_recalculated(self):
        self.assertIn("só o color grade", DASH)
        self.assertIn('pr.addEventListener("change"', DASH)
        self.assertIn("el._cmd=cmd", DASH)
        self.assertIn("output/estilo-", DASH)

    def test_i18n_buttons_and_relative_links(self):
        for pair in ['"Copiar bloco 1":"Copy block 1"',
                     '"Copiar bloco 2":"Copy block 2"',
                     '"Fechar preview":"Close preview"']:
            self.assertIn(pair, DASH, pair)
        self.assertIn("#copyCmds1,#copyCmds2,#copyAgentPrompt,#play,#sceneMore", DASH)
        for href in ['href="BENCHMARK.md"', 'href="COMPARISON.md"',
                     'href="PROMPT-BANK.md"']:
            self.assertIn(href, DASH, href)
        self.assertNotIn("docs/BENCHMARK.md", DASH)
        self.assertNotIn("docs/COMPARISON.md", DASH)

    def test_ecosystem_13_linked_with_license(self):
        eco = DASH[DASH.index('id="ecosystem"'):DASH.index('id="flow"')]
        links = re.findall(r'href="https://github\.com/[^"]+"', eco)
        self.assertEqual(len(links), 13, links)
        for lic in ["Apache-2.0", "AGPL-3.0, externo", "MIT",
                    "licença não declarada (NOASSERTION)"]:
            self.assertIn(lic, eco, lic)


if __name__ == "__main__":
    unittest.main()
