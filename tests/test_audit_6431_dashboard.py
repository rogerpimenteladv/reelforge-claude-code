"""Guards for audit-loop v6.4.32 dashboard findings."""
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "docs" / "index.html") \
    .read_text(encoding="utf-8")


class Audit6431Dashboard(unittest.TestCase):
    def test_nav_actions_before_section_links(self):
        # EN/Share/Search must stay visible: they precede the scrollable links.
        self.assertLess(HTML.index('id="paletteBtn"'),
                        HTML.index('<a href="#pipeline">'))
        self.assertLess(HTML.index('id="langBtn"'),
                        HTML.index('<a href="#pipeline">'))
        self.assertLess(HTML.index('id="shareBtn"'),
                        HTML.index('<a href="#pipeline">'))
        self.assertEqual(HTML.count('id="langBtn"'), 1)
        self.assertEqual(HTML.count('id="shareBtn"'), 1)

    def test_escape_and_ctrlk_do_not_stack_or_refocus_closed_modal(self):
        self.assertIn(
            'function closeScene(){if($("#sceneModal").style.display'
            '!=="flex")return;', HTML)
        self.assertIn(
            'const sm=document.querySelector("#sceneModal");'
            'if(sm&&sm.style.display==="flex")', HTML)
        self.assertIn('cb.click();}openPal();', HTML)

    def test_copy_feedback_keeps_original_label(self):
        self.assertIn('btn.dataset.copyBusy==="1")return false', HTML)
        self.assertIn('btn.dataset.origLabel=btn.textContent', HTML)
        self.assertIn('clearTimeout(btn._copyTimer)', HTML)
        self.assertIn('btn.textContent=btn.dataset.origLabel', HTML)
        self.assertIn('delete btn.dataset.copyBusy', HTML)
        # language toggle during feedback retargets the restored label
        self.assertIn('el.dataset.copyBusy){el.dataset.origLabel=', HTML)  # v6.4.32
        # toast clears its previous timer
        self.assertIn('clearTimeout(toastTimer)', HTML)
        # style chips are real buttons, not span[role=button]
        self.assertIn('const el=document.createElement("button");'
                      'el.type="button";el.className="chip";', HTML)
        self.assertNotIn('document.createElement("span");el.textContent=s;'
                         'el.tabIndex=0', HTML)
        self.assertIn('querySelectorAll("#styleChips button")', HTML)
        self.assertIn('.chips span,.chips button{', HTML)

    def test_en_dynamic_residues(self):
        # sceneCount loading/error states are translatable
        self.assertIn('"Loading library…"', HTML)
        self.assertIn('"Library available via CLI: reelforge scenes list"',
                      HTML)
        self.assertIn('window.__rfLang==="en"?"Library available via CLI:',
                      HTML)
        # mixed demo titles translate via I18N + .demoTitle
        for pt, en in [("Prompt → produto", "Prompt → product"),
                       ("Chat → calendário", "Chat → calendar"),
                       ("Glass orb + galeria", "Glass orb + gallery"),
                       ("Timeline + custo", "Timeline + cost")]:
            self.assertIn(f'"{pt}":"{en}"', HTML)
        self.assertIn('class="demoTitle"', HTML)
        self.assertIn('.i18n,.demoTitle', HTML)
        # badges/stats labels, search labels/placeholders
        for key in ['"versão":"version"', '"testes":"tests"',
                    '"estrelas no GitHub":"GitHub stars"',
                    '"versão no PyPI":"PyPI version"',
                    '"Buscar prompts":"Search prompts"',
                    '"Buscar cenas":"Search scenes"']:
            self.assertIn(key, HTML)
        self.assertIn('class="i18n">versão</span> <b>6.4.65</b>', HTML)
        self.assertIn('Search: voice, motion, b-roll', HTML)
        self.assertIn('Search scenes: legal, 3d, loop', HTML)
        # pipeline detail translates and survives language toggle
        self.assertIn('const DETAIL_EN={', HTML)
        self.assertIn('DETAIL_EN[s[1]]||s[4]', HTML)
        self.assertIn('showStep(curStep)}renderSteps();', HTML)
        # prompt search haystack includes the EN category
        self.assertIn('p.category+" "+(CAT_EN[p.category]||"")', HTML)

    def test_builder_preview_35s_qualified(self):
        self.assertIn('em 3.5s confira o lower-third, que começa aos 3,2s',
                      HTML)
        self.assertIn('o slot do B-roll não é garantido em 3.5s', HTML)
        self.assertIn('confira os tempos dos slots em work/broll.json', HTML)
        self.assertIn('(3.5s confere o lower-third, que começa aos 3,2s)',
                      HTML)
        self.assertNotIn('lower-third/B-roll começam depois dos 3s', HTML)

    def test_agent_prompt_transcribe_doctor_placeholders(self):
        self.assertIn('Se work/transcript.json não existir, transcreva antes '
                      'com reelforge transcribe input/source.mp4', HTML)
        self.assertIn('reelforge-claude-code[transcribe]', HTML)
        self.assertIn('a versão instalada é >= a versão 6.4.65 (a deste '
                      'dashboard', HTML)
        self.assertIn('placeholders \\"SEU TÍTULO\\" e subtítulo '
                      '\\"Sua promessa\\"', HTML)
        self.assertIn('placeholders \\"SEU NOME\\" e subtítulo '
                      '\\"Sua área\\"', HTML)

    def test_print_solid_dark_no_backgrounds(self):
        self.assertIn('h1{background:none!important;color:#000!important;'
                      '-webkit-text-fill-color:#000}', HTML)
        self.assertIn('.lead,.card p,th,pre,td', HTML)
        self.assertIn('.card,details,.badge,.stat,pre,.step,.install{background:none'
                      '!important}', HTML)

    def test_canvas_role_img_and_labels(self):
        # 6 caption demos + scene canvas + cinema demo template
        self.assertEqual(HTML.count('role="img" aria-label="Demo animada'), 6)
        self.assertIn('<canvas id="sceneCanvas"', HTML)
        self.assertIn('role="img" aria-label="Preview genérico em canvas '
                      'da cena"', HTML)
        self.assertIn('role="img" aria-label="Demo cinema: ', HTML)
        self.assertIn('scv.dataset.sceneTitle=s.title', HTML)

    def test_palette_aria(self):
        self.assertIn('role="combobox" aria-expanded="false" '
                      'aria-controls="paletteList"', HTML)
        self.assertIn('aria-haspopup="dialog" aria-expanded="false" '
                      'aria-controls="palette"', HTML)
        self.assertIn('else{pq.removeAttribute("aria-activedescendant");',
                      HTML)
        self.assertNotIn('aria-activedescendant",pl.firstChild?'
                         '"pal-item-0":""', HTML)
        self.assertIn('pq.setAttribute("aria-expanded","true")', HTML)
        self.assertIn('pq.setAttribute("aria-expanded","false")', HTML)

    def test_builder_default_shell_and_paused_loops(self):
        self.assertIn('/Mac|Linux|iPhone|iPad/i.test(navigator.platform||'
                      'navigator.userAgent||""))$("#osSel").value="sh";',
                      HTML)
        self.assertEqual(
            HTML.count('s.onScreen&&(s.playing||!s.drawn)'), 4)
        self.assertIn('s.playing=!s.playing;s.drawn=false;syncDemo()', HTML)
        self.assertIn('s.playing=!s.playing;s.drawn=false;syncCap()', HTML)

    def test_tables_and_skip_target(self):
        self.assertEqual(HTML.count('<caption>'), 2)
        self.assertEqual(HTML.count('<th scope="col">'), 8)
        self.assertIn('<section id="builder" tabindex="-1">', HTML)

    def test_section12_intro_order_install_companions_mode(self):
        intro = HTML.split('<section id="ecosystem" tabindex="-1">')[1] \
            .split("<div class=\"grid\">")[0]
        self.assertLess(intro.index("instale primeiro"),
                        intro.index("13 repositórios companheiros"))
        self.assertLess(intro.index("13 repositórios companheiros"),
                        intro.index("escolha 1 dos 3 modos"))
        self.assertIn("com consentimento", intro)
        self.assertNotIn("escolha um modo.</p>", HTML)

    def test_builder_prompt_conditional_clauses(self):
        # tracking: render source + clean EDL for captions/QA/SEO
        self.assertIn('if(track)exec.push("com tracking, o render usa '
                      'work/source.mp4 como fonte e '
                      'render/captions/studio/kinetic/broll/approval/QA/SEO usam '
                      'work/edl-clean.json', HTML)
        # QA: --caption-size from the style map (hoisted to build scope)
        self.assertEqual(HTML.count("const CAPSIZE={"), 1)
        self.assertLess(HTML.index("const CAPSIZE={"),
                        HTML.index('$("#agentPrompt")'))
        self.assertIn("if(qa)exec.push(`passe --edl ${edl} --analysis work/analysis.json --captions work/captions.ass e --caption-size "
                      "${CAPSIZE[st]||64}${studio?", HTML)
        # kinetic: explicit --style impact, matching the command block
        self.assertIn('exec.push("kinetic typography já gerada no plano com '
                      '--style impact (work/kinetic.ass', HTML)
        self.assertIn("reelforge kinetic work/transcript.json --edl "
                      "${edl} --preset ${preset} --style impact", HTML)
        # cinema: SEU PRODUTO is a placeholder to confirm
        self.assertIn('--title \\"SEU PRODUTO\\" — placeholder: confirme '
                      'o nome real do produto comigo antes de renderizar',
                      HTML)

    def test_palette_ctrlk_toggle_and_focus_target(self):
        # Ctrl+K with palette open closes it (return focus + query kept:
        # closePal refocuses palReturnFocus and openPal no longer clears)
        self.assertIn('if(pal.classList.contains("open")){closePal();'
                      'return;}', HTML)
        self.assertIn("renderPal(pq.value);pq.focus();}", HTML)
        self.assertNotIn('pq.value="";renderPal("");', HTML)
        self.assertIn("if(palReturnFocus&&palReturnFocus.focus)"
                      "palReturnFocus.focus()", HTML)
        # navigating focuses the destination section without a jump
        self.assertIn("tgt.scrollIntoView({behavior:rm?\"auto\":"
                      "\"smooth\"});tgt.focus({preventScroll:true});",
                      HTML)
        self.assertEqual(HTML.count('<section id='), 16)
        self.assertEqual(
            HTML.count('tabindex="-1">'), 16)

    def test_slash_shortcut_guards(self):
        self.assertIn('else if(e.key==="/"&&!e.ctrlKey&&!e.metaKey'
                      '&&!e.altKey&&!pal.classList.contains("open")'
                      '&&document.querySelector("#sceneModal")'
                      '.style.display!=="flex"', HTML)

    def test_topbtn_hidden_with_scene_modal_and_print(self):
        self.assertIn('modal.style.display="flex";const tbEl='
                      '$("#topBtn");if(tbEl)tbEl.style.display="none";',
                      HTML)
        self.assertIn('tbEl.style.display=scrollY>700?"block":"none";',
                      HTML)
        self.assertIn('tb.style.display=scrollY>700&&document'
                      '.querySelector("#sceneModal").style.display'
                      '!=="flex"?"block":"none"', HTML)
        self.assertIn("@media print{nav.top,#topBtn,#palette,"
                      "#sceneModal,.btns,.toast,#styleChips,#cats,"
                      "button.act,.promptCopy,.sceneCopy,.capToggle,"
                      ".demoToggle,.demoCopy,#sceneMore,.phone,"
                      ".scenePreview,.demoState,canvas,select,input,.check,"
                      "label[for],#sceneHint,.scenePreviewHint{display:none!important}",
                      HTML)

    def test_simulator_reduced_motion_static_final(self):
        self.assertIn('if(matchMedia("(prefers-reduced-motion: '
                      'reduce)").matches){clearInterval(capTimer);'
                      'capTimer=null;bar.style.transition="none";'
                      'bar.style.width="100%";drawCap(2);'
                      'btn.removeAttribute("aria-disabled");return}', HTML)
        # the interval only starts after that early return
        play = HTML.split('$("#play").onclick=')[1].split("/* command")[0]
        self.assertLess(play.index("prefers-reduced-motion"),
                        play.index("setInterval"))

    def test_tblwrap_focusable_regions(self):
        self.assertEqual(HTML.count('class="tblwrap" tabindex="0" '
                                    'role="region" aria-label='), 2)
        self.assertIn('aria-label="Tabela de benchmark (rolável)"', HTML)
        self.assertIn('aria-label="Tabela de comparação (rolável)"', HTML)
        self.assertIn('"Tabela de benchmark (rolável)":"Benchmark '
                      'table (scrollable)"', HTML)
        self.assertIn('"Tabela de comparação (rolável)":"Comparison '
                      'table (scrollable)"', HTML)

    def test_searches_trim_and_spaced_haystacks(self):
        self.assertIn('const q=fold($("#q").value.trim());', HTML)
        self.assertIn('fold(p.title+" "+p.goal+" "+p.prompt+" "'
                      '+p.category+" "+(CAT_EN[p.category]||""))', HTML)
        self.assertIn('const q=fold(($("#sceneQ").value||"").trim());',
                      HTML)
        self.assertIn('fold(s.id+" "+s.title+" "+s.category+" "'
                      '+s.technique+" "+s.archetype+" "+s.palette+" "'
                      '+s.camera+" "+s.format+" "+s.prompt)', HTML)
        self.assertIn('const qf=fold2(q.trim());return !qf||'
                      '(fold2(d[0])+" "+fold2(d[2]||"")).includes(qf)', HTML)

    def test_pause_no_qa_broll_clause_pt_en(self):
        self.assertIn('review the plan"+(broll?"; also review '
                      'slots/licenses in work/broll.json":"")'
                      '+" before Block 2.', HTML)
        self.assertIn('confira o plano (EDL/legendas)"+(broll?"; '
                      'confira também slots/licenças em '
                      'work/broll.json":"")+" e só rode o Bloco 2',
                      HTML)

    def test_copytxt_announces_via_toast_status(self):
        self.assertIn('<div class="toast" id="toast" role="status" '
                      'aria-live="polite">', HTML)
        self.assertIn('if(typeof toast==="function")toast(ok?'
                      '(window.__rfLang==="en"?"Copied ✓":"Copiado ✓")'
                      ':(window.__rfLang==="en"?"Failed — copy manually"'
                      ':"Falhou — copie manualmente"));return ok}', HTML)

    def test_version_untouched(self):
        self.assertIn('<b>6.4.65</b>', HTML)  # bumped by orchestrator each round
        self.assertIn('(repo 6.4.65)', HTML)


if __name__ == "__main__":
    unittest.main()
