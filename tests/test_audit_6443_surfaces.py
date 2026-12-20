"""Guards v6.4.43 superfícies: geometria do builder, kinetic×PiP, aria, docs."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
README_PT = (ROOT / "README.pt-BR.md").read_text(encoding="utf-8")
ARCH = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def run_node(harness):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node not available for dashboard harness")
    return subprocess.run([node, "-e", harness], capture_output=True,
                          text=True, encoding="utf-8", timeout=120)


class BuilderGeometryWarnings6443(unittest.TestCase):
    def test_old_false_mechanisms_gone(self):
        for bad in ("usa crop cover (perde o",
                    "reenquadra a base em crop cover",
                    "render com ${fit} reenquadra (faixas/blur) por cima",
                    "o broll render reenquadra a base em crop cover",
                    "nos segmentos com zoom o render usa crop cover"):
            self.assertNotIn(bad, HTML)

    def test_real_mechanisms_in_block_and_prompt(self):
        # punch dentro do fit: pad diminui / boxblur continua
        self.assertIn("a imagem cresce e as faixas do pad diminuem", HTML)
        self.assertIn("o fundo boxblur continua atrás e a imagem cresce "
                      "sobre ele", HTML)
        self.assertIn("as faixas do pad diminuem", HTML)
        self.assertIn("o fundo boxblur continua atrás", HTML)
        # base B-roll/tracking já no preset: fit queimado / no-op
        self.assertIn("compõe o PiP sobre essa base sem desfazer o ${fit}",
                      HTML)
        self.assertIn("o ${fit} no render vira no-op", HTML)
        self.assertIn("blur com o fundo totalmente coberto pela imagem",
                      HTML)
        self.assertIn("contain sem faixas para adicionar", HTML)

    def test_warning_matrix_via_node(self):
        start = HTML.index("function build(){")
        end = HTML.index('\n["osSel"', start)
        build_src = HTML[start:end]
        harness = """
const els={};
const mk=id=>els[id]??(els[id]={value:"",checked:false,textContent:"",innerHTML:""});
const $=s=>mk(s.slice(1));
const window={};
const buildFn=eval(__BUILD__+"\\nbuild;");
mk("osSel").value="sh";mk("style").value="cinematic-gold";
const fails=[];
function run(o){mk("preset").value=o.preset||"reels";
 mk("fit").value=o.fit||"cover";
 for(const id of ["punch","progress","title","lowerChk","studioChk",
   "kineticChk","broll","cinemaChk","trackChk","mixChk","qaChk"])
   mk(id).checked=!!o[id];
 buildFn();
 return {c1:mk("cmds1").textContent,c2:mk("cmds2").textContent,
         prompt:mk("agentPrompt").textContent};}
let r=run({punch:true,fit:"contain"});
if(!r.c1.includes("faixas do pad diminuem"))fails.push("punch contain bloco");
if(!r.prompt.includes("as faixas do pad diminuem"))fails.push("punch contain prompt");
r=run({punch:true,fit:"blur"});
if(!r.c1.includes("fundo boxblur continua atrás"))fails.push("punch blur bloco");
if(!r.prompt.includes("o fundo boxblur continua atrás"))fails.push("punch blur prompt");
r=run({broll:true,fit:"contain"});
if(!r.c1.includes("sem desfazer o contain"))fails.push("broll contain bloco");
if(!r.prompt.includes("sem desfazê-lo"))fails.push("broll contain prompt");
if(r.c1.includes("reenquadra a base"))fails.push("broll mecanismo falso");
r=run({trackChk:true,fit:"blur"});
if(!r.c1.includes("vira no-op"))fails.push("tracking blur bloco");
if(!r.c1.includes("fundo totalmente coberto"))fails.push("tracking blur detalhe");
if(!r.prompt.includes("vira no-op"))fails.push("tracking blur prompt");
r=run({trackChk:true,fit:"contain"});
if(!r.c1.includes("contain sem faixas"))fails.push("tracking contain detalhe");
// DASH2: kinetic x PiP só youtube/square
for(const preset of ["youtube","square"]){
 r=run({preset,kineticChk:true,broll:true});
 if(!r.c2.includes("kinetic × B-roll PiP"))fails.push("kinetic pip bloco2 "+preset);
 if(!r.prompt.includes("kinetic × B-roll PiP"))fails.push("kinetic pip prompt "+preset);
 if(!r.c2.includes("cy≈42%"))fails.push("kinetic pip cy "+preset);
}
for(const preset of ["reels","tiktok","shorts","portrait"]){
 r=run({preset,kineticChk:true,broll:true});
 if(r.c2.includes("kinetic × B-roll PiP"))fails.push("kinetic pip indevido "+preset);
 if(r.prompt.includes("kinetic × B-roll PiP"))fails.push("kinetic pip prompt indevido "+preset);
}
r=run({preset:"youtube",kineticChk:true,broll:false});
if(r.c2.includes("kinetic × B-roll PiP"))fails.push("kinetic sem broll");
r=run({preset:"youtube",kineticChk:false,broll:true});
if(r.c2.includes("kinetic × B-roll PiP"))fails.push("broll sem kinetic");
// aviso PiP x título continua junto no Bloco 2
r=run({preset:"youtube",kineticChk:true,broll:true,title:true});
if(!r.c2.includes("B-roll PiP × título"))fails.push("pip titulo sumiu");
if(r.c2.indexOf("B-roll PiP × título")>r.c2.indexOf("kinetic × B-roll PiP"))
 fails.push("kinetic pip fora de ordem");
