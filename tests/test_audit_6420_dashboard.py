"""Loop guard v6.4.20 (dashboard front): honest demos/claims, builder
defaults, I18N nav coverage, DEST uniqueness/order, style chips.

Found 2026-12-18: canvas demos were sold as the cinema engine's output
(the FFmpeg render is gradient + title), the 768 scene previews are a
generic seeded canvas, the voice FAQ claimed a technical consent gate
that does not exist, kinetic was bundled into the studio checkbox and
on by default, the builder ran transcribe/mix by default, three nav
labels had no EN translation, DEST duplicated Roadmap out of order,
style chips overwrote output/final.mp4 without preset, and claims
(semantic B-roll match, FFmpeg-only, JSON-only) were unqualified.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASH = (ROOT / "docs/index.html").read_text(encoding="utf-8")


class Dashboard6420(unittest.TestCase):
    def test_i18n_covers_every_nav_label(self):
        nav = DASH[DASH.index('<nav class="top"'):DASH.index("</nav>")]
        labels = re.findall(r'<a href="#[^"]+">([^<]+)</a>', nav)
        self.assertGreaterEqual(len(labels), 14)
        i18n = DASH[DASH.index("const I18N="):DASH.index("};", DASH.index("const I18N="))]
        for label in labels:
            # labels identical in EN (Pipeline, Studio, Demos, Prompts,
            # Benchmark, Roadmap, FAQ, v6.4 + PyPI) need no entry
            if label in {"Pipeline", "Studio", "Demos", "Prompts",
                         "Benchmark", "Roadmap", "FAQ", "v6.4 + PyPI"}:
                continue
            self.assertIn(f'"{label}":', i18n, f"nav label sem tradução EN: {label}")
        for pair in ['"Zonas seguras":"Safe zones"',
                     '"Instalação":"Install"',
                     '"Comparação":"Comparison"']:
            self.assertIn(pair, i18n)

    def test_dest_unique_and_in_page_order(self):
        dest = DASH[DASH.index("const DEST="):DASH.index("];", DASH.index("const DEST="))]
        anchors = re.findall(r'"(#[a-z0-9]+)"', dest)
        self.assertEqual(len(anchors), len(set(anchors)), f"DEST duplicado: {anchors}")
        self.assertEqual(anchors, ["#comecar", "#pipeline", "#simulator", "#builder",
                                   "#studio", "#demos", "#prompts",
                                   "#scenes", "#captions", "#benchmark",
                                   "#install", "#comparison", "#roadmap",
                                   "#ecosystem", "#flow", "#faq"])

    def test_kinetic_and_mix_off_by_default_kinetic_separate(self):
        self.assertIn('<input type="checkbox" id="kineticChk">', DASH)
        self.assertIn('<input type="checkbox" id="mixChk">', DASH)
        self.assertNotIn('id="kineticChk" checked', DASH)
        self.assertNotIn('id="mixChk" checked', DASH)
        self.assertNotIn("Studio plan + kinetic", DASH)
        # kinetic command gated on its own checkbox, not on studio
        self.assertIn('if($("#kineticChk").checked){lines.push(`reelforge kinetic', DASH)
        self.assertIn('"studioChk","kineticChk"', DASH)

    def test_builder_sequence_honest_defaults(self):
        self.assertIn("# pré-requisito: seu vídeo em input/source.mp4", DASH)
        self.assertIn("`# reelforge transcribe input/source.mp4", DASH)
        self.assertNotIn("\n`reelforge transcribe input/source.mp4", DASH)
        self.assertIn("QA do plano (antes do render; não confere o MP4)", DASH)
        self.assertIn("capa ASS (arquivo separado sempre 1080×1920, mesmo com outro preset) + SEO (depois do render)", DASH)

    def test_style_chips_own_output_preset_and_title(self):
        self.assertIn('output/estilo-"+s+".mp4 --preset "', DASH)
        self.assertIn('el.title="Copiar: "+cmd()', DASH)
        self.assertNotIn('copyTxt("reelforge render input/source.mp4 output/final.mp4 --style "', DASH)

    def test_honest_demo_and_voice_claims(self):
        for present in ["não são o MP4 do motor cinema",
                        "gradiente animado + título via FFmpeg",
                        "preview genérico em canvas",
                        "não a cena renderizada",
                        "pode diferir em fonte e métricas",
                        "manifesto de consentimento exigido e validado pela CLI",
                        "voice plan --consent",
                        "A síntese em si é de provedores não embutidos"]:
            self.assertIn(present, DASH, present)
        for absent in ["768 cenas jogáveis", "todas as 768 são jogáveis",
                       "geradas pelo motor cinema do repositório",
                       "no nível dos filmes de produto",
                       "o mesmo comportamento que o pipeline gera no MP4",
                       "sem manifesto de consentimento assinado, o plano nem é gerado"]:
            self.assertNotIn(absent, DASH, absent)

    def test_qualified_claims_and_install_cards(self):
        for present in ["match por palavras-chave da frase",
                        "não é busca semântica/embeddings",
                        "núcleo só stdlib + FFmpeg (extras opcionais à parte)",
                        "planos em JSON e camadas de legenda/motion em ASS revisáveis",
                        "planos JSON/camadas ASS revisáveis",
                        "não instala o plugin do Claude Code (passo 4)",
                        "o MCP chama o executável <code>reelforge</code>, que precisa estar no PATH",
                        "Three.js via CDN, sem instalar (rede na primeira abertura; aberturas seguintes dependem do cache do navegador, que não é garantido)"]:
            self.assertIn(present, DASH, present)
        for absent in ["match semântico por frase", "; só FFmpeg</td>",
                       "com cada decisão em JSON revisável",
                       "Three.js sem instalar nada"]:
            self.assertNotIn(absent, DASH, absent)


if __name__ == "__main__":
    unittest.main()
