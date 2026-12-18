# Dynamic workflows, subagents, loop engineering, connectors

## Dynamic workflow (all 3 modes)
Orchestrator fans out independent subagents in parallel —
reference-analyst (per reference), voice-clone (mode 1), editor
(probe/transcribe/plan), cinema-director (templates) — then joins,
renders, and enters the QA loop. Fan-out width = references + layers;
no subagent installs anything: ecosystem installs are consent-gated
by the orchestrator with the user.

## Loop engineering
Render -> approval sheet (frame per cut) -> checks: safe zones,
caption sync, loudness -14 LUFS, hook in second 1, reference-match
matrix -> fix list -> re-render. Loop until QA passes, max iterations
set by user, every iteration diffed in Git. PostToolUse hook reminds
QA after any render command.

## Connectors / MCP / plugins
- MCP server: 9 tools (`reelforge mcp`), Claude Code via `.mcp.json`,
  Codex via `.codex/config.toml`.
- Plugin: marketplace.json + plugin.json, 15 commands, 6 skills,
  6 agents, QA hook. Install inside Claude Code Desktop (Windows/Mac)
  or open in Codex Desktop (AGENTS.md).
- Companion connectors: ecosystem catalog (13 repos) offered at first
  run; AGPL/unclear-license tools external only.
