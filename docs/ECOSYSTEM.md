# Ecosystem, 3 modes, agents, workflows, loop engineering

ReelForge runs inside **Claude Code Desktop and Codex Desktop, Windows
and Mac** (plugin marketplace + `AGENTS.md` + `.codex/config.toml` MCP).

## First interaction — choose a mode

1. **Reference + narration** — send reference video(s), narration text,
   voice sample (consent). Agents analyze, clone, storyboard surpassing
   each technique, render, QA-loop.
2. **Edit with reference** — send reference(s) + raw video. Full edit
   surpassing the references.
3. **Edit from scratch** — send raw video, pick among 24 styles, 52
   cinema templates, 768 scenes, kinetic/motion/B-roll/3D options.

## Companion ecosystem (optional, consent before install)

`reelforge ecosystem catalog [--mode 1|2|3]` — rea-video, hypit,
openmotion, OpenMontage, popost, reelmimic, MotionClone,
capsule-cinema, BlendClone, video-remake-kit, VoiceStudio,
HyperFrames, video-shotcraft, with stars, license and role.
AGPL/unclear-license tools run externally; their code is never copied
into this MIT repository. Nothing auto-installs.

## Agents, subagents, workflows, loop

- Agents: orchestrator, reference-analyst, reelforge-editor,
  voice-clone, cinema-director, reelforge-qa.
- Commands: 15 slash commands incl. `/onboard`, `/reference`, `/remake`.
- Skills: 6 (video-editing, cinema-films, caption-qa, distribution,
  reference-superiority, voice-cloning).
- Dynamic workflow: orchestrator fans out analysis/edit/voice/cinema
  in parallel where independent, then the QA loop (render -> approval
  sheet, safe zones, caption sync, loudness, reference-match -> fix ->
  re-render) until pass or user stop. Hook reminds QA after renders.
- MCP: 8 tools for Claude Code and Codex alike.
