# ReelForge — instructions for Claude Code

You are working in ReelForge, a code-only video editor driven from inside
Claude Code Desktop on Windows and Mac (plugin + MCP + CLI). Read this before changing or running
anything.

## What this project is

- A zero-dependency-core Python CLI (`src/reelforge/`; optional
  `[transcribe]`/`[tracking]` extras) plus FFmpeg/FFprobe.
- Every edit decision is a file: transcript JSON → EDL JSON → ASS
  captions → FFmpeg filter graph → MP4. Nothing is hidden in a GUI.
- The user edits by describing the outcome in Claude Code Desktop;
  you run the pipeline, show the plan, render, and verify the output.

## Non-negotiable editing rules

1. Run `reelforge doctor` first. If FFmpeg is missing: point the user
   to the one-command installer at the repo root — `install.ps1` on
   Windows, `./install.sh` on Mac (brew); `scripts/windows/Setup-ReelForge.ps1`
   is only for developing inside a repo clone (it creates a local
   `.venv` and does not persist PATH, so plugin commands calling plain
   `reelforge` would not resolve from it) — but Homebrew (`brew`) is only needed if usable
   Git (via brew or Apple's Command Line Tools), Python 3.11+ or FFmpeg
   is missing; on a clean Mac Python 3.11+ and FFmpeg are missing,
   so in practice they must install Homebrew first from https://brew.sh
   (the installer uses `brew` but does not install Homebrew itself;
   Git may already come with Apple's Command Line Tools). Tell them to
   reopen Claude Code Desktop / Codex Desktop afterwards (PATH
   inheritance).
2. Probe the source (`reelforge probe`) before promising anything
   about resolution, duration or audio.
3. Never cut inside a word. Pause removal comes from word timings via
   `reelforge plan`; keep 30–200 ms of breathing room around cuts.
4. After cutting, captions MUST be remapped with
   `reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass`. Captions on the source
   timeline after a cut are a bug, not a style choice.
5. Keep captions and titles out of platform safe zones (top ~12%,
   bottom ~22% on Reels/TikTok/Shorts) and never cover the speaker's
   face. Extract preview frames and look at them before final render.
6. Prefer `--dry-run` to show the exact FFmpeg command when the user
   asks how a render works. Only the FFmpeg-rendering actions print
   that command: render, batch, broll render, mix render/sfx, tracking
   render, cinema render, extract-audio. Other dry-run actions print
   JSON, a message or the plan (broll scan/plan, tracking
   plan/detect, cinema plan/player); preview/approval extract frames
   directly. Never invent flags.
7. Verify every render with `reelforge probe` on the output and report
   duration, resolution and size. If a step fails, show the real error.
8. Never upload, publish, post or send a video anywhere without the
   owner's explicit approval in the current session. ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
9. Never promise virality, views or followers. Editing quality is
   controllable; distribution is not.
10. Media files never enter Git. `.gitignore` already excludes them;
    do not force-add recordings, renders or transcripts with personal
    data.

## Development rules

- Python 3.11+, standard library only in the core of `src/reelforge/`;
  optional extras (`[transcribe]`, `[tracking]`) stay isolated behind
  lazy imports.
- New behavior needs a test in `tests/`; run the suite with
  `PYTHONPATH=src python3 -m unittest discover -s tests` (PowerShell:
  `$env:PYTHONPATH='src'; py -m unittest discover -s tests`) —
  without `PYTHONPATH=src` the `src/` layout is not importable, and a
  bare test run without `discover` finds no tests.
- Doc paths use forward slashes (valid in PowerShell and the Mac
  terminal alike); code uses `pathlib` and must
  keep working with spaces and accents in folder names.
- Plugin `allowed-tools` honesty: only read-only subcommands are
  pre-approved in commands/skills. Every subcommand that writes a
  file (`plan`, `captions`, `title`, `studio`, `kinetic`,
  `motion`, `qa`, `retakes`, `cover`, `seo`, `export`, `render`,
  `batch`,
  `broll`, `3d`, `approval`, `transcribe`, `extract-audio`,
  `preview`, `tracking`, `mix`, `cinema plan/player/render`,
  `voice consent/plan`, `init`, `analyze -o`, `prompts-export -o`,
  `scenes export/preview -o`, `benchmark -o`) is deliberately NOT
  pre-approved — the
  `:*` wildcard cannot restrict `-o` paths, so a pre-approved
  writer could overwrite files outside the project; its
  permission prompt is the user's consent gate. The remaining
  pre-approved `Bash(reelforge …:*)` prefixes still trust the CLI
  arguments for reading (e.g. `probe <path>`), so the
  `Read(...)`/`Edit(...)` scopes in commands/skills are a
  convention, not a sandbox. Keep paths inside the project folders.
- Keep the CLI honest: a flag that exists must work; a feature that
  does not exist belongs in `docs/ROADMAP.md`, not in the README.

## Cinema, commands, skills, agents (v6)

First interaction: install first, then offer the companion ecosystem (`reelforge ecosystem catalog`, consent before install, AGPL external only), and only then offer the 3 modes (1 reference+narration+voice clone, 2 edit-with-reference, 3 from scratch). In Claude Code, the orchestrator agent owns fan-out + QA loop — the orchestrator, the other agents, the skills, the slash commands and the QA hook are Claude Code plugin components only. Codex Desktop runs the same sequence and the same rules in chat via `AGENTS.md` + the MCP server, without agents, hook, skills or slash commands.

- 52 cinema templates: `reelforge cinema templates|plan|player|render`.
  One idea per scene, easing on every movement in the plan/player
  metadata (the FFmpeg render itself is an animated gradient +
  kinetic title per scene), original assets only.
- Slash commands in `.claude/commands/` (15, namespaced `/reelforge-claude-code:<name>` as a plugin, incl. `/reelforge-claude-code:onboard`,
  `/reelforge-claude-code:reference`, `/reelforge-claude-code:remake`;
  short forms only inside a repo clone), skills in `.claude/skills/` (6:
  video-editing, cinema-films, caption-qa, distribution,
  reference-superiority, voice-cloning), agents in `.claude/agents/`
  (6: orchestrator, reference-analyst, reelforge-editor, voice-clone,
  cinema-director, reelforge-qa). MCP server: `reelforge mcp`
  (9 tools, incl. cinema and ecosystem).
- Install inside Claude Code Desktop: add this repo as a plugin
  marketplace, or `pip install reelforge-claude-code==6.4.66` (pinned to match the
  plugin; an unpinned install risks CLI/plugin skew) for the CLI/MCP
  only (mind PATH for the `reelforge` script and PEP 668
  externally-managed Pythons — pipx/virtualenv/one-command installer;
  pip alone does not install the plugin, and in Codex the global route
  also needs the MCP registered globally plus `AGENTS.md` + `CLAUDE.md`
  in the project root, downloadable without a clone from
  https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md
  and
  https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md).
  FFmpeg must be on PATH on Windows and Mac alike.


Full user sequence: https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/FLOW.md (install -> ecosystem choice -> 3 modes -> QA loop -> delivery). Dynamic workflows/loop/connectors: https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/WORKFLOWS.md
