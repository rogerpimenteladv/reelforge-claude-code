"""Guards for the v6.4.29 dashboard audit fixes."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DASH = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
CLI = (ROOT / "src" / "reelforge" / "cli.py").read_text(encoding="utf-8")


class Dashboard6429(unittest.TestCase):
    def test_en_toggle_prompt_categories(self):
        # toda categoria presente nos PROMPTS tem tradução em CAT_EN
        cats = []
        for m in re.finditer(r'"category": "([^"]+)"', DASH):
            if m.group(1) not in cats:
                cats.append(m.group(1))
        self.assertGreaterEqual(len(cats), 16)
        cat_en = DASH.split("const CAT_EN={", 1)[1].split("};", 1)[0]
        for c in cats + ["Todas"]:
            self.assertIn(f'"{c}":"', cat_en)
        # categorias em PT não podem mapear para si mesmas
        for pt, en in re.findall(r'"([^"]+)":"([^"]+)"', cat_en):
            if pt not in ("Motion graphics", "B-roll", "Kinetic typography"):
                self.assertNotEqual(pt, en, pt)
        # chips de categoria (DYN) e rótulo do card usam o mesmo mapa
        self.assertIn("window.__rfCatEn=CAT_EN", DASH)
        self.assertIn("...(window.__rfCatEn||{})", DASH)
        self.assertIn("en?(CAT_EN[p.category]||p.category):p.category", DASH)

    def test_en_toggle_palette_destinations_and_placeholder(self):
        dest = DASH.split("const DEST=[", 1)[1].split("];", 1)[0]
        entries = re.findall(r'\["([^"]+)","([^"]+)","([^"]+)"\]', dest)
        self.assertGreaterEqual(len(entries), 16)
        for pt, _href, en in entries:
            self.assertTrue(en.strip(), pt)
        for s in ('"Command builder"', '"Prompt bank (100)"', '"Scene gallery (768)"',
                  '"Caption simulator and safe zones"', '"Ecosystem and 3 modes"'):
            self.assertIn(s, dest)
        # exibição e filtro bilíngues
        self.assertIn('el.textContent=window.__rfLang==="en"?(d[2]||d[0]):d[0]', DASH)
        self.assertIn('fold2(d[0])+" "+fold2(d[2]||"")', DASH)
        # placeholder traduzido no applyLang
        self.assertIn('pqEl.placeholder=lang==="en"?"Go to: prompts, scenes, benchmark, '
                      'install, faq...":"Ir para: prompts, cenas, benchmark, instalação, faq..."',
                      DASH)
        self.assertIn('"Destinos":"Destinations"', DASH)

    def test_en_toggle_copy_feedback_and_demo_aria(self):
        # toast do 1º script e feedback de botão do 2º, cientes de __rfLang
        self.assertIn('const en=window.__rfLang==="en";toast(ok?(en?"Copied ✓":"Copiado ✓")',
                      DASH)
        self.assertIn('"Could not copy — select and copy manually"', DASH)
        self.assertIn('window.__rfLang==="en"?"Copied ✓":"Copiado ✓"', DASH)
        self.assertIn('window.__rfLang==="en"?"Failed — copy manually"'
                      ':"Falhou — copie manualmente"', DASH)
        # aria das demos cinema traduz de fato (não fica "Demo: " nos dois idiomas)
        self.assertIn('aria-label="Demo cinema: \'+title+\'"', DASH)
        self.assertIn('["Demo cinema: ","Cinema demo: "]', DASH)
        self.assertNotIn('aria-label="Demo: ', DASH)

    def test_agent_prompt_execution_clauses(self):
        # cláusulas condicionais de execução, uma por opção selecionável
        for s in (
            'if($("#punch").checked)exec.push("aplique punch-in (zoom alternado) no plan/render")',
            'if($("#progress").checked)exec.push("ative a barra de progresso dourada no render (--progress-bar)")',
            'if(title)exec.push("título já gerado no plano: no topo sem brand (work/title.ass) com os placeholders',
            'if($("#lowerChk").checked)exec.push("lower third já gerado no plano, separado a partir de 3,2s (work/lower.ass) com os placeholders',
            'if($("#kineticChk").checked)exec.push("kinetic typography já gerada no plano com --style impact (work/kinetic.ass, overlay central)',
            'if($("#cinemaChk").checked)exec.push("gere também o cinema em arquivo separado output/cinema.mp4 '
            '(sempre 1080×1920 mesmo com outro preset) com os templates '
            'morph-blob-hero,prompt-to-product,logo-resolve',
        ):
            self.assertIn(s, DASH)
        self.assertIn('"Na execução: "+exec.join("; ")+". "', DASH)

    def test_cinema_demo_card_shows_full_copied_command(self):
        self.assertIn("<code>'+fullCmd+'</code>", DASH)
        self.assertNotIn("<code>'+cmd+'</code>", DASH)
        self.assertIn("const fullCmd=cmd+' --title \"SEU PRODUTO\" -o output/cinema-'+kind+'.mp4'",
                      DASH)
        self.assertIn("O comando completo de cada template está embaixo do card, "
                      "exatamente como o botão copia", DASH)

    def test_builder_preview_non_vertical_no_safe_zones(self):
        # a flag existe na CLI (não é inventada no dashboard)
        self.assertIn('"--no-safe-zones"', CLI)
        self.assertIn('const nonVert=["youtube","square","portrait"].includes(preset);', DASH)
        self.assertIn('reelforge preview ${current} --times ${previewTimes.join(",")}${nonVert?" --no-safe-zones":""} '
                      '--out-dir work/preview-final', DASH)
        self.assertIn("preset ${preset} está fora do 9:16: --no-safe-zones desliga o overlay "
                      "vertical de zonas", DASH)
        # prompt equivalente acompanha
        self.assertIn('preview ${current} --times ${previewTimes.join(",")}${nonVert?" --no-safe-zones', DASH)

    def test_caption_simulator_interval_guard(self):
        self.assertIn("let capTimer=null;", DASH)
        self.assertIn('btn.setAttribute("aria-disabled","true")', DASH)
        self.assertIn("capTimer=setInterval(", DASH)
        self.assertIn("clearInterval(capTimer);capTimer=null;btn.removeAttribute(\"aria-disabled\");", DASH)
        self.assertNotIn("const t=setInterval(", DASH)

    def test_accessibility_real_buttons_not_role_cards(self):
        # cena: sem clique no card, só botões Preview/Copiar
        self.assertIn('<div class="card scene" data-id="${s.id}">', DASH)
        self.assertNotIn('e.target.closest(".scene")', DASH)
        self.assertIn("botão Preview: preview genérico em canvas · botão Copiar prompt",
                      DASH)
        # prompt: botão real interno, sem role=button/tabindex no card com h3
        self.assertIn('<div class="card prompt" data-id="${p.id}">', DASH)
        self.assertNotIn('<div class="card prompt" tabindex="0" role="button"', DASH)
        self.assertIn('<button class="chip promptCopy" data-id="${p.id}"', DASH)
        self.assertIn('document.querySelectorAll(".promptCopy")', DASH)
        # capdemo: botão real interno, sem role/tabindex/clique no card com h3
        self.assertIn('const btn=document.createElement("button");btn.className="chip capToggle"',
                      DASH)
        self.assertNotIn('el.setAttribute("role","button");'
                         'el.setAttribute("aria-label","Pausar ou retomar demo de legenda "',
                         DASH)
        self.assertNotIn('el.style.cursor="pointer";el.tabIndex=0', DASH)
        # handler de teclado que clicava cards não existe mais
        self.assertNotIn('classList.contains("capdemo")', DASH)

    def test_footer_public_api_note(self):
        self.assertIn("Ao abrir, esta página busca números públicos na API do GitHub e no PyPI",
                      DASH)
        self.assertIn("sem cookies nem analytics", DASH)
        # a nota fica no footer, junto dos fetches que ela descreve
        footer = DASH.split("<footer>", 1)[1].split("</footer>", 1)[0]
        self.assertIn("API do GitHub e no PyPI", footer)
        self.assertIn("https://api.github.com/repos/", DASH)
        self.assertIn("https://pypi.org/pypi/", DASH)

    def test_text_parenthesis_and_windows_path_example(self):
        self.assertNotIn("Three.js via CDN (rede na primeira abertura)", DASH)
        self.assertIn("com Three.js via CDN, sem instalar (rede na primeira abertura; aberturas seguintes dependem do cache do navegador, que não é garantido)",
                      DASH)
        win = r"<code>C:\caminho\absoluto\reelforge.exe</code>"
        # card MCP/plugin + card Codex Desktop
        self.assertEqual(DASH.count(win), 2)
        self.assertEqual(
            DASH.count("codex mcp add reelforge -- /caminho/absoluto/reelforge mcp"), 2)


if __name__ == "__main__":
    unittest.main()
