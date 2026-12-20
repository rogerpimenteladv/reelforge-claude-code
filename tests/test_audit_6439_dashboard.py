"""Guards v6.4.39 dashboard: prompt mix, fetch cenas, scroll lock, sceneMore, Studio jobs."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
STUDIO_PY = (ROOT / "src" / "reelforge" / "studio.py").read_text(encoding="utf-8")


def run_node(harness):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node not available for dashboard harness")
    proc = subprocess.run([node, "-e", harness], capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    return proc


class PromptMixPrecheck6439(unittest.TestCase):
    def test_clause_conditional_on_mix_before_pause(self):
        clause = ('${$("#mixChk").checked?"Antes da pausa, confirme que '
                  'assets/music.mp3 existe; se faltar, pare e peça o arquivo. ":""}')
        self.assertIn(clause, HTML)
        # equivalent prompt: clause sits before the plan/pause sentence
        self.assertLess(HTML.index(clause),
                        HTML.index("Monte o plano antes da pausa"))
        # block 1 shell pre-check (the original) is still there
        self.assertIn("Test-Path assets/music.mp3", HTML)
        self.assertIn("test -f assets/music.mp3", HTML)

    def test_clause_only_when_mix_checked_via_node(self):
        start = HTML.index("function build(){")
        end = HTML.index('\n["osSel"', start)
        build_src = HTML[start:end]
        harness = """
const els={};
const mk=id=>els[id]??(els[id]={value:"",checked:false,textContent:"",innerHTML:""});
const $=s=>mk(s.slice(1));
const window={};
const buildFn=eval(%s+"\\nbuild;");
mk("osSel").value="sh";mk("preset").value="reels";mk("fit").value="cover";
mk("style").value="cinematic-gold";
const fails=[];
for(const mix of [false,true]){
 mk("mixChk").checked=mix;buildFn();
 const prompt=mk("agentPrompt").textContent;
 const clause="Antes da pausa, confirme que assets/music.mp3 existe; "+
   "se faltar, pare e peça o arquivo.";
 if(mix&&!prompt.includes(clause))fails.push("mix sem clausula");
 if(!mix&&prompt.includes(clause))fails.push("clausula sem mix");
 if(mix&&prompt.indexOf(clause)>prompt.indexOf("Monte o plano antes da pausa"))
   fails.push("clausula depois do plano/pausa");
 if(prompt.includes("  "))fails.push("double space");
}
console.log(JSON.stringify({fails}));
process.exit(fails.length?1:0);
""" % json.dumps(build_src)
        proc = run_node(harness)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class FetchScenesGuard6439(unittest.TestCase):
    def test_fetch_guards_ok_and_scenes_array(self):
        self.assertIn(
            'fetch("scenes.json").then(async r=>{const d=r.ok?await r.json():null;'
            'if(!r.ok||!d||!Array.isArray(d.scenes))'
            'throw new Error("scenes.json inválido");'
            'SCENES=d.scenes;scenesState="ready";renderScenes()})', HTML)
        # the throw lands in the existing CLI fallback
        catch = HTML.index(".catch(", HTML.index('fetch("scenes.json")'))
        self.assertIn("Biblioteca disponível via CLI: reelforge scenes list",
                      HTML[catch:catch + 300])
        self.assertIn("Library available via CLI: reelforge scenes list",
                      HTML[catch:catch + 300])
        # unguarded form is gone
        self.assertNotIn('fetch("scenes.json").then(r=>r.json())', HTML)


class ModalScrollLock6439(unittest.TestCase):
    def test_both_modals_lock_and_restore_body_scroll(self):
        self.assertEqual(HTML.count('document.body.style.overflow="hidden"'), 2)
        self.assertEqual(HTML.count('document.body.style.overflow=""'), 2)
        # sceneModal: lock on open, restore in the single close path
        play = HTML[HTML.index("function playScene(s){"):]
        self.assertIn('if(tbEl)tbEl.style.display="none";'
                      'document.body.style.overflow="hidden";'
                      '$("#sceneModalClose").focus();', play[:300])
        close = HTML[HTML.index("function closeScene(){"):]
        self.assertIn('$("#sceneModal").style.display="none";'
                      'document.body.style.overflow="";', close[:300])
        # every sceneModal close route goes through closeScene
        self.assertIn('$("#sceneModalClose").onclick=closeScene;', HTML)
        self.assertIn('if(e.target.id==="sceneModal")closeScene()', HTML)
        self.assertIn('if(e.key==="Escape")closeScene();', HTML)
        # palette: lock on open, restore only if it was open (never unlock
        # the sceneModal underneath by a stray closePal)
        self.assertIn('function openPal(){palReturnFocus=document.activeElement;'
                      'pal.classList.add("open");'
                      'document.body.style.overflow="hidden";', HTML)
        self.assertIn('function closePal(){const wasOpen='
                      'pal.classList.contains("open");'
                      'pal.classList.remove("open");'
                      'if(wasOpen)document.body.style.overflow="";', HTML)
        # every palette close route goes through closePal
        self.assertIn('pal.onclick=e=>{if(e.target===pal)closePal()};', HTML)
        self.assertIn('e.key==="Escape"&&pal.classList.contains("open"))closePal()',
                      HTML)
        self.assertIn('el.onclick=()=>{closePal();', HTML)


class SceneMoreLabel6439(unittest.TestCase):
    def test_label_uses_min_60_remaining_pt_en(self):
        self.assertIn("const remaining=list.length-sceneLimit;", HTML)
        self.assertIn("const next=Math.min(60,remaining);", HTML)
        self.assertIn('`Show ${next} more scene${next===1?"":"s"}`', HTML)
        self.assertIn('`Mostrar mais ${next} cena${next===1?"":"s"}`', HTML)
        # applyLang must not overwrite the dynamic label with the fixed
        # 60-scene I18N entry once scenes are loaded
        self.assertIn('else if(el.id==="sceneMore"&&/\\d/.test('
                      '($("#sceneCount")||{}).textContent||"")', HTML)

    def test_label_behaviour_via_node(self):
        start = HTML.index("function renderScenes(){")
        end = HTML.index('fetch("scenes.json")', start)
        render_src = HTML[start:end]
        harness = """
