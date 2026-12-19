# The complete flow — how you use ReelForge, step by step

ReelForge lives **inside Claude Code Desktop or Codex Desktop, on
Windows or Mac**. It is not a standalone Windows program.

## Step 0 — Install (once)
Clean machine first (no Git/Python 3.11+/FFmpeg yet): run the
one-command installer before the plugin — `install.ps1` on Windows
(winget) or `install.sh` on Mac (brew); each checks/installs Git,
Python 3.11+ and FFmpeg, pip-installs ReelForge (trying the
`[transcribe]` extra, falling back to the core package with a warning
if it cannot install), persists PATH and runs the doctor. Reopen the
app afterwards so it inherits the new PATH.
Then, Claude Code Desktop: `/plugin marketplace add rogerpimenteladv/reelforge-claude-code`
then `/plugin install reelforge-claude-code@reelforge`.
Codex Desktop: clone the repo and open it — `AGENTS.md` carries the
3 modes and rules, `.codex/config.toml` registers the MCP server
(the 15 slash commands, 6 skills, 6 agents and QA hook are Claude
Code plugin components, not loaded by Codex). In your own project
instead of the clone, register the MCP server globally with
`codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH) and copy **both**
`AGENTS.md` **and** `CLAUDE.md` into the project (`AGENTS.md` points
to `CLAUDE.md` for the full rules). Already have Git/Python/FFmpeg?
The pip route is engine-only and does not finish the setup by itself:
`pip install reelforge-claude-code` (add `[transcribe]` for local
transcription) — mind PATH (the `reelforge` script folder may not be
on PATH; reopen the app after fixing it) and PEP 668 (on an
externally-managed Python, e.g. Homebrew/Debian, pip refuses: use
`pipx install reelforge-claude-code` + `pipx ensurepath`, a virtualenv,
or the one-command installer). Then close the branch for your app:
Claude Code Desktop still needs the plugin above
(`/plugin marketplace add ...` + `/plugin install ...`) for the slash
commands/skills/agents/hook — pip alone gives only CLI + MCP — then
restart the app and run `/reelforge-claude-code:doctor` (plain
`/doctor` is Claude Code's built-in); Codex Desktop needs the global
MCP registration + copied `AGENTS.md`/`CLAUDE.md` above, then ask it
to run `reelforge doctor`.

## Step 1 — First interaction: ecosystem + mode
The orchestrator (Claude Code agent; in Codex, the same flow via
`AGENTS.md`) offers the 13 companion repositories
(rea-video, hypit, openmotion, OpenMontage, popost, reelmimic,
MotionClone, capsule-cinema, BlendClone, video-remake-kit,
VoiceStudio, HyperFrames, video-shotcraft) with stars, license and
role. You pick which to install; nothing installs without your yes.
AGPL/unclear-license tools run externally, never copied in.
Then you choose 1 of 3 modes:

## Mode 1 — Reference + narration (you send 3 things only)
1. You send: reference video(s) + narration text + voice sample.
2. Reference analysis (reference-analyst subagents in Claude Code;
   the same steps via `AGENTS.md` in Codex) shot by shot
   (hook, kinetic type, camera, B-roll, SFX, transitions) and build
   the superiority matrix: every technique to beat, original scenes
   (superiority measured in the QA loop, never guaranteed).
3. Voice clone step (voice-clone subagent in Claude Code; in Codex,
   the same steps in chat via `AGENTS.md` + MCP): consent
   manifest, sample QA, clone
   (external VoiceStudio or a provider from docs/VOICE.md: XTTS/F5/OpenVoice/ElevenLabs), word-by-word intelligibility check.
4. Edit + cinema direction (editor/cinema-director agents in Claude
   Code; in Codex, the same steps in chat via `AGENTS.md` + MCP):
   storyboard, motion graphics, kinetic
   captions, B-roll, music/SFX mix ducked under your cloned voice.
5. Render -> QA loop (approval sheet, safe zones, caption sync,
   loudness, reference-match) -> fix -> re-render until pass.
6. You receive the final video + caption pack. AI label reminder.

## Mode 2 — Edit with reference (you send 2 things only)
1. You send: reference video(s) + your raw video.
2. Same reference analysis + superiority matrix.
3. Raw video: probe, transcribe, cut pauses/retakes, plan punch-ins,
   captions in the chosen style, motion/B-roll built to surpass the references (measured in the QA loop, never guaranteed).
4. Render -> QA loop until pass -> final video + caption pack.

## Mode 3 — Edit from scratch (raw video + your choice)
1. You send the raw video; the agent lists every possibility:
   24 styles, 52 cinema templates, 768 scenes, 100 prompts,
   kinetic type, motion graphics, B-roll, 3D, tracking, voice, mix.
2. You pick; full pipeline runs; QA loop; final video + caption pack.

## Under the hood, always
MCP 9 tools, loop engineering QA and every decision in Git-diffable
files, in both apps. Claude Code additionally loads the plugin:
15 slash commands, 6 skills, 6 agents, dynamic workflow fan-out
(parallel subagents per reference/layer) and the PostToolUse QA hook.
Codex loads `AGENTS.md` + MCP only and runs the same flow in chat.
