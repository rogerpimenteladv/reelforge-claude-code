# Dynamic workflows, subagents, loop engineering, connectors

## Dynamic workflow (all 3 modes)
In Claude Code, the orchestrator agent fans out independent subagents
in parallel —
reference-analyst (per reference), voice-clone (mode 1), editor
(probe/transcribe/plan), cinema-director (templates) — then joins,
renders, and enters the QA loop. Fan-out width = references + layers;
no subagent installs anything: ecosystem installs are consent-gated
by the orchestrator with the user. In Codex Desktop there are no
ReelForge subagents: the same sequence runs in chat via `AGENTS.md`
(3 modes and rules) + the MCP server.

## Loop engineering
Render -> approval sheet (one frame per segment, midpoint) -> checks:
safe zones, caption sync, loudness target -14 LUFS (parameter
check, not measured), hook in second 1, reference-match
matrix -> fix list -> re-render. Loop until QA passes, max iterations
(set by the user) are reached, or the user stops; every iteration
diffed in Git. In Claude Code, the
PostToolUse hook reminds QA after `reelforge render|batch` and `reelforge broll|mix|tracking|cinema render` in command position (not `--dry-run`/`--help`; preview/approval/extract-audio and renders via scripts/aliases do not trigger it).

## MCP / plugins
- MCP server: 9 tools (`reelforge mcp`), Claude Code via `.mcp.json`,
  Codex via `.codex/config.toml` in this clone (global MCP
  registration in your own project).
- Plugin (Claude Code Desktop, Windows/Mac): marketplace.json +
  plugin.json, 15 commands, 6 skills, 6 agents, QA hook.
- Codex Desktop (Windows/Mac): open the repo — `AGENTS.md` (3 modes
  and rules) + MCP via `.codex/config.toml` (in your own project:
  global MCP registration, no `.codex/config.toml`); it does not load the
  Claude plugin's commands/skills/agents/hook. In your own project,
  install the engine first — `pip install reelforge-claude-code` (unpinned on purpose on this Codex/engine-only route: no plugin version to match, so no version skew)
  or the one-command installer — before registering the MCP server:
  the MCP registration and `reelforge doctor` both need the
  `reelforge` binary, which copying these files does not provide. Then register the MCP server globally with
  `codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH; find it with `where.exe reelforge` on Windows or `command -v reelforge` on Mac — if neither prints a path, the script folder is not on PATH: use the one-command installer, which persists PATH, then reopen the app) and copy **both**
  `AGENTS.md` **and** `CLAUDE.md` into the project root (`AGENTS.md`
  points to `CLAUDE.md` for the full editing rules; download both from https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md and https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md if you have no clone).
- Companion ecosystem: catalog (13 repos) offered at first
  run; AGPL/unclear-license tools external only.