const els={};
const mk=id=>els[id]??(els[id]={value:"",textContent:"",innerHTML:"",style:{}});
const $=s=>mk(s.slice(1));
const window={__rfLang:"pt"};
const document={querySelectorAll:()=>[]};
const fold=s=>String(s).toLowerCase();
let SCENES=[],sceneLimit=60,scenesState="ready";
const renderFn=eval(%s+"\\nrenderScenes;");
const scene=i=>({id:"s"+i,title:"Cena "+i,category:"legal",technique:"loop",
 archetype:"hero",palette:"gold",camera:"push",format:"9:16",duration:5,
 prompt:"prompt "+i});
const fails=[];
const check=(total,limit,lang,label,display)=>{
 SCENES=Array.from({length:total},(_,i)=>scene(i));
 sceneLimit=limit;window.__rfLang=lang;mk("sceneMore").textContent="sentinel";renderFn();
 const more=mk("sceneMore");
 if(more.textContent!==label)
   fails.push(total+"/"+limit+"/"+lang+" label="+more.textContent);
 if(more.style.display!==display)
   fails.push(total+"/"+limit+"/"+lang+" display="+more.style.display);
};
check(200,60,"pt","Mostrar mais 60 cenas","inline-block");
check(100,60,"pt","Mostrar mais 40 cenas","inline-block");
check(100,60,"en","Show 40 more scenes","inline-block");
check(61,60,"pt","Mostrar mais 1 cena","inline-block");
check(61,60,"en","Show 1 more scene","inline-block");
check(120,120,"pt","sentinel","none");
console.log(JSON.stringify({fails}));
process.exit(fails.length?1:0);
""" % json.dumps(render_src)
        proc = run_node(harness)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class StudioJobsCard6439(unittest.TestCase):
    def test_card_lists_all_studio_jobs_with_en_key(self):
        pt = ("jobs (hook, prova com número, risco, pergunta, explicação, "
              "B-roll e CTA)")
        en = ("jobs (hook, proof-number, risk, question, explain, "
              "B-roll and CTA)")
        # PT card, wrapped in span.i18n so applyLang really translates it
        self.assertIn(f'storyboard cena a cena com <span class="i18n">{pt}</span>',
                      HTML)
        self.assertIn(f'"{pt}":"{en}"', HTML)
        # old incomplete list is gone
        self.assertNotIn("job (hook, prova, risco, B-roll, CTA)", HTML)
        # EN list carries every job id studio.py can emit
        for job in ("hook", "cta", "proof-number", "risk", "question",
                    "broll", "explain"):
            self.assertIn(f'"job": "{job}"', STUDIO_PY, job)
        for job in ("hook", "proof-number", "risk", "question", "explain",
                    "B-roll", "CTA"):
            self.assertIn(job, en, job)


if __name__ == "__main__":
    unittest.main()
