"""Guards for the v6.4.28 dashboard audit fixes."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DASH = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")

PROV = "provedores não embutidos (locais: XTTS, F5-TTS, OpenVoice; nuvem: ElevenLabs)"
BREW = ("o Homebrew só é necessário se faltar Python 3.11+/FFmpeg (num Mac limpo faltam os dois, "
        "então instale o brew antes — https://brew.sh); o install.sh usa o brew, mas não o instala; "
        "o Git pode vir das Command Line Tools")


class Dashboard6428(unittest.TestCase):
    def test_mac_install_card_and_homebrew_truth(self):
        self.assertIn("3 · Mac completo", DASH)
        self.assertIn(
            "curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/"
            "reelforge-claude-code/v6.4.68/install.sh | env -u BASH_ENV -u ENV bash", DASH)
        # lead da seção + card Mac + card install.ps1/install.sh
        self.assertEqual(DASH.count(BREW), 3)
        self.assertIn("4 · Claude Code Desktop (Windows/Mac)", DASH)
        self.assertIn("5 · Codex Desktop (Windows/Mac)", DASH)
        self.assertEqual(DASH.count("passo 1, 2 ou 3"), 2)
        self.assertNotIn("passo 1 ou 2", DASH)
        self.assertIn("sem passo 1/2/3", DASH)

    def test_pypi_pep668_path_caveat(self):
        self.assertIn("PEP 668", DASH)
        self.assertIn("pipx install reelforge-claude-code", DASH)
        self.assertIn("pipx ensurepath", DASH)
        self.assertIn("um venv, ou o instalador de um comando", DASH)

    def test_en_toggle_dynamic_labels(self):
        # idioma exposto p/ build()/renderizadores fora da IIFE do toggle
        self.assertIn("window.__rfLang=lang", DASH)
        self.assertIn('window.__rfLang||(()=>{try{return localStorage.getItem("rf-lang")', DASH)
        self.assertIn('"<b>Block 1</b> — plan + approval/QA', DASH)
        self.assertIn('"<b>⏸ Approval pause</b>', DASH)
        # botões/aria dinâmicos traduzidos
        for s in ('"⏸ Pausar":"⏸ Pause"', '"▶ Retomar":"▶ Resume"',
                  '"Copiar comando":"Copy command"', '"Copiar prompt":"Copy prompt"',
                  '"Todas":"All"', '"Pausar ou retomar demo de legenda "',
                  '"Pause or resume caption demo "',
                  '"Copiar render só com o color grade do estilo "',
                  'en?"Copy prompt":"Copiar prompt"',
                  'en?"Copy scene prompt":"Copiar prompt da cena"',
                  'en?"Scene preview":"Preview da cena"'):
            self.assertIn(s, DASH)
        # re-aplica depois que demos/capdemo são criados
        self.assertIn("applyLang(); /* demos/capdemo", DASH)
        self.assertIn("botões/aria dinâmicos (demos, cenas, chips de estilo, categorias)", DASH)

    def test_benchmark_comparison_star_dates(self):
        note = ("Conferido 2026-12-16; só HyperFrames, video-shotcraft e OpenMotion tiveram "
                "estrelas atualizadas em 2026-12-18 (demais: aproximações de 2026-12-16)")
        self.assertEqual(DASH.count(note), 2)
        self.assertNotIn("estrelas atualizadas em 2026-12-18.", DASH)

    def test_footer_trademarks(self):
        self.assertIn(
            "Projeto independente, sem afiliação ou endosso da Anthropic ou da OpenAI. "
            "Claude e Claude Code são marcas da Anthropic; Codex é marca da OpenAI.", DASH)

    def test_voice_providers_not_embedded(self):
        self.assertNotIn("provedor externo", DASH)
        self.assertNotIn("provedores externos", DASH)
        self.assertEqual(DASH.count(PROV), 7)

    def test_codex_own_project_route(self):
        self.assertIn("sem copiar nada no clone; no seu próprio projeto, copie "
                      "<code>AGENTS.md</code> + <code>CLAUDE.md</code>", DASH)
        self.assertIn("No seu próprio projeto (sem abrir o clone)", DASH)
        self.assertEqual(
            DASH.count("codex mcp add reelforge -- /caminho/absoluto/reelforge mcp"), 2)

    def test_qa_caption_size_target_and_builder_flag(self):
        # 6.4.55: builder passes --captions, QA measures the ASS.
        self.assertIn("tamanho real da legenda medido no ASS gerado",
                      DASH)
        self.assertIn("qa --captions work/captions.ass", DASH)
        self.assertIn("parâmetro-alvo de loudness", DASH)
        self.assertIn("--caption-size ${CAPSIZE[st]||64}", DASH)
        self.assertIn('"minimal-mono":48', DASH)
        self.assertIn('"bold-yellow":66', DASH)

    def test_cinema_cover_always_1080x1920(self):
        phrase = "arquivo separado sempre 1080×1920, mesmo com outro preset"
        # labels cinema + capa, comentários gerados cinema + capa, opts cinema + capa
        self.assertEqual(DASH.count(phrase), 6)

    def test_palette_activedescendant(self):
        self.assertIn('el.id="pal-item-"+i', DASH)
        self.assertIn('setAttribute("aria-activedescendant","pal-item-0")',
                      DASH)
        self.assertIn('pq.setAttribute("aria-activedescendant",items[palSel].id)', DASH)

    def test_probe_verify_wording(self):
        self.assertIn("o probe (etapas probe e verify) imprime o JSON de conferência", DASH)
        self.assertNotIn("probe e verify imprimem", DASH)

    def test_comparison_local_pipeline_qualified(self):
        self.assertIn("+ pipeline local por padrão (o conteúdo lido pelo agente é processado "
                      "pelo provedor do app)", DASH)
        self.assertNotIn("revisáveis + local.", DASH)

    def test_simulator_title_top_16(self):
        self.assertIn(".phone .title{position:absolute;top:16%;", DASH)
        self.assertNotIn(".phone .title{position:absolute;top:14%;", DASH)


if __name__ == "__main__":
    unittest.main()
