# Roadmap

ReelForge v6.4.62 ships, operated from Claude Code Desktop and Codex
Desktop on Windows and Mac (3 onboarding modes, companion ecosystem
with consent-gated installs, MCP server with 9 tools, QA loop; the
15 commands / 6 skills / 6 agents / QA hook are Claude Code plugin
components, while Codex loads AGENTS.md + MCP): probe, local transcription, editorial
analytics, pause-cut EDL with punch-in, retake detection, six caption
styles, studio storyboard planner, kinetic typography (4 styles),
motion graphics (lower-third/counter/chart/callout/progress), B-roll
catalog + keyword/token phrase-matching plan (no embeddings) + license manifest + PiP/fullscreen/split
compositing, voice-clone studio (consent, sample QA,
XTTS/F5/OpenVoice/ElevenLabs plans), face tracking / auto-reframe,
music/SFX mix with sidechain ducking, 52 cinema templates, 24
one-command styles, approval sheet + self-check QA, timeline export
(CMX3600/FCPXML), cover + SEO pack, a 100-prompt bank in 17
categories plus 768 generated scene prompts (868 counted),
safe-zone previews, batch renders, an interactive dashboard and a
PyPI release (`pip install reelforge-claude-code`).

Next, in rough order (canonical ordered list; BRAINSTORM.md is the wider candidate pool):

- [ ] Gallery with a real edit by the author (before/after)
- [ ] Render-quality benchmark vs. comparable projects (not just the
      feature checklist)
- [ ] Full English dashboard (PT/EN toggle ships today; PT-BR is the complete surface)
- [ ] Signed Windows installer (no SmartScreen warning)
- [ ] Silence + loudness report (integrated LUFS before/after,
      clipping detection, background-noise estimate)
- [ ] Hook variants and cover/thumbnail frame picker (sharpest,
      eyes-open frame scoring)
- [ ] SRT/VTT/ASS round-trip and caption translation track (PT->EN)
- [ ] Project templates (lawyer authority, sales VSL, podcast clip,
      course lesson)
- [ ] HyperFrames/Remotion composition export for heavy motion design
- [ ] Metrics diary: optional local CSV of post performance vs. edit
      choices

Contributions welcome; open an issue first so the design stays coherent.
