# The complete flow — how you use ReelForge, step by step

ReelForge lives **inside Claude Code Desktop or Codex Desktop, on
Windows or Mac**. It is not a standalone Windows program.

## Step 0 — Install (once)
Clean machine first (no Git/Python 3.11+/FFmpeg yet): run the
one-command installer before the plugin and before any `git clone` —
`install.ps1` on Windows (winget) or `install.sh` on Mac (brew);
each checks/installs Git, Python 3.11+ and FFmpeg (winget on
Windows, brew on Mac; on Mac Git may already come with Apple's
Command Line Tools), pip-installs
ReelForge (trying the `[transcribe]` extra, falling back to the core
package with a warning if it cannot install), persists PATH and runs
the doctor. Reopen the app afterwards so it inherits the new PATH.
Windows: Requires winget (App Installer from the Microsoft Store, standard
on Windows 11); without it, install Git, Python 3.11+ and FFmpeg
manually first.
Mac: Homebrew (`brew`) is only needed if usable Git (via brew or Apple's Command Line Tools), Python 3.11+ or FFmpeg is
missing — on a clean Mac Python 3.11+ and FFmpeg are missing, so
in practice install
Homebrew first from https://brew.sh before running the installer.
The installer uses `brew` but does not install Homebrew itself.
Git may already come with Apple's Command Line Tools.
Already have Python 3.11+/FFmpeg? The pip route is engine-only and
does not finish the setup by itself:
`pip install reelforge-claude-code` (add `[transcribe]` for local
transcription) — mind PATH (the `reelforge` script folder may not be
on PATH; reopen the app after fixing it) and PEP 668 (on an
externally-managed Python, e.g. Homebrew/Debian, pip refuses: use
`pipx install reelforge-claude-code` + `pipx ensurepath`, a virtualenv,
or the one-command installer). That unpinned pip route is engine-only.
It is acceptable for Codex/no-plugin use, where there is no Claude Code
plugin to skew against; the Claude Code plugin branch below pins the
engine to the plugin version. Then close the branch for your app:

- **Claude Code Desktop:** `/plugin marketplace add rogerpimenteladv/reelforge-claude-code`
  then `/plugin install reelforge-claude-code@reelforge` (needs Git;
  on a clean machine the one-command installer above brings it).
  Pip alone gives only CLI + MCP — the slash commands/skills/agents/
  hook come from the plugin. If you use the pip route for the engine
  the plugin drives, pin it: `pip install reelforge-claude-code==6.4.56`
  (or `pip install "reelforge-claude-code[transcribe]==6.4.56"` for
  local transcription), so the CLI/MCP cannot skew from the plugin.
  Restart the app and run
  `/reelforge-claude-code:doctor` (plain `/doctor` is Claude Code's
  built-in).
- **Codex Desktop, route A — repo clone:** clone the repo and open
  it in Codex. `AGENTS.md` carries the 3 modes and rules and
  `.codex/config.toml` registers the MCP server, so this route needs
  **no** global MCP registration and **no** copied files. The clone
  alone does not install the engine: on a clean machine the
  one-command installer above already did; otherwise run
  `pip install reelforge-claude-code` (unpinned is fine on this
  Codex/engine-only route: no Claude Code plugin is loaded, so there
  is no CLI/plugin skew to prevent). Then reopen Codex Desktop (so
  it inherits the updated PATH) and ask it to run
  `reelforge doctor`.
- **Codex Desktop, route B — your own project (no clone):** install
  the engine (`pip install reelforge-claude-code` — unpinned is fine on
  this Codex/engine-only route: no Claude Code plugin is loaded, so
  there is no CLI/plugin skew to prevent — or the clean-machine
  installer above), register the MCP server globally with
  `codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH; find it with `where.exe reelforge` on Windows or `command -v reelforge` on Mac — if neither prints a path, the script folder is not on PATH: use the one-command installer, which persists PATH, then reopen the app), and put **both**
  `AGENTS.md` **and** `CLAUDE.md` in your project root, downloaded
  straight from GitHub (no clone required):
  https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md
  and
  https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md
  (`AGENTS.md` points to `CLAUDE.md` for the full rules; keep the
  `AGENTS.md`/`CLAUDE.md` pair together in the project root). Then reopen
  Codex Desktop and ask it
to run `reelforge doctor`.

(The 15 slash commands, 6 skills, 6 agents and QA hook are Claude
Code plugin components, not loaded by Codex on either route.)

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
   loudness, reference-match) -> fix -> re-render until pass, max
   iterations reached, or the user stops.
6. You receive the final video + caption pack (`reelforge seo` pack + remapped SRT from `reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt`). AI label reminder.

## Mode 2 — Edit with reference (you send 2 things only)
1. You send: reference video(s) + your raw video.
2. Same reference analysis + superiority matrix.
3. Raw video: probe, transcribe, cut pauses/retakes, plan punch-ins,
   captions in the chosen style, motion/B-roll built to surpass the references (measured in the QA loop, never guaranteed).
4. Render -> QA loop until pass, max iterations reached, or the
   user stops -> final video + caption pack (`reelforge seo` pack + remapped SRT from `reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt`). AI label reminder where synthetic media was used.

## Mode 3 — Edit from scratch (raw video + your choice)
1. You send the raw video; the agent lists every possibility:
   24 styles, 52 cinema templates, 768 scenes, 100 prompts,
   kinetic type, motion graphics, B-roll, 3D, tracking, voice, mix.
2. You pick; full pipeline runs; QA loop; final video + caption pack (`reelforge seo` pack + remapped SRT from `reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt`). AI label reminder where synthetic media was used.

## Under the hood, always
MCP 9 tools, loop engineering QA and every decision in Git-diffable
files, in both apps. Claude Code additionally loads the plugin:
15 slash commands, 6 skills, 6 agents, dynamic workflow fan-out
(parallel subagents per reference/layer) and the PostToolUse QA hook.
Codex loads `AGENTS.md` + MCP only and runs the same flow in chat.
