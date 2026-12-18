# Audit loop log — every pass, what was found and fixed

- v6.0.0 3 modes, ecosystem catalog (13 repos, licenses), Codex Desktop, 15/6/6.
- v6.1.0 stale README counts/badge, dashboard v18 ecosystem section, MCP 9th tool.
- v6.1.1 PyPI page exposed stale README status/tests, README.pt-BR v1, CLAUDE counts, dashboard cards, Windows-first wording. Dashboard v19.
- v6.2.0 consistency test guard (counts/version/no-stale/Codex), WORKFLOWS.md. 62 tests.
- v6.3.0 complete user flow: FLOW.md, README flow section, dashboard v20 section 14.
- v6.4.0 dashboard nav ecosystem/flow links, FLOW linked from AGENTS/CLAUDE, README.pt-BR flow, install.sh macOS. Dashboard v21.
- v6.4.0 live verification: PyPI serving 6.4.0, dashboard v21 live with flow+ecosystem sections, zero broken internal links, examples/scenes JSON valid.

Standing honest limits: no auto-install without user consent; AGPL code
never copied into this MIT repo; surpassing references and voice
similarity are measured in the QA loop / by the user listening, never
guaranteed; community/adoption cannot be decreed.
- v6.4.1/dashboard v24: hero version/tests, install cards Claude+Codex, README status sync; scheduled 2h audit loop active.
- v6.4.2/dashboard v25 (2026-12-18 13:20 -03): README.pt-BR 58 testes stale (guard was failing), dashboard falsely claimed 6.4.1 on PyPI (verified live: PyPI 6.4.0, its README still v6.1.1/58), README native/layout bullets pre-plugin; fixed + new guard test; 63 tests. Publication pending approval.
- v6.4.3/dashboard v26 (2026-12-18 13:22 -03): ROADMAP/COMPARISON/BRAINSTORM listed shipped tracking/retakes/mix/MCP/PyPI as future and 34 briefs; ARCHITECTURE (3 modules/7 commands) and STUDIO (v1.0, Windows-only) pre-v6; pyproject Windows-only/no Codex (PyPI summary); CI had no macOS despite Mac claim; dashboard sections 13/14 before 12; README.pt-BR hero.svg + no install section; CINEMA listed 12 of 52 templates. Fixed + new guard test; 64 tests. Publication pending approval.
- v6.4.4/dashboard v27 (2026-12-18 13:54 -03): /distribute called nonexistent CLI subcommand, /captions 3-of-6 styles, /doctor+CLAUDE Windows-only fix, dashboard Trusted Publishing auto-release claim with no publish workflow, sections 12/13 English on PT page + stale EN-toggle key, README.pt-BR flow after license + truncated sentence, README no Mac quick start. Fixed + new guard test; 65 tests. Publication pending approval.
- v6.4.5/dashboard v28 (2026-12-18 14:03 -03): dashboard builder+pipeline steps emitted backslash paths while promising Mac terminal sequence; FAQ listed shipped caption gallery as open issue. Fixed to forward slashes (PowerShell+Mac) + community-gallery wording; new guard test; 66 tests. Publication pending approval.
- v6.4.6/dashboard v29 (2026-12-18 14:06 -03): install.ps1 no PATH refresh/winget agreements, install.sh no brew/python3 check + PEP 668 pip3 failure, QA hook python3-only (Windows Store stub), FLOW /doctor told to Codex users, CLAUDE.md backslash rule contradicting v6.4.5. Fixed + new guard test; 67 tests. Publication pending approval.
- v6.4.7/dashboard v30 (2026-12-18 14:09 -03): plugin.json declared no component paths (Claude Code auto-discovers commands/skills/agents only at plugin root; ours are in .claude/, so plugin installs loaded none of 15/6/6) and re-declared hooks/hooks.json (QA hook fired twice); install.ps1/Setup trusted Get-Command python = Microsoft Store stub on fresh Windows, install.sh trusted macOS python3 3.9 (<3.11); dashboard DEST search missing ecosystem/flow, comparison "CI Windows" stale, agent names inexact. Fixed + new guard test; 68 tests. Publication pending approval.
- v6.4.8/dashboard v31 (2026-12-18 14:13 -03): cross-platform layer docs (STUDIO/VOICE/TRACKING-AUDIO/CINEMA/SCENE-LIBRARY/MOTION-BROLL-3D) still Windows-only examples (.venv\Scripts\reelforge.exe, powershell fences, backslash paths) after v6.4.5 dashboard fix; README Install had no Mac one-command; README.pt-BR install.sh bullet FFmpeg-only + no Mac quick start. Fixed + new guard test; 69 tests. Publication pending approval.
- v6.4.9/dashboard v32 (2026-12-18 14:16 -03): README/README.pt-BR/dashboard/FLOW/WORKFLOWS claimed Codex Desktop loads the Claude plugin's 15 commands/6 skills/6 agents/QA hook ("carregam modos, agentes e MCP", "load everything"); Codex loads AGENTS.md + MCP (.codex/config.toml) only. README layout put QA hook in .claude/ (it is hooks/). Fixed + new guard test; 70 tests. Publication pending approval.
