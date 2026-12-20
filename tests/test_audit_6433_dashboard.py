"""Guards for audit-loop v6.4.33 dashboard findings."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "docs" / "index.html") \
    .read_text(encoding="utf-8")

TRUST = ("(confie no projeto no Codex, senão o .codex/config.toml "
         "não carrega)")


class Audit6433Dashboard(unittest.TestCase):
    def test_codex_clone_route_says_trust_the_project(self):
        # Card 5 (Instalação) and step 1 (Fluxo) both carry the warning;
        # without trusting, .codex/config.toml (AGENTS.md + MCP) never loads.
        self.assertEqual(HTML.count(TRUST), 2)
        install = HTML.index('id="install"')
        comparison = HTML.index('id="comparison"')
        flow = HTML.index('id="flow"')
        faq = HTML.index('id="faq"')
        self.assertLess(install, HTML.index(TRUST))
        self.assertLess(HTML.index(TRUST), comparison)
        self.assertLess(flow, HTML.rindex(TRUST))
        self.assertLess(HTML.rindex(TRUST), faq)
        self.assertIn("clone e abra o repositório " + TRUST, HTML)
        self.assertIn("Codex Desktop: clone e abra " + TRUST, HTML)

    def test_builder_prompt_spacing_and_capitalization(self):
        # Warnings are collected and joined with single spaces, then ". "
        # separates them from "Na execução:"/"Confira" (no ")Na" glue,
        # no double space after the render sentence).
        self.assertIn("const promptWarnings=[", HTML)
        self.assertIn('promptWarnings.join(" ")', HTML)
        self.assertIn('(broll?"Gere":"gere")', HTML)
        self.assertIn('(broll?"Mostre":"mostre")', HTML)
        self.assertNotIn('(qa?"gere work/approval.html', HTML)
        self.assertNotIn(':"mostre o plano', HTML)

    def test_builder_all_combinations_via_node(self):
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
const window={};
const buildFn=eval(%s+"\\nbuild;");
const boxes=["punch","progress","title","lowerChk","studioChk","kineticChk",
 "broll","cinemaChk","trackChk","mixChk","qaChk"];
const fails=[];let n=0;
for(const os of ["ps","sh"])for(const preset of ["reels","youtube"])
for(const fit of ["cover","contain","blur"])
for(let mask=0;mask<(1<<boxes.length);mask++){
 boxes.forEach((id,i)=>mk(id).checked=!!(mask>>i&1));
 mk("osSel").value=os;mk("preset").value=preset;mk("fit").value=fit;
 mk("style").value="cinematic-gold";
 buildFn();n++;
 const prompt=mk("agentPrompt").textContent, block=mk("cmds1").textContent;
 const on=id=>mk(id).checked;
 const bad=[];
 if(prompt.includes(")Na execução"))bad.push("glue )Na");
 if(prompt.includes(")Confira"))bad.push("glue )Confira");
 if(prompt.includes("  "))bad.push("double space");
 if(/\\. [a-zà-öø-ÿ]/.test(prompt))bad.push("lowercase after period");
 const pt=on("punch")&&on("trackChk");
 if(pt&&!prompt.includes("(atenção: punch-in × tracking"))bad.push("prompt sem aviso punch×tracking");
 if(pt&&!block.includes("# ⚠ punch-in × tracking:"))bad.push("bloco sem aviso punch×tracking");
 if(!pt&&(prompt+block).includes("punch-in × tracking"))bad.push("aviso punch×tracking indevido");
 if(on("broll")&&on("qaChk")&&!prompt.includes("pausa. Gere work/approval"))bad.push("broll+qa capitalização");
 if(on("broll")&&!on("qaChk")&&!prompt.includes("pausa. Mostre o plano"))bad.push("broll sem qa capitalização");
 if(!on("broll")&&on("qaChk")&&!prompt.includes(" e gere work/approval"))bad.push("sem broll minúscula");
 if(!on("broll")&&!on("qaChk")&&!prompt.includes(" e mostre o plano"))bad.push("sem broll/qa minúscula");
 if(bad.length&&fails.length<5)fails.push({os,preset,fit,mask,bad,prompt});
}
console.log(JSON.stringify({n,fails}));
process.exit(fails.length?1:0);
""" % json.dumps(build_src)
        proc = subprocess.run([node, "-e", harness], capture_output=True,
                              text=True, encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('"fails":[]', proc.stdout)

    def test_style_chip_and_demo_feedback_follow_language_toggle(self):
        # The 24 style chips join the applyLang retarget list, so a copy
        # feedback showing during the toggle is re-labelled (copyBusy path).
        self.assertIn(".demoTitle,#styleChips button", HTML)
        # demoState copy feedback is translated in place, not skipped.
        self.assertNotIn("if(el.dataset.copyFeedback)return;", HTML)
        self.assertIn('replace("✓ comando copiado (saída própria:",'
                      '"✓ command copied (own output:")', HTML)
        self.assertIn('replace("✓ command copied (own output:",'
                      '"✓ comando copiado (saída própria:")', HTML)
        self.assertIn('replace("✗ cópia falhou — copie o comando '
                      'manualmente","✗ copy failed — copy the command '
                      'manually")', HTML)
        self.assertIn('replace("✗ copy failed — copy the command '
                      'manually","✗ cópia falhou — copie o comando '
                      'manualmente")', HTML)

    def test_live_counts_for_scenes_and_prompts(self):
        self.assertIn('<p class="lead" id="sceneCount" tabindex="-1" aria-live="polite"',
                      HTML)
        self.assertIn('<p class="lead" id="promptCount" aria-live="polite"',
                      HTML)
        self.assertIn('$("#promptCount").textContent=en?list.length+'
                      '" prompts found":list.length+" prompts encontrados";',
                      HTML)
        # prompt count sits between the category chips and the grid
        self.assertLess(HTML.index('id="cats"'),
                        HTML.index('id="promptCount"'))
        self.assertLess(HTML.index('id="promptCount"'),
                        HTML.index('id="promptGrid"'))

    def test_copy_fallback_restores_focus(self):
        # Both clipboard fallbacks (copy + copyTxt) save and restore focus
        # around the temporary textarea.
        self.assertEqual(
            HTML.count("const prevFocus=document.activeElement"), 2)
        self.assertEqual(
            HTML.count("if(prevFocus&&prevFocus.focus)prevFocus.focus()"), 2)
        self.assertNotIn('ta.remove()}const en=', HTML)
        self.assertNotIn('ta.remove()}if(btn)', HTML)

    def test_faq_qualifies_supported_systems(self):
        self.assertNotIn("roda em qualquer sistema", HTML)
        self.assertIn("roda no Windows e no Mac (e também no Linux), "
                      "desde que Python 3.11+ e o FFmpeg estejam no PATH;",
                      HTML)

    def test_punch_tracking_warning_in_block_and_prompt(self):
        self.assertIn('if($("#punch").checked&&track)\n'
                      ' lines.push(`# ⚠ punch-in × tracking:', HTML)
        self.assertIn('$("#punch").checked&&track?"(atenção: '
                      'punch-in × tracking', HTML)

    def test_ecosystem_space_and_installer_git(self):
        self.assertNotIn('nunca copiados)<a href="https://github.com/'
                         'JuneYaooo/rea-video">', HTML)
        self.assertIn('nunca copiados): <a href="https://github.com/'
                      'JuneYaooo/rea-video">rea-video</a>', HTML)
        self.assertIn("Python/FFmpeg/Git se faltarem", HTML)
        self.assertNotIn("Python/FFmpeg se faltarem", HTML)


if __name__ == "__main__":
    unittest.main()
