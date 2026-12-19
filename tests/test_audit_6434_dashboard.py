"""Guards for audit-loop v6.4.34 dashboard findings."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "docs" / "index.html") \
    .read_text(encoding="utf-8")


class Audit6434Dashboard(unittest.TestCase):
    def test_placeholder_warnings_and_labels_via_node(self):
        # Every copyable block that burns a placeholder (title, lower-third,
        # cinema, cover) must warn "troque os placeholders antes de rodar"
        # immediately before the command, only when its option is on, and
        # the pause label must list exactly the enabled placeholders.
        # Block 2 / equivalent-prompt labels follow the language toggle.
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available for builder harness")
        start = HTML.index("function build(){")
        end = HTML.index('\n["osSel"', start)
        build_src = HTML[start:end]
        harness = """
const els={};
const mk=id=>els[id]??(els[id]={value:"",checked:false,textContent:"",innerHTML:""});
const $=s=>mk(s.slice(1));
const window={__rfLang:"pt"};
const buildFn=eval(%s+"\\nbuild;");
const fails=[];let n=0;
const warnBefore=(block,cmd)=>{const ls=block.split("\\n");
 const i=ls.findIndex(l=>l.startsWith(cmd));
 return i>0&&ls[i-1].includes("troque os placeholders antes de rodar");};
for(const lang of ["pt","en"])for(const os of ["ps","sh"])
for(let mask=0;mask<16;mask++){
 window.__rfLang=lang;
 mk("osSel").value=os;mk("preset").value="reels";mk("fit").value="cover";
 mk("style").value="cinematic-gold";
 ["punch","progress","studioChk","kineticChk","broll","trackChk","mixChk"]
  .forEach(id=>mk(id).checked=false);
 const title=!!(mask&1),lower=!!(mask&2),cinema=!!(mask&4),qa=!!(mask&8);
 mk("title").checked=title;mk("lowerChk").checked=lower;
 mk("cinemaChk").checked=cinema;mk("qaChk").checked=qa;
 buildFn();n++;
 const b1=mk("cmds1").textContent,b2=mk("cmds2").textContent;
 const pause=mk("pauseLabel").innerHTML,bad=[];
 const cases=[
  [title,b1,'reelforge title "SEU TÍTULO"','"Sua promessa"'],
  [lower,b1,'reelforge motion lower-third "SEU NOME"','"Sua área"'],
  [cinema,b2,'reelforge cinema render','"SEU PRODUTO"'],
  [qa,b2,'reelforge cover "SEU TÍTULO"','"SEU TÍTULO" (capa']];
 for(const [on,block,cmd,ph] of cases){
  if(on&&!warnBefore(block,cmd))bad.push("sem aviso antes de "+cmd);
  if(!on&&block.includes(cmd))bad.push("comando indevido "+cmd);
 }
 const any=title||lower||cinema||qa;
 const head=lang==="en"?"Replace the placeholders before running:"
                        :"Troque os placeholders antes de rodar:";
 if(any&&!pause.includes(head))bad.push("pause sem cabeçalho placeholders");
 if(!any&&pause.includes(head))bad.push("pause com placeholders indevidos");
 const listed=[
  [title,'"SEU TÍTULO" '+(lang==="en"?"and":"e")+' "Sua promessa"'],
  [lower,'"SEU NOME" '+(lang==="en"?"and":"e")+' "Sua área"'],
  [cinema,'"SEU PRODUTO" (cinema'],
  [qa,'"SEU TÍTULO" ('+(lang==="en"?"cover":"capa")]];
 for(const [on,ph] of listed){
  if(on&&!pause.includes(ph))bad.push("pause não lista "+ph);
  if(!on&&pause.includes(ph))bad.push("pause lista indevido "+ph);
 }
 const b2l=mk("block2Label").innerHTML,pl=mk("promptLabel").innerHTML;
 if(lang==="en"){
  if(!b2l.includes("<b>Block 2</b> — render + final verification."))
   bad.push("block2Label EN: "+b2l);
  if(!pl.includes("<b>Equivalent prompt</b> — same options"))
   bad.push("promptLabel EN: "+pl);
 }else{
  if(!b2l.includes("<b>Bloco 2</b> — render + verificação final."))
   bad.push("block2Label PT: "+b2l);
  if(!pl.includes("<b>Prompt equivalente</b> — mesmas opções"))
   bad.push("promptLabel PT: "+pl);
 }
 if(bad.length&&fails.length<5)fails.push({lang,os,mask,bad,pause});
}
console.log(JSON.stringify({n,fails}));
process.exit(fails.length?1:0);
""" % json.dumps(build_src)
        proc = subprocess.run([node, "-e", harness], capture_output=True,
                              text=True, encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('"fails":[]', proc.stdout)

    def test_en_toggle_leftovers_have_ids_and_i18n(self):
        # Kicker and shortcuts line: ids + i18n spans + I18N entries.
        self.assertIn('<div class="kicker" id="kickerLine">', HTML)
        self.assertIn('<span class="i18n">WINDOWS E MAC</span>', HTML)
        self.assertIn('"WINDOWS E MAC":"WINDOWS AND MAC"', HTML)
        self.assertIn('id="shortcutsLine"', HTML)
        self.assertIn('<span class="i18n">Atalhos:</span>', HTML)
        self.assertIn('<span class="i18n">busca rápida</span>', HTML)
        self.assertIn('<span class="i18n">buscar prompts</span>', HTML)
        self.assertIn('"Atalhos:":"Shortcuts:"', HTML)
        self.assertIn('"busca rápida":"quick search"', HTML)
        self.assertIn('"buscar prompts":"search prompts"', HTML)
        # Block 2 / equivalent-prompt labels: ids + build() EN strings
        # (exercised in both languages by the node harness above).
        self.assertIn('id="block2Label"', HTML)
        self.assertIn('id="promptLabel"', HTML)
        self.assertIn('$("#block2Label").innerHTML=en?', HTML)
        self.assertIn('$("#promptLabel").innerHTML=en?', HTML)

    def test_comparison_ci_claim_is_qualified_with_actions_link(self):
        # CI is currently red (known cause): never sell it unqualified.
        self.assertNotIn("CI Windows/Mac/Linux", HTML)
        self.assertIn(
            "CI configurado p/ Windows/Mac/Linux "
            '(<a href="https://github.com/rogerpimenteladv/'
            'reelforge-claude-code/actions">status atual no GitHub</a>)',
            HTML)

    def test_forced_colors_h1_stays_visible(self):
        # h1 is transparent text over a gradient; forced-colors mode
        # must restore a system text color.
        self.assertIn("@media (forced-colors:active){h1{background:none;"
                      "color:CanvasText;-webkit-text-fill-color:CanvasText}}",
                      HTML)

    def test_chip_groups_have_role_and_translated_aria_labels(self):
        self.assertIn('<div class="btns" id="styles" role="group" '
                      'aria-label="Estilos de legenda do simulador">', HTML)
        self.assertIn('<div class="btns" id="cats" role="group" '
                      'aria-label="Categorias de prompts">', HTML)
        self.assertIn('"Estilos de legenda do simulador":'
                      '"Caption styles in the simulator"', HTML)
        self.assertIn('"Categorias de prompts":"Prompt categories"', HTML)


if __name__ == "__main__":
    unittest.main()
