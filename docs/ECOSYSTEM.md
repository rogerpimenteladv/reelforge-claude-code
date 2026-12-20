# Ecosystem, 3 modes, agents, workflows, loop engineering

ReelForge runs inside **Claude Code Desktop and Codex Desktop, Windows
and Mac**. Claude Code loads the plugin (15 slash commands (namespaced as `/reelforge-claude-code:<name>` when installed as a plugin), 6 skills,
6 agents, QA hook, MCP); Codex loads `AGENTS.md` (3 modes and rules)
+ the MCP server (via `.codex/config.toml` in this clone, or a
global MCP registration in your own project) — it does not load the
Claude Code plugin components. In your own project instead of the
clone, install the engine first — `pip install reelforge-claude-code` (unpinned on purpose on this Codex/engine-only route: no plugin version to match, so no version skew)
or the one-command installer — before registering the MCP server:
the MCP registration and `reelforge doctor` both need the
`reelforge` binary, which copying these files does not provide. Then register the MCP server globally with
`codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH; find it with `where.exe reelforge` on Windows or `command -v reelforge` on Mac — if neither prints a path, the script folder is not on PATH: use the one-command installer, which persists PATH, then reopen the app) and copy **both**
`AGENTS.md` **and** `CLAUDE.md` into the project root (`AGENTS.md`
points to `CLAUDE.md` for the full editing rules; download both from https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md and https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md if you have no clone).

## Companion ecosystem (optional, consent before install)

`reelforge ecosystem catalog [--mode 1|2|3]` — rea-video, hypit,
openmotion, OpenMontage, popost, reelmimic, MotionClone,
capsule-cinema, BlendClone, video-remake-kit, VoiceStudio,
HyperFrames, video-shotcraft, with stars, license and role.
AGPL/unclear-license tools run externally; their code is never copied
into this MIT repository. Nothing auto-installs.

## First interaction — ecosystem offer, then choose a mode

Order (same as FLOW.md): install first, then offer the 13 companion
repositories above and install only what the user approves (consent),
and only then choose 1 of the 3 modes.

1. **Reference + narration** — send reference video(s), narration text,
   voice sample (consent). The agent analyzes (Claude Code subagents;
   in Codex, the same flow via `AGENTS.md`), clones, storyboards
   building to surpass each technique (measured in the QA loop, never guaranteed), renders, QA-loops.
2. **Edit with reference** — send reference(s) + raw video. Full edit
   built to surpass the references (superiority matrix measured in the QA loop, never guaranteed).
3. **Edit from scratch** — send raw video, pick among 24 styles, 52
   cinema templates, 768 scenes, kinetic/motion/B-roll/3D options.

## Agents, subagents, workflows, loop (Claude Code plugin)

- Agents (Claude Code): orchestrator, reference-analyst,
  reelforge-editor, voice-clone, cinema-director, reelforge-qa.
- Commands (Claude Code): 15 slash commands incl. `/reelforge-claude-code:onboard`,
  `/reelforge-claude-code:reference`, `/reelforge-claude-code:remake`
  (short forms only inside a repo clone).
- Skills (Claude Code): 6 (video-editing, cinema-films, caption-qa,
  distribution, reference-superiority, voice-cloning).
- Dynamic workflow: in Claude Code the orchestrator fans out
  analysis/edit/voice/cinema in parallel where independent; in Codex
  the same sequence runs via `AGENTS.md` + MCP. Then the QA loop
  (render -> approval sheet, safe zones, caption sync, loudness,
  reference-match -> fix -> re-render) until pass, max iterations
  reached, or the user stops.
  The Claude Code PostToolUse hook reminds QA after renders.
- MCP: 9 tools for Claude Code and Codex alike.
