# ReelForge — instructions for Codex Desktop (Windows and Mac)

ReelForge lives inside the agent app: Claude Code Desktop and Codex
Desktop, on Windows and Mac. Read CLAUDE.md for the full editing rules;
they apply identically here. In a clone that is the `CLAUDE.md` beside
this file; if this file was copied into your own project, `CLAUDE.md`
must be copied alongside it — or read it at
https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/CLAUDE.md
(this file stays usable either way; the absolute links below work
outside the clone too).

## Ecosystem (optional companions, consent before install)

`reelforge ecosystem catalog [--mode 1|2|3]` lists companion GitHub
projects (rea-video, hypit, openmotion, OpenMontage, popost, reelmimic,
MotionClone, capsule-cinema, BlendClone, video-remake-kit, VoiceStudio,
HyperFrames, video-shotcraft) with license and role. Offer them at
first run, after installing the engine (see Operating rules); install ONLY what the user approves. AGPL/unclear-license
tools run externally; never copy their code into this MIT repo.

## First interaction: install, then ecosystem, then the 3 modes

Order (same as docs/FLOW.md): install first (engine + this file pair,
see Operating rules below), then offer the 13 companion repositories
and install only what the user approves (consent), and only then ask
the user to choose 1 of the 3 modes.

1. **Reference + narration** — user sends reference video(s), narration
   text and a voice sample to clone (consent first). Analyze references
   shot by shot, clone the voice, build a storyboard designed to surpass
   each reference technique (superiority matrix measured in the QA
   loop, never guaranteed), render, QA-loop until pass, max
   iterations reached, or the user stops.
2. **Edit with reference** — user sends reference video(s) + raw video.
   Analyze, probe/transcribe, plan cuts/captions/motion designed to surpass the
   references (measured in the QA loop, never guaranteed), render, QA-loop.
3. **Edit from scratch** — user sends raw video, picks a style
   (24 styles / 52 cinema templates / 768 scenes), full pipeline.

## Loop engineering

Every mode ends in the QA loop: render -> approval sheet + safe zones
+ caption sync + loudness + reference-match -> fix -> re-render, until
QA passes, max iterations are reached, or the user stops. Show the plan before rendering. Never
promise virality, followers or perfect cloning.


## Operating rules (also when this file is copied into your own project)

In your own project (not this clone), install the engine first — `pip install reelforge-claude-code` (unpinned on purpose on this Codex/engine-only route: no plugin version to match, so no version skew)
or the one-command installer — before registering the MCP server:
the MCP registration and `reelforge doctor` both need the
`reelforge` binary, which copying these files does not provide. Then register the MCP server globally
with `codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH; find it with `where.exe reelforge` on Windows or `command -v reelforge` on Mac — if neither prints a path, use the one-command installer, which persists PATH, then reopen the app; for Claude Code use `claude mcp add --scope user reelforge -- /absolute/path/reelforge mcp` - without `--scope user` it is local to one project, and inside a repo clone the project `.mcp.json`/`.codex/config.toml` plain-`reelforge` registration shadows the global one) and keep this file
**and `CLAUDE.md`** in the project root (or use the absolute
CLAUDE.md link at the top of this file); inside the clone, `.codex/config.toml` already
registers it. Run `reelforge doctor` first and probe before promising
anything. Show the plan before rendering; the FFmpeg-rendering
actions (render, batch, broll render, mix render/sfx, tracking render,
cinema render, extract-audio) print their exact command with
`--dry-run`; other dry-run actions print JSON, a message or the plan
(broll scan/plan, tracking plan/detect, cinema plan/player);
preview/approval extract frames directly. Media stays on the machine by default: never
upload, publish or send a video anywhere without the owner's explicit
approval, and use an optional cloud provider only when the user
explicitly chooses it. ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.

Full user sequence: https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/FLOW.md (install -> ecosystem choice -> 3 modes -> QA loop -> delivery). Dynamic workflows/loop/connectors: https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/WORKFLOWS.md . Voice: https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/VOICE.md .
