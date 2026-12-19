"""Loop guard v6.4.23 (dashboard front).

Found 2026-12-19: builder fail-fast era falso (PowerShell nao para comando
nativo com $ErrorActionPreference='Stop'; set -e solto no Mac fecha o
terminal e persiste na sessao); desmarcar QA mantinha rotulo/pausa mandando
abrir approval.html/qa.json inexistentes; lead prometia prompt equivalente
inexistente; ordem de instalacao contraditoria (card 3 e fluxo plugin/clone
antes da CLI vs secao 08 CLI->app); preview --times 1,5,9 quebrava em video
<=9s e o probe final nao rodava; B-roll PiP x titulo empilhavam sem aviso;
frase da galeria de legendas cortava no canvas 360px; claims 3D/voz sem
qualificador; <a><button> aninhados, card de cena role=button com botao
dentro e comando cinema so copiavel clicando no <code>; minusculas apos
ponto e "um frame em cada corte" impreciso; briefs de privacidade sem o
qualificador do provedor do agente (Anthropic/OpenAI).
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASH = (ROOT / "docs/index.html").read_text(encoding="utf-8")
BANK = (ROOT / "docs/PROMPT-BANK.md").read_text(encoding="utf-8")


class Dashboard6423(unittest.TestCase):
    def test_builder_fail_fast_real_windows_e_mac(self):
        # Windows: checa $LASTEXITCODE apos cada reelforge e restaura a pref.
        self.assertIn("if ($LASTEXITCODE -ne 0)", DASH)
        self.assertIn("$__rfPrevEAP = $ErrorActionPreference", DASH)
        self.assertIn('"} finally { $ErrorActionPreference = $__rfPrevEAP }"', DASH)
        self.assertIn("/^reelforge /.test(l)", DASH)
        # Mac: subshell, nunca set -e solto na sessao interativa.
        self.assertIn('"( set -e\\n"', DASH)
        self.assertNotIn('ps?"$ErrorActionPreference = \'Stop\'":"set -e"', DASH)

    def test_qa_desmarcado_condiciona_rotulo_pausa_e_comentario(self):
        self.assertIn('id="block1Label"', DASH)
        self.assertIn('id="pauseLabel"', DASH)
        self.assertIn("plano (sem approval/QA)", DASH)
        self.assertIn("approval/QA desligado", DASH)
        self.assertIn("nenhum work/approval.html/work/qa.json foi gerado", DASH)
        # comentario de pausa e condicional ao qa, nao incondicional
        self.assertIn("lines.push(qa?`# ⏸ PAUSA DE APROVAÇÃO", DASH)

    def test_prompt_equivalente_gerado_das_mesmas_opcoes(self):
        self.assertIn('id="agentPrompt"', DASH)
        self.assertIn('id="copyAgentPrompt"', DASH)
        self.assertIn('$("#agentPrompt").textContent=', DASH)
        self.assertIn('$("#copyAgentPrompt").onclick=', DASH)
        self.assertIn("prompt equivalente (gerado das mesmas opções", DASH)

    def test_ordem_instalacao_cli_doctor_depois_app(self):
        card3 = DASH[DASH.index("4 · Claude Code Desktop"):]
        card3 = card3[:card3.index("</div>")]
        self.assertLess(card3.index("pip install reelforge-claude-code"),
                        card3.index("/plugin marketplace add"))
        self.assertLess(card3.index("reelforge doctor"),
                        card3.index("/plugin marketplace add"))
        flow = DASH[DASH.index('id="flow"'):]
        flow = flow[:flow.index("</ol>")]
        self.assertLess(flow.index("pip install reelforge-claude-code"),
                        flow.index("/plugin marketplace add"))
        self.assertLess(flow.index("reelforge doctor"),
                        flow.index("/plugin marketplace add"))

    def test_preview_tempo_seguro(self):
        self.assertNotIn("--times 1,5,9", DASH)
        self.assertIn("reelforge preview ${current} --times ${previewTimes", DASH)
        self.assertIn('"reelforge preview output/final.mp4 --times 0.5"', DASH)
        self.assertIn("tempo ≥ duração é rejeitado", DASH)

    def test_aviso_broll_pip_x_titulo(self):
        self.assertIn("if(broll){if(title)lines2.push(`# ⚠ B-roll PiP × título",
                      DASH)
        self.assertIn("y=16%", DASH)

    def test_galeria_legendas_encolhe_para_caber(self):
        self.assertIn("c.measureText(w).width+16", DASH)
        self.assertIn("if(totalW>maxW){fs=Math.max(18", DASH)
        self.assertIn("const totalW=widths.reduce", DASH)

    def test_claims_qualificados(self):
        self.assertIn("pronto para seu HDRI/PBR (placeholder sem eles)", DASH)
        self.assertNotIn("script Cycles com HDRI, PBR", DASH)
        self.assertIn("plano de clone de voz p/ provedores não embutidos "
                      "(locais: XTTS, F5-TTS, OpenVoice; nuvem: "
                      "ElevenLabs), com consentimento", DASH)
        self.assertNotIn("B-roll, clone de voz com consentimento,", DASH)

    def test_acessibilidade_sem_aninhados(self):
        self.assertIsNone(re.search(r"<a [^>]*>\s*<button", DASH))
        self.assertIn('<a class="act" href="https://github.com/'
                      'rogerpimenteladv/reelforge-claude-code">', DASH)
        # cena: dois botoes reais, card sem role=button
        self.assertIn('class="chip scenePreview"', DASH)
        self.assertIn('class="chip sceneCopy"', DASH)
        self.assertNotIn('class="card prompt scene" tabindex', DASH)
        # cinema: botoes focaveis de copiar/pausar, sem clique no <code>
        self.assertIn('class="chip demoCopy"', DASH)
        self.assertIn('class="chip demoToggle"', DASH)
        self.assertNotIn('e.target.tagName==="CODE"', DASH)

    def test_texto_capitalizacao_e_frame(self):
        self.assertNotIn("MCP e QA. com planos", DASH)
        self.assertNotIn("opcionais. ele foi feito", DASH)
        self.assertIn("Ele foi feito para Claude Code Desktop", DASH)
        self.assertNotIn("Um frame em cada corte", DASH)
        self.assertIn("Um frame por segmento (meio de cada trecho)", DASH)

    def test_briefs_privacidade_qualificador_provedor(self):
        qual = ("o conteúdo que o agente lê nesta sessão é processado "
                "pelo provedor do app (Anthropic/OpenAI)")
        for name in ("src/reelforge/prompts.py",
                     "src/reelforge/prompts_extra.py"):
            src = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(qual, src, name)
        self.assertIn(qual, BANK)
        m = re.search(r"const PROMPTS = (\[.*\]);", DASH)
        embedded = {p["id"]: p for p in json.loads(m.group(1))}
        for pid in ("transcrever-local", "voz-xtts-local"):
            self.assertIn(qual, embedded[pid]["goal"], pid)
            self.assertIn(qual, embedded[pid]["prompt"], pid)


if __name__ == "__main__":
    unittest.main()