console.log(JSON.stringify({fails}));
process.exit(fails.length?1:0);
""".replace("__BUILD__", json.dumps(build_src))
        proc = run_node(harness)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class AriaState6443(unittest.TestCase):
    def test_lang_button_states_current_and_target(self):
        self.assertIn('id="langBtn" aria-label="EN — Idioma atual: português. '
                      'Trocar para inglês"', HTML)
        self.assertIn('"PT — Current language: English. Switch to Portuguese"',
                      HTML)
        self.assertNotIn("Switch language / Trocar idioma", HTML)
        # applyLang sincroniza depois do loop genérico de aria-label
        self.assertLess(HTML.index('document.querySelectorAll("[aria-label]")'),
                        HTML.index('lb.setAttribute("aria-label"'))

    def test_demo_and_cap_toggles_state_aware(self):
        # criação sem rótulo neutro; sync define ação conforme estado
        self.assertNotIn('aria-label="Pausar ou retomar demo:', HTML)
        self.assertNotIn('"Pausar ou retomar demo de legenda "+s.style',
                         HTML)
        self.assertIn('(s.playing?"Pausar demo: ":"Retomar demo: ")+title',
                      HTML)
        self.assertIn('en?(s.playing?"Pause demo: ":"Resume demo: ")',
                      HTML)
        self.assertIn('(s.playing?"Pausar demo de legenda "'
                      ':"Retomar demo de legenda ")+s.style', HTML)
        self.assertIn('en?(s.playing?"Pause caption demo "'
                      ':"Resume caption demo ")', HTML)
        # aria-pressed ambíguo removido nos dois toggles
        self.assertIn('tg.removeAttribute("aria-pressed")', HTML)
        self.assertIn('btn.removeAttribute("aria-pressed")', HTML)
        self.assertNotIn('tg.setAttribute("aria-pressed"', HTML)
        self.assertNotIn('btn.setAttribute("aria-pressed"', HTML)
        # applyLang não reverte p/ neutro nem usa ptAria velho
        self.assertIn('const playing=tg.dataset.ptDyn==="⏸ Pausar"', HTML)
        self.assertIn('tg.dataset.ptAria=(playing?"Pausar demo: "'
                      ':"Retomar demo: ")+h.textContent', HTML)
        self.assertIn('btn.dataset.ptAria=(s.playing?"Pausar demo de '
                      'legenda ":"Retomar demo de legenda ")+s.style', HTML)
        for prefix in ('["Pausar demo de legenda ","Pause caption demo "]',
                       '["Retomar demo de legenda ","Resume caption demo "]',
                       '["Pausar demo: ","Pause demo: "]',
                       '["Retomar demo: ","Resume demo: "]'):
            self.assertIn(prefix, HTML)


class DocsHonesty6443(unittest.TestCase):
    def test_callout_anchor_library_only(self):
        self.assertNotIn("callout anchors beside the face, boxes only",
                         flat(README))
        self.assertIn("library helper `reelforge.tracking.callout_anchor`",
                      flat(README))
        self.assertIn("the CLI does not expose them", flat(README))
        self.assertNotIn("âncoras de callout ao lado do rosto, só caixas",
                         flat(README_PT))
        self.assertIn("helper de biblioteca "
                      "(`reelforge.tracking.callout_anchor`)", flat(README_PT))
        self.assertIn("a CLI não as expõe", flat(README_PT))

    def test_retakes_propose_not_apply(self):
        self.assertNotIn("clean last take", flat(README))
        self.assertNotIn("applied directly to the EDL", flat(README))
        self.assertIn("proposed for removal, keeping the later take with "
                      "no quality judgment", flat(README))
        self.assertIn("with `--edl` and `-o` it writes a new cleaned EDL "
                      "copy, never editing the original in place",
                      flat(README))
        self.assertNotIn("última tomada limpa", flat(README_PT))
        self.assertNotIn("aplicadas direto no EDL", flat(README_PT))
        self.assertIn("propostas para remoção, mantendo a tomada posterior "
                      "sem juízo de qualidade", flat(README_PT))
        self.assertIn("escreve uma cópia nova do EDL limpo, nunca editando "
                      "o original no lugar", flat(README_PT))

    def test_render_timeout_qualified_everywhere(self):
        for name, text in (("README", README), ("README.pt-BR", README_PT),
                           ("ARCHITECTURE", ARCH)):
            body = flat(text)
            for rejected in ("`broll scan|plan`", "`tracking detect|plan`",
                             "`cinema templates|plan|player`", "--dry-run"):
                self.assertIn(rejected, body, f"{name} sem {rejected}")
        self.assertIn("only applies to the actions that actually run "
                      "FFmpeg", flat(README))
        self.assertIn("só vale nas ações que realmente rodam FFmpeg",
                      flat(README_PT))
        self.assertIn("only on their FFmpeg-running actions", flat(ARCH))


if __name__ == "__main__":
    unittest.main()
