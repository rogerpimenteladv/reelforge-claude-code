"""Loop guard: every surface must agree on counts and version."""
import json, pathlib, re, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class Consistency(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(list(ROOT.glob('.claude/commands/*.md'))), 15)
        self.assertEqual(len(list(ROOT.glob('.claude/skills/*/SKILL.md'))), 6)
        self.assertEqual(len(list(ROOT.glob('.claude/agents/*.md'))), 6)
    def test_version_everywhere(self):
        v = re.search(r'version = "([\d.]+)"', (ROOT/'pyproject.toml').read_text(encoding='utf-8')).group(1)
        for f in ['src/reelforge/__init__.py']:
            self.assertIn(v, (ROOT/f).read_text(encoding='utf-8'))
        self.assertEqual(json.loads((ROOT/'.claude-plugin/plugin.json').read_text(encoding='utf-8'))['version'], v)
        self.assertEqual(json.loads((ROOT/'.claude-plugin/marketplace.json').read_text(encoding='utf-8'))['plugins'][0]['version'], v)
    def test_no_stale_surfaces(self):
        stale = ['<b>50</b> testes','58 unit tests','58 testes','v6.1.1','3.0.0','50 testes','v4.5','Windows-first','12 commands','12 slash','4 skills','3 agents','MCP 8','8 tools']
        for name in ['README.md','README.pt-BR.md','CLAUDE.md','AGENTS.md','docs/index.html','docs/ECOSYSTEM.md']:
            t = (ROOT/name).read_text(encoding='utf-8')
            for s in stale: self.assertNotIn(s, t, f'{s} in {name}')
    def test_no_false_pypi_or_stale_readme_claims(self):
        # PyPI lags the repo until a release publishes: dashboard must not
        # claim the repo version is already on PyPI (found 2026-12-18:
        # dashboard said 6.4.1 on PyPI while PyPI served 6.4.0).
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        v=re.search(r'version = "([\d.]+)"',(ROOT/'pyproject.toml').read_text(encoding='utf-8')).group(1)
        self.assertNotIn(f'id="stPypi">{v}<',dash)
        for name in ['README.md','README.pt-BR.md']:
            t=(ROOT/name).read_text(encoding='utf-8')
            for s in ['a `video-editing` skill','Claude Code skill + slash commands','Windows guide, architecture']:
                self.assertNotIn(s,t,f'{s} in {name}')
    def test_shipped_not_roadmap_and_metadata(self):
        # Found 2026-12-18 (v6.4.3): ROADMAP/COMPARISON/BRAINSTORM listed
        # shipped features as future, ARCHITECTURE/STUDIO were pre-v6,
        # pyproject (PyPI summary) was Windows-only with no Codex/Mac,
        # CI never tested macOS, dashboard sections ran 13/14 before 12.
        for name in ['docs/ROADMAP.md','docs/COMPARISON.md','docs/BRAINSTORM.md',
                     'docs/ARCHITECTURE.md','docs/STUDIO.md','pyproject.toml']:
            t=(ROOT/name).read_text(encoding='utf-8')
            for s in ['34 briefs','Effects are roadmap','v1.0.0 (Studio) ships',
                      'Studio (v1.0)','Desktop on Windows:','- [ ] Face/body tracking',
                      '- [ ] MCP server','- [ ] PyPI release']:
                self.assertNotIn(s,t,f'{s} in {name}')
        py=(ROOT/'pyproject.toml').read_text(encoding='utf-8')
        self.assertIn('Codex Desktop (Windows and Mac)',py)
        self.assertIn('Operating System :: MacOS',py)
        self.assertIn('macos-latest',(ROOT/'.github/workflows/ci.yml').read_text(encoding='utf-8'))
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        self.assertLess(dash.index('>12</span> 3 modos'),dash.index('>13</span> O fluxo completo'))
        self.assertLess(dash.index('>13</span> O fluxo completo'),dash.index('>14</span> Perguntas'))
        self.assertIn('assets/hero.webp',(ROOT/'README.pt-BR.md').read_text(encoding='utf-8'))
    def test_commands_reference_real_cli_and_both_os(self):
        # Found 2026-12-18 (v6.4.4): /distribute told the agent to run the
        # nonexistent `reelforge distribute`; /captions listed 3 of 6 styles;
        # /doctor and CLAUDE.md only gave the Windows FFmpeg fix; dashboard
        # claimed Trusted Publishing auto-release with no publish workflow in
        # the repo; sections 12/13 were English on the PT page and the EN
        # toggle key for the caption gallery no longer matched its heading;
        # README.pt-BR flow sat after the license with a truncated sentence.
        real={'doctor','init','probe','extract-audio','plan','captions','render','analyze','prompts','title','preview','transcribe','batch','studio','motion','kinetic','broll','voice','3d','prompts-export','tracking','retakes','mix','scenes','benchmark','styles','qa','approval','export','cover','seo','mcp','cinema','ecosystem'}
        for f in ROOT.glob('.claude/commands/*.md'):
            for m in re.finditer(r'reelforge ([a-z][a-z0-9-]*)',f.read_text(encoding='utf-8')):
                self.assertIn(m.group(1),real,f'{m.group(1)} in {f.name}')
        cap=(ROOT/'.claude/commands/captions.md').read_text(encoding='utf-8')
        for s in ['cinematic-gold','clean-white','bold-yellow','neon-cyan','minimal-mono','karaoke-box']:
            self.assertIn(s,cap)
        self.assertIn('install.sh',(ROOT/'.claude/commands/doctor.md').read_text(encoding='utf-8'))
        self.assertIn('install.sh',(ROOT/'CLAUDE.md').read_text(encoding='utf-8'))
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        if not list((ROOT/'.github/workflows').glob('*publish*')) and not list((ROOT/'.github/workflows').glob('*release*')):
            self.assertNotIn('Trusted Publishing',dash)
            self.assertNotIn('publica sozinha',dash)
        self.assertIn('>12</span> 3 modos',dash); self.assertIn('>13</span> O fluxo completo',dash)
        self.assertIn('"Galeria de legendas — demos animadas"',dash)
        pt=(ROOT/'README.pt-BR.md').read_text(encoding='utf-8')
        self.assertLess(pt.index('## Fluxo completo'),pt.index('## Licença'))
        self.assertIn('A qualidade da edição é controlável',pt)
        self.assertIn('Quick start (Mac)',(ROOT/'README.md').read_text(encoding='utf-8'))
    def test_dashboard_builder_paths_work_on_mac_and_windows(self):
        # Found 2026-12-18 (v6.4.5): section 03 promised the exact command
        # sequence for PowerShell (Windows) OR the Mac terminal, but the
        # builder and pipeline steps emitted backslash paths
        # (work\\transcript.json) that are literal filenames on macOS.
        # Forward slashes work in both shells. FAQ also listed the caption
        # gallery as an open issue after section 06b shipped it; only the
        # community gallery remains open (docs/BRAINSTORM.md).
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        region=dash[dash.index('/* command builder'):]
        region=region[:region.index('/* prompt bank */')]
        self.assertNotIn('\\\\',region)
        self.assertIn('reelforge probe input/source.mp4',region)
        steps=dash[dash.index('const STEPS'):dash.index('/* caption simulator */')]
        self.assertNotIn('\\\\',steps)
        self.assertIn('galeria com vídeo real do autor (antes/depois)',dash)
    def test_installers_and_hook_work_on_fresh_machines(self):
        # Found 2026-12-18 (v6.4.6): install.ps1 never refreshed PATH after
        # winget (Setup-ReelForge.ps1 did) nor accepted winget agreements,
        # so the one-command Windows install could fail on a fresh machine;
        # install.sh never checked brew/python3 and plain pip3 fails on
        # Homebrew Python (PEP 668); the QA hook called only python3, often
        # a Microsoft Store stub/missing on Windows; FLOW.md told Codex
        # users to run the Claude-only /doctor slash command; CLAUDE.md
        # still mandated backslash doc paths after the v6.4.5 fix.
        ps=(ROOT/'install.ps1').read_text(encoding='utf-8')
        self.assertIn('GetEnvironmentVariable("Path", "Machine")',ps)
        self.assertIn('--accept-package-agreements',ps)
        sh=(ROOT/'install.sh').read_text(encoding='utf-8')
        self.assertIn('command -v brew',sh); self.assertIn('python3.12 python3.11 python3',sh)
        self.assertIn('--break-system-packages',sh)
        hook=(ROOT/'hooks/hooks.json').read_text(encoding='utf-8')
        self.assertIn('qa_reminder.py',hook)  # v6.4.16: script, stdin read once
        self.assertIn('ask it\nto run `reelforge doctor`',(ROOT/'docs/FLOW.md').read_text(encoding='utf-8'))
        self.assertNotIn('Windows paths in docs use backslashes',(ROOT/'CLAUDE.md').read_text(encoding='utf-8'))
    def test_plugin_manifest_loads_components_and_installers_skip_stubs(self):
        # Found 2026-12-18 (v6.4.7): plugin.json declared no component
        # paths, but Claude Code only auto-discovers commands/skills/agents
        # at the plugin ROOT - ours live in .claude/, so a plugin install
        # loaded none of the 15/6/6 the docs promise (only hooks + MCP).
        # The manifest also re-declared hooks/hooks.json, which loads
        # TOGETHER with the auto-discovered file: the QA hook fired twice.
        # install.ps1/Setup-ReelForge.ps1 trusted Get-Command python, which
        # finds the Microsoft Store stub on a fresh Windows; install.sh
        # trusted any python3, but macOS ships 3.9 (< 3.11 required).
        # Dashboard search (DEST) lacked the ecosystem/flow sections and
        # the comparison still said "CI Windows" after macOS CI shipped.
        plugin=json.loads((ROOT/'.claude-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(plugin['commands'],['./.claude/commands/'])
        self.assertEqual(plugin['skills'],['./.claude/skills/'])
        self.assertEqual(len(plugin['agents']),6)
        for a in plugin['agents']:
            self.assertTrue(a.startswith('./.claude/agents/') and a.endswith('.md'),a)
            self.assertTrue((ROOT/a[2:]).exists(),a)
        self.assertNotIn('hooks',plugin)
        for name in ['install.ps1','scripts/windows/Setup-ReelForge.ps1']:
            s=(ROOT/name).read_text(encoding='utf-8')
            self.assertIn('Get-Command py',s,name)  # v6.4.16: py launcher + execute-to-validate (stub fails, real Store Python passes)
            self.assertIn('version_info >= (3, 11)',s,name)
        sh=(ROOT/'install.sh').read_text(encoding='utf-8')
        self.assertIn('version_info >= (3, 11)',sh)
        self.assertIn('python@3.12',sh)  # v6.4.18: pinned brew python + prefix probe
        self.assertIn('/opt/homebrew/bin/brew',sh)
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        dest=dash[dash.index('const DEST'):dash.index('];',dash.index('const DEST'))]
        self.assertIn('#ecosystem',dest); self.assertIn('#flow',dest)
        self.assertNotIn('CI Windows</td>',dash)
        self.assertIn('reelforge-editor, voice-clone, cinema-director, reelforge-qa',dash)
    def test_cross_platform_docs_have_no_windows_only_examples(self):
        # Found 2026-12-18 (v6.4.8): the v6.4.5 forward-slash fix covered
        # the dashboard builder, but the cross-platform layer docs still
        # showed Windows-only examples - STUDIO.md ran
        # .venv\Scripts\reelforge.exe with backslash paths, VOICE/
        # TRACKING-AUDIO/CINEMA/SCENE-LIBRARY/MOTION-BROLL-3D used
        # powershell fences and backslash paths a Mac user cannot paste.
        # README Install offered the Windows one-command but no Mac one;
        # README.pt-BR said install.sh only installs FFmpeg (it also
        # checks/installs Python 3.11+ and pip-installs ReelForge) and
        # had no Mac quick start.
        import re
        for name in ['docs/STUDIO.md','docs/VOICE.md','docs/TRACKING-AUDIO.md',
                     'docs/CINEMA.md','docs/SCENE-LIBRARY.md','docs/MOTION-BROLL-3D.md']:
            s=(ROOT/name).read_text(encoding='utf-8')
            self.assertNotIn('```powershell',s,name)
            self.assertIsNone(re.search(r'\w\\\\\w',s),name)
        readme=(ROOT/'README.md').read_text(encoding='utf-8')
        self.assertIn('install.sh | env -u BASH_ENV -u ENV bash',readme)
        ptbr=(ROOT/'README.pt-BR.md').read_text(encoding='utf-8')
        self.assertIn('Python 3.11+ e FFmpeg via brew',ptbr)
        self.assertIn('Começo rápido (Mac)',ptbr)

    def test_codex_does_not_claim_claude_plugin_components(self):
        # Found 2026-12-18 (v6.4.9): README/README.pt-BR/dashboard/FLOW
        # said Codex Desktop loads the 15 slash commands, 6 skills,
        # 6 agents and QA hook (dashboard: "carregam modos, agentes e
        # MCP"; FLOW: "load everything"). Codex loads AGENTS.md (3 modes
        # and rules) + MCP via .codex/config.toml only; commands/skills/
        # agents/hook are Claude Code plugin components. README layout
        # also put the QA hook in .claude/ (it lives in hooks/).
        for name in ['README.md','README.pt-BR.md','docs/index.html','docs/FLOW.md','docs/WORKFLOWS.md']:
            s=(ROOT/name).read_text(encoding='utf-8')
            for bad in ['carregam modos, agentes e MCP','load everything',
                        'dentro do Claude Code e Codex Desktop (Windows e Mac), sem copiar comando',
                        'o Claude Code e o Codex Desktop chamam o ReelForge nativamente']:
                self.assertNotIn(bad,s,f'{bad} in {name}')
            self.assertIn('.codex/config.toml',s,name)
        self.assertIn('hooks/                QA hook',(ROOT/'README.md').read_text(encoding='utf-8'))
        self.assertNotIn('.claude/              15 commands, 6 skills, 6 agents, QA hook',(ROOT/'README.md').read_text(encoding='utf-8'))

    def test_codex_qualifiers_and_prompt_bank_app_neutral(self):
        # Found 2026-12-18 (v6.4.10): the v6.4.9 guard only blocked exact
        # phrases, so variants escaped - README.pt-BR still said
        # AGENTS.md + .codex/config.toml load "modos, agentes e MCP"
        # (line-wrapped), 3-mode slash commands and Mac quick starts were
        # presented for Codex, ECOSYSTEM/FLOW/WORKFLOWS/ROADMAP and
        # dashboard 12/13 used subagents/orchestrator/hook unqualified,
        # plugin descriptions implied 15/6/6 in both apps, and the
        # 100-prompt bank sold for Claude Code or Codex (Windows and Mac)
        # opened with Claude-only slash commands + backslash paths.
        # .github/workflows/publish.yml also existed on GitHub since
        # 2026-12-16 but was missing locally, which produced the false
        # v6.4.4 "no publish workflow" claim.
        import json as _json
        surfaces = ['README.md','README.pt-BR.md','docs/index.html','docs/FLOW.md',
                    'docs/WORKFLOWS.md','docs/ECOSYSTEM.md','docs/ROADMAP.md',
                    'docs/PROMPT-BANK.md','.claude-plugin/plugin.json',
                    '.claude-plugin/marketplace.json','src/reelforge/prompts.py']
        for name in surfaces:
            flat = ' '.join((ROOT/name).read_text(encoding='utf-8').split())
            for bad in ['carregam modos, agentes','modos, agentes e MCP',
                        'ask for `/edit-video` as above',
                        'peça `/edit-video` como acima',
                        'Windows e Claude Desktop',
                        'agents analyze, surpass','agentes analisam, superam']:
                self.assertNotIn(bad, flat, f'{bad} in {name}')
        for name in ['docs/ECOSYSTEM.md','docs/FLOW.md','docs/WORKFLOWS.md','docs/ROADMAP.md']:
            self.assertIn('AGENTS.md', (ROOT/name).read_text(encoding='utf-8'), name)
        for name in ['.claude-plugin/plugin.json','.claude-plugin/marketplace.json']:
            t = (ROOT/name).read_text(encoding='utf-8')
            self.assertIn('Claude Code plugin with 15 commands', t, name)
            self.assertIn('Codex: AGENTS.md + MCP', t, name)
        dash = (ROOT/'docs/index.html').read_text(encoding='utf-8')
        m = re.search(r'const PROMPTS = (\[.*\]);', dash)
        prompts = _json.loads(m.group(1))
        self.assertEqual(len(prompts), 100)
        for pr in prompts:
            self.assertIsNone(re.match(r'/[a-z][a-z-]+', pr['prompt']), pr['id'])
            self.assertNotIn('\\', pr['prompt'], pr['id'])
        bank = (ROOT/'docs/PROMPT-BANK.md').read_text(encoding='utf-8')
        self.assertIn('Claude Code Desktop and Codex Desktop (Windows and Mac)', bank)
        self.assertIn('Claude Code Desktop and Codex Desktop (Windows and Mac)',
                      (ROOT/'src/reelforge/cli.py').read_text(encoding='utf-8'))
        pub = ROOT/'.github/workflows/publish.yml'
        self.assertTrue(pub.exists(), 'publish.yml missing locally')
        pub_t = pub.read_text(encoding='utf-8')
        self.assertIn('types: [published]', pub_t)
        self.assertIn('Trusted Publishing', pub_t)
        self.assertIn('Trusted Publishing', dash)
    def test_dashboard_section_headings_numbered(self):
        dash = (ROOT/'docs/index.html').read_text(encoding='utf-8')
        heads = re.findall(r'<h2>(.*?)</h2>', dash)
        self.assertGreaterEqual(len(heads), 14)
        for h in heads:
            self.assertRegex(h, r'^<span class="n">\d+b?</span> ', h)
    def test_modes_and_codex_everywhere(self):
        for name in ['README.md','CLAUDE.md','AGENTS.md','docs/index.html','docs/ECOSYSTEM.md']:
            t = (ROOT/name).read_text(encoding='utf-8')
            self.assertIn('Codex', t, name)
    def test_prompt_bank_covers_mac_and_example_scripts(self):
        import sys
        sys.path.insert(0, str(ROOT / 'src'))
        from reelforge.prompts import PROMPTS
        mac = [pr for pr in PROMPTS if 'Mac' in pr['title'] + pr['prompt']]
        self.assertGreaterEqual(len(mac), 3, 'prompt bank marketed Windows+Mac needs Mac prompts')
        for pr in PROMPTS:
            if pr['category'] == 'Começo rápido':
                self.assertNotIn('Diagnóstico do Windows', pr['title'], pr['id'])
                self.assertNotIn('doctor no Windows', pr['prompt'], pr['id'])
        self.assertTrue((ROOT / 'scripts/windows/Render-Example.ps1').exists())
        self.assertTrue((ROOT / 'scripts/macos/render-example.sh').exists())
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('scripts/macos/render-example.sh', readme)
        bank = (ROOT / 'docs/PROMPT-BANK.md').read_text(encoding='utf-8')
        self.assertIn('Windows, Mac e apps desktop', bank)
        self.assertNotIn('## Windows e apps desktop', bank)
    def test_user_titles_escaped_in_filtergraph_and_players(self):
        # Found 2026-12-18 (v6.4.13): cinema drawtext interpolated the
        # user title raw, so an apostrophe (L'Oréal) or colon (Produto:
        # lançamento) made FFmpeg reject the whole graph (exit 234),
        # and the cinema/3D HTML players interpolated the title raw
        # into <title> and the inline JSON, so </title><script> in a
        # title broke out of both.
        import sys
        sys.path.insert(0, str(ROOT / 'src'))
        from reelforge.cinema import build_plan, ffmpeg_filtergraph, html_player
        from reelforge.three_d import three_scene_html
        title = "L'Oréal: 50% off"
        graph = ffmpeg_filtergraph(build_plan(title, ['morph-blob-hero'], 1.0))
        # v6.4.37 correction: the '\'' close-reopen form renders a
        # BLANK title (FFmpeg exit 0, 0 white pixels, verified); the
        # typographic apostrophe + \: + \% renders the full title.
        self.assertIn(r"text='L’Oréal\: 50\% off'", graph)
        evil = '</title><script>alert(1)</script>'
        for page in [html_player(build_plan(evil, ['morph-blob-hero'], 1.0)),
                     three_scene_html(evil, evil)]:
            self.assertNotIn(evil, page)
            self.assertIn('&lt;/title&gt;', page)
    def test_generated_scripts_and_previews_escape_user_text(self):
        # Found 2026-12-18 (v6.4.14): blender_script interpolated the
        # user title raw into the generated script's docstring, so a
        # title containing triple quotes injected arbitrary Python
        # into a file the user runs in Blender; scene_preview_html
        # interpolated title/palette/camera raw; require_tool told Mac
        # users to run the Windows PowerShell setup.
        import sys
        sys.path.insert(0, str(ROOT / 'src'))
        from reelforge.three_d import blender_script
        from reelforge.scenes import scene_library, scene_preview_html
        evil = 'x"""\nimport os; os.system("id")\n"""'
        script = blender_script(evil)
        compile(script, 'blender_scene.py', 'exec')
        self.assertNotIn('os.system("id")\n"""\nimport bpy', script)
        self.assertIn('TITLE = ' + repr(evil), script)
        self.assertIn('Windows or Mac', script)
        scene = dict(scene_library()[0])
        scene['title'] = '</title><script>alert(1)</script>'
        page = scene_preview_html(scene)
        self.assertNotIn('</title><script>', page)
        self.assertIn('&lt;/title&gt;', page)
        src = (ROOT / 'src/reelforge/ffmpeg_tools.py').read_text(encoding='utf-8')
        self.assertIn('darwin', src)
        self.assertIn('./install.sh', src)
    def test_documented_commands_and_builder_are_executable(self):
        # Found 2026-12-18 (v6.4.16): docs showed `voice qa <file>` and
        # `captions --edl ...` (both argparse errors), dashboard builder
        # referenced a studio.json it might not create, dropped kinetic/
        # lower overlays, probed the pre-mix file; style chips copied a
        # render without positionals; EN toggle overwrote its own label;
        # installers left reelforge off PATH and never mentioned the
        # plugin; QA hook output never reached the model.
        docs = {name: (ROOT/name).read_text(encoding='utf-8') for name in
                ['README.md','CLAUDE.md','docs/VOICE.md','docs/FLOW.md',
                 'docs/WINDOWS-CLAUDE-CODE-DESKTOP.md',
                 '.claude/commands/studio.md','.claude/commands/doctor.md',
                 '.claude/commands/onboard.md',
                 '.claude/skills/distribution/SKILL.md']}
        self.assertIn('voice qa --sample', docs['docs/VOICE.md'])
        for name, text in docs.items():
            self.assertNotIn('reelforge captions --edl', text, name)
        self.assertNotIn('Qwen', docs['docs/FLOW.md'])
        self.assertIn('reelforge plan work/transcript.json',
                      docs['.claude/commands/studio.md'])
        self.assertIn('reelforge-editor', docs['.claude/commands/onboard.md'])
        self.assertIn('work/seo.json',
                      docs['.claude/skills/distribution/SKILL.md'])
        dash = (ROOT/'docs/index.html').read_text(encoding='utf-8')
        for needle in ['--overlay-ass "+o', 'current="output/final-mix.mp4"',
                       'studio?" --studio work/studio.json":""',
                       'render input/source.mp4 output/estilo-',
                       'button:not(#langBtn)', '"Ecossistema":"Ecosystem"',
                       '["Instalação","#install","Install"]', 'sceneCopy',
                       'PYTHONPATH=src python3 -m unittest discover']:
            self.assertIn(needle, dash, needle)
        self.assertNotIn('preview jogável · clique copia o prompt</p></div>`).join("")||', dash)
        ps1 = (ROOT/'install.ps1').read_text(encoding='utf-8')
        for needle in ['RegistryValueKind]::ExpandString', 'Assert-LastExit',
                       '/plugin install reelforge-claude-code@reelforge',
                       'Get-Command reelforge']:
            self.assertIn(needle, ps1, needle)
        sh = (ROOT/'install.sh').read_text(encoding='utf-8')
        self.assertIn('ffprobe', sh)
        self.assertIn('/plugin install', sh)
        hook = (ROOT/'hooks/qa_reminder.py').read_text(encoding='utf-8')
        self.assertIn('additionalContext', hook)
        self.assertIn('--dry-run', hook)
        self.assertIn('qa_reminder.py', (ROOT/'hooks/hooks.json').read_text(encoding='utf-8'))
    def test_audit_6418_surfaces(self):
        # Found 2026-12-18 (v6.4.18): onboard/doctor allowed-tools
        # pre-approved any git clone/pip install/PowerShell, defeating
        # the consent rule; /doctor sent Windows users to an editable
        # install inside the plugin cache without [transcribe];
        # dashboard QA card promised MP4 checks qa does not do,
        # benchmark stars lagged the repo snapshot, share card had
        # no image; VOICE.md OpenVoice template did not exist.
        onboard=(ROOT/'.claude/commands/onboard.md').read_text(encoding='utf-8')
        doctor=(ROOT/'.claude/commands/doctor.md').read_text(encoding='utf-8')
        for bad in ['Bash(git clone','Bash(pip install']:
            self.assertNotIn(bad,onboard)
        self.assertNotIn('Bash(powershell:',doctor)
        self.assertIn('${CLAUDE_PLUGIN_ROOT}/install.ps1',doctor)
        self.assertNotIn('Setup-ReelForge.ps1',doctor)
        dash=(ROOT/'docs/index.html').read_text(encoding='utf-8')
        self.assertIn('og:image',dash)
        self.assertNotIn('20.052',dash)
        self.assertNotIn('Verificação automática do MP4',dash)
        self.assertIn('requer assets/music.mp3',dash)
        self.assertTrue((ROOT/'.gitattributes').exists())
        self.assertIn('OpenVoice converter template',(ROOT/'docs/VOICE.md').read_text(encoding='utf-8'))
        self.assertIn("applies the style's color grade only",(ROOT/'README.md').read_text(encoding='utf-8'))
    def test_test_count_matches_suite_on_every_surface(self):
        # Found 2026-12-18 (v6.4.15): dashboard badge + README said 74
        # tests, README.pt-BR said 75, suite ran 75 -- the old guard
        # hard-coded the stale 74, so it passed while surfaces lied.
        # Derive the real count and check every mention against it.
        n = unittest.TestLoader().discover(str(ROOT/'tests')).countTestCases()
        pats = [r'(\d+) unit tests', r'(\d+) testes', r'<b>(\d+)</b> testes', r'<b>(\d+)</b> <span class="i18n">testes</span>']
        for name in ['README.md','README.pt-BR.md','docs/index.html']:
            t = (ROOT/name).read_text(encoding='utf-8')
            found = [int(m) for pat in pats for m in re.findall(pat, t)]
            self.assertTrue(found, f'no test count in {name}')
            self.assertEqual(set(found), {n}, f'{name} claims {found}, suite={n}')
if __name__ == '__main__': unittest.main()
