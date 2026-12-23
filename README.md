<p align="center"><img src="https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/assets/hero.webp" alt="ReelForge for Claude Code" width="100%"></p>

# ReelForge for Claude Code

**Edit video 100% through code, from Claude Code Desktop and Codex Desktop, on Windows or Mac.**
No timeline GUI, no dragging clips: you describe the edit, the agent runs a
deterministic pipeline, and every decision lands in files you can read,
diff and version in Git.

[![CI](https://github.com/rogerpimenteladv/reelforge-claude-code/actions/workflows/ci.yml/badge.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/pyproject.toml)
[![Claude Code + Codex Desktop](https://img.shields.io/badge/Claude_Code_%2B_Codex-Desktop_Windows_%7C_Mac-D4AF37.svg)](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ECOSYSTEM.md)
[![PyPI](https://img.shields.io/pypi/v/reelforge-claude-code.svg)](https://pypi.org/project/reelforge-claude-code/)

[Leia em português](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/README.pt-BR.md) ·
**[Interactive dashboard](https://rogerpimenteladv.github.io/reelforge-claude-code/)** ·
[Studio guide](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/STUDIO.md) · [Benchmark](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/BENCHMARK.md) · [Scene library](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/SCENE-LIBRARY.md) · [Prompt bank](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/PROMPT-BANK.md) · [Comparison](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/COMPARISON.md) ·
[Brainstorm](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/BRAINSTORM.md) · [Complete flow](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/FLOW.md) · [Ecosystem](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ECOSYSTEM.md) · [Cinema](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/CINEMA.md) · [Architecture](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ARCHITECTURE.md) · [Tracking-audio](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/TRACKING-AUDIO.md) · [Voice](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/VOICE.md) · [Motion/B-roll/3D](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/MOTION-BROLL-3D.md) · [Workflows](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/WORKFLOWS.md) · [Roadmap](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ROADMAP.md) · [Windows guide](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/WINDOWS-CLAUDE-CODE-DESKTOP.md)

<p align="center"><img src="https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/assets/pipeline.svg" alt="ReelForge pipeline" width="100%"></p>

## Install

Pick your branch first:

- **Clean machine** (Git, Python 3.11+ or FFmpeg missing): run the
  one-command installer for your system below. Do not start with
  `pip install` or `git clone` — the installer brings the prerequisites.
- **Already have Python 3.11+ and FFmpeg**: use the `pip install`
  branch below (then add the Claude Code plugin, or the Codex route,
  as described after it). The plugin marketplace and the Codex clone
  route also need **Git** (they clone); without Git, run the
  one-command installer first or install Git.

### Clean machine — one-command installer

Windows (checks/installs Git, Python 3.11+ and FFmpeg via winget if missing).
Requires winget (App Installer from the Microsoft Store, standard
on Windows 11); without it, install Git, Python 3.11+ and FFmpeg
manually first:

```powershell
irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.65/install.ps1 | iex
```

Mac (checks Git — it may come with Apple's Command Line Tools — and
installs Python 3.11+ and FFmpeg via brew if missing). Homebrew (`brew`) is only needed if usable Git (via brew or Apple's Command Line Tools), Python 3.11+ or FFmpeg is
missing — on a clean Mac Python 3.11+ and FFmpeg are missing, so
in practice install
Homebrew first from https://brew.sh before running the installer.
The installer uses `brew` but does not install Homebrew itself.
Git may already come with Apple's Command Line Tools:

```bash
curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.65/install.sh | env -u BASH_ENV -u ENV bash
```

### Already have Python 3.11+ and FFmpeg — pip

```text
pip install reelforge-claude-code
reelforge doctor
```

Bare `pip install` caveats: the `reelforge` script lands in your Python
scripts folder, which may not be on PATH (then `reelforge` is "not found"
even though the install succeeded — reopen the app/terminal after fixing
PATH, or use the one-command installer above, which persists PATH). On an
externally-managed Python (PEP 668, e.g. Homebrew/Debian system Python)
pip refuses with `externally-managed-environment`: use `pipx install
reelforge-claude-code` (then `pipx ensurepath`), a virtualenv, or the
one-command installer instead of `--break-system-packages`.

## Codex Desktop (Windows or Mac)

Two routes — do not mix them. **Route A, repo clone (needs Git):** clone the repo
and open it in Codex Desktop — `AGENTS.md` carries the same 3 modes
and rules and `.codex/config.toml` registers the ReelForge MCP
server, so no global MCP registration and no file copies are needed.
The clone alone does not install the engine, though: on a clean
machine run the one-command installer above first, otherwise
`pip install reelforge-claude-code`; then reopen Codex Desktop (so it
inherits the updated PATH) and ask it to run `reelforge doctor`.
**Route B, your own project (global, no clone needed):**
`pip install reelforge-claude-code` provides the engine first (and
the MCP server, 9 tools; for local transcription,
`pip install "reelforge-claude-code[transcribe]"`), then
register the MCP server globally with
`codex mcp add reelforge -- /absolute/path/reelforge mcp` (absolute path: GUI apps may not inherit your shell PATH; find it with `where.exe reelforge` on Windows or `command -v reelforge` on Mac — if neither prints a path, the script folder is not on PATH: use the one-command installer, which persists PATH, then reopen the app) and put **both**
`AGENTS.md` **and** `CLAUDE.md` in your project root, downloaded
straight from GitHub (no clone required):
https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md
and
https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/CLAUDE.md
(`AGENTS.md` points to `CLAUDE.md` for the full editing rules), so the
3 modes and rules travel with it. Then reopen Codex Desktop and ask
it to run `reelforge doctor`. Either way there are no ReelForge slash commands in Codex:
pick the mode in chat.

## The complete flow (step by step)

Clean-machine installer first if Git/Python/FFmpeg are missing, then install inside the app -> first interaction offers the 13 companion
repos (you choose, licenses checked) -> pick 1 of 3 modes -> send only
what the mode asks -> the agent analyzes, builds to surpass (measured in the QA loop, never guaranteed), renders and QA-loops (until pass, max iterations reached, or the
user stops) ->
final video + caption pack (the `reelforge seo` pack — title,
 description, hashtags, chapters — plus the remapped SRT from
 `reelforge captions work/transcript.json --edl work/edl.json --format srt -o work/captions.srt`). Full sequence: [docs/FLOW.md](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/FLOW.md).

## First interaction: choose 1 of 3 modes

In Claude Code Desktop, start a mode with its slash command below.
In Codex Desktop there are no ReelForge slash commands: pick the mode
in chat and describe it — `AGENTS.md` carries the same 3 modes/rules
and, in this clone, `.codex/config.toml` registers the MCP server
(in your own project there is no `.codex/config.toml` — register
the MCP server globally instead, see docs/FLOW.md route B).

1. **Reference + narration** — send reference video(s), narration text
   and a voice sample (consent); the agent builds to surpass the references (Claude Code subagents; in Codex, the same flow in chat via `AGENTS.md` + MCP; superiority matrix measured in the QA loop, never guaranteed) and
   clones the voice. Claude Code: `/reelforge-claude-code:onboard 1`
2. **Edit with reference** — send reference(s) + raw video. Claude Code: `/reelforge-claude-code:remake`
3. **Edit from scratch** — raw video + style choice (24 styles, 52
   cinema templates, 768 scenes). Claude Code: `/reelforge-claude-code:edit-video`

Companion ecosystem (rea-video, hypit, openmotion, OpenMontage, popost,
reelmimic, MotionClone, capsule-cinema, BlendClone, video-remake-kit,
VoiceStudio, HyperFrames, video-shotcraft): `reelforge ecosystem
catalog` — offered at first run, installed only with your consent,
licenses checked. See [docs/ECOSYSTEM.md](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/ECOSYSTEM.md).

## Install inside Claude Code Desktop (Windows or Mac)

ReelForge lives inside Claude Code Desktop, not as a standalone Windows app.

1. **Clean machine first** (no Python 3.11+/FFmpeg/Git yet): run the
   one-command installer above (`install.ps1` on Windows, `install.sh`
   on Mac) before touching the plugin — it checks/installs Git,
   Python 3.11+ and FFmpeg, pip-installs ReelForge (trying the
   `[transcribe]` extra first and falling back to the core package
   with a warning if it cannot install, e.g. on a Python newer than
   3.12; transcription then stays unavailable until the extra is
   installed on Python 3.11–3.12), persists PATH and runs the doctor.
   Reopen Claude Code Desktop afterwards so it inherits the new PATH.
2. In Claude Code Desktop run
   `/plugin marketplace add rogerpimenteladv/reelforge-claude-code`
   then `/plugin install reelforge-claude-code@reelforge`:
   15 slash commands, 6 skills, 6 agents and a QA hook.
3. If Python/FFmpeg were already present, install the engine the
   plugin drives with `pip install reelforge-claude-code==6.4.65`
   (pinned to match the plugin; an unpinned install risks CLI/plugin
   skew; provides the `reelforge` CLI and the MCP server, 9 tools; add
   `[transcribe]` — `pip install "reelforge-claude-code[transcribe]==6.4.65"` —
   for local faster-whisper transcription). Make sure FFmpeg/FFprobe
   are on PATH (Windows: winget; Mac: brew), reopen Claude Code
   Desktop, and run `/reelforge-claude-code:doctor`
   (plain `/doctor` is Claude Code's built-in, not ReelForge). Plugin
   commands are namespaced; short forms only appear inside a repo clone.

## Cinema engine — 52 templates, 28 live demos

Product-film scenes by code — examples include: morph-blob hero, prompt-to-product, dot-matrix
reveal, dashboard flythrough, neon finance, editorial collage, color morph,
phone calm, orbit cards, data counters, split compare, logo resolve.
The 28 demos are illustrative canvas previews on the dashboard; the FFmpeg
render is an animated gradient + kinetic title per scene (easing/camera live
in the plan/player metadata, not as motion in the render).

```text
reelforge cinema templates
# 3 scenes only; without --templates this renders all 52 templates (~130s)
reelforge cinema render --title "My Product" --templates morph-blob-hero,prompt-to-product,logo-resolve -o film.mp4
```

## Why

Talking-head creators lose hours to the same mechanical work: cutting
pauses, captioning word by word, reframing for vertical, normalizing
loudness, re-exporting. ReelForge turns that work into a reviewable
pipeline an AI coding agent can operate end to end:

```text
source.mp4
  -> probe            (what do we actually have?)
  -> transcript.json  (word-level timings)
  -> edl.json         (pause cuts, never inside a word)
  -> captions.ass     (word-highlighted, remapped after cuts)
  -> final.mp4        (FFmpeg render, verified with ffprobe)
```

The edit decision list is plain JSON. If the agent proposes a cut you do
not like, you edit one number and re-render. That is the whole point:
**the timeline is code.**

## Features

- **Pause removal from word timings** — keep speech, drop silences
  longer than a threshold, keep breathing room around every cut.
- **Word-highlighted captions** — six ASS styles (`cinematic-gold`,
  `clean-white`, `bold-yellow`, `neon-cyan`, `minimal-mono`,
  `karaoke-box`) with the spoken word lit up, plus SRT
  export. Captions are remapped onto the edited timeline, so they stay
  in sync after cuts.
- **Platform presets** — Reels, TikTok and Shorts (1080×1920), YouTube
  (1920×1080), square and portrait, with cover / contain / blur
  framing.
- **Bounded renders** — every FFmpeg render runs under a timeout
  (default 6 hours; `--render-timeout SECONDS` is accepted by the
  ten commands that run FFmpeg: `extract-audio`, `render`,
  `preview`, `transcribe`, `batch`, `broll`, `tracking`, `mix`,
  `approval` and `cinema`) so a stuck FFmpeg cannot pin the CLI
  forever. It only applies to the actions that actually run FFmpeg:
  it is rejected on `broll scan|plan`, `tracking detect|plan` and
  `cinema templates|plan|player`, and combined with any `--dry-run`
  (nothing runs to time out). On `transcribe` it bounds only the
  FFmpeg audio extraction, not the Whisper inference.
- **Loudness normalization** to −14 LUFS and an optional gold progress
  bar, burned in by FFmpeg.
- **Claude Code + Codex native** — Claude Code Desktop loads the
  plugin (15 slash commands, 6 skills, 6 agents, QA hook, MCP);
  Codex Desktop loads `AGENTS.md` (same 3 modes and rules) plus the
  MCP server (via `.codex/config.toml` in this clone, or a global
  MCP registration in your own project) — the slash commands, skills,
  agents and hook are Claude Code plugin components.
- **First interaction in 3 modes** — (1) reference + narration +
  voice clone with consent, (2) edit with reference, (3) edit from
  scratch (24 styles, 52 cinema templates, 768 scenes). In Claude
  Code, `/reelforge-claude-code:onboard 1`,
  `/reelforge-claude-code:remake` and
  `/reelforge-claude-code:edit-video` (plugin commands are
  namespaced; plain `/doctor` is Claude Code's built-in); in Codex,
  pick the mode in chat (`AGENTS.md` + MCP, no ReelForge slash
  commands).
- **Companion ecosystem** — rea-video, hypit, openmotion,
  OpenMontage, popost, reelmimic, MotionClone, capsule-cinema,
  BlendClone, video-remake-kit, VoiceStudio, HyperFrames and
  video-shotcraft (`reelforge ecosystem catalog`), installed only
  with the user's consent and licenses checked.
- **Desktop setup (Windows + Mac)** — `install.ps1` (winget) on
  Windows, `install.sh` (brew) on Mac; both check/install Git, Python 3.11+ and FFmpeg (winget/brew), pip-install ReelForge (trying the `[transcribe]` extra, falling back to the core package with a warning if it cannot install), persist PATH (Windows user PATH; Mac login-shell profile: ~/.zprofile, ~/.bash_profile or fish config) and run the doctor.
- **Studio planner** — `reelforge studio` turns a transcript into a
  storyboard with per-scene jobs (hook, proof number, risk, B-roll, CTA),
  visual/SFX/music cues and a QA checklist.
- **Motion graphics + kinetic typography** — lower thirds, eased counters,
  animated charts, callouts, progress dots and four kinetic styles as
  deterministic ASS layers (`reelforge motion`, `reelforge kinetic`),
  stacked with repeatable `--overlay-ass`.
- **B-roll engine** — asset catalog with sidecar metadata, keyword/token
  phrase matching (no embeddings), license manifest and PiP/fullscreen/split compositing
  (`reelforge broll scan|plan|render`).
- **Voice-clone studio** — consent manifest, WAV sample QA, script
  segmentation and exact local/cloud provider plans (XTTS, F5-TTS,
  OpenVoice, ElevenLabs) with synthetic-media disclosure (`reelforge voice`).
- **3D scenes** — Three.js hero scenes and Blender Cycles scripts with
  HDRI-ready lighting, PBR materials and cinematic camera moves, plus a
  shot list that states photoreal requirements plainly (`reelforge 3d`).
- **Face tracking / auto-reframe** — smoothed crop paths from detection
  JSON or optional local OpenCV (the `[tracking]` extra —
  `pip install "reelforge-claude-code[tracking]"`, which adds
  opencv-python; without it, feed detection JSON from any engine),
  boxes only and no identity recognition (`reelforge tracking`).
  Callout anchors beside the face exist only as the library helper
  `reelforge.tracking.callout_anchor` — the CLI does not expose
  them.
- **Retake detection** — phrases repeated within 45s are proposed
  for removal, keeping the later take with no quality judgment
  (review first: intentional rhetorical repetition looks like a
  retake). Without `--edl` it only reports the proposals; with
  `--edl` and `-o` it writes a new cleaned EDL copy, never editing
  the original in place (`reelforge retakes`).
- **Music/SFX mix** — sidechain ducking under the voice, SFX cues from
  the studio sheet, built-in synthesized whoosh/pop/hit/tick/riser/chime
  (`reelforge mix`).
- **Prompt OS + scene library** — 100 curated briefs in 17 categories
  plus **768 original generated scene prompts** (12 categories x 8
  archetypes x 8 techniques) with executable canvas previews:
  **868 counted prompts/scenes** (`reelforge prompts list`,
  `reelforge scenes list`).
- **24 one-command styles** (`reelforge styles`, `render --style`):
  `render --style` applies the style's color grade only. The caption
  style, punch-in cadence and music/SFX density are a recipe listed by
  `reelforge styles` that you (or the agent) apply in the captions,
  plan and mix steps — they are not applied by `render --style` itself.
- **Approval sheet + self-check** (`reelforge approval`, `reelforge qa`):
  one frame per segment (midpoint) to approve before rendering; pauses,
  hook, pace, fillers and B-roll budget as pass/fail evidence, with
  caption-size and loudness targets (parameter check, not measured).
- **Timeline export** (`reelforge export`): CMX3600 EDL and FCPXML for
  Premiere Pro / DaVinci Resolve.
- **Cover + SEO pack** (`reelforge cover`, `reelforge seo`): cover
  typography ASS; hook line, keywords, exactly 5 hashtags, chapters.
- **MCP server + plugin manifest** (`reelforge mcp`, `.claude-plugin/`,
  `.mcp.json`): any agent can use the 9 MCP tools (prompts search,
  scenes search/show, styles, benchmark, cinema templates, cinema
  plan, ecosystem catalog, stats).
- **Installers** (`install.ps1`/`install.sh`): Windows winget / Mac brew Git/Python/FFmpeg + pip (with the `[transcribe]`-extra fallback above) + persistent PATH + doctor.
- **Public benchmark** — feature checklist vs. adoption kept separate
  (`reelforge benchmark`, [docs/BENCHMARK.md](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/BENCHMARK.md)).
- **Editorial analytics** — `reelforge analyze` reports WPM, pauses,
  filler words and your first-3-seconds hook before any cut.
- **Local transcription** — optional faster-whisper adapter
  (`[transcribe]` extra); by default your media never leaves the
  machine — it only goes out if you explicitly choose an optional
  cloud provider (e.g. cloud transcription or ElevenLabs voice) or
  open a generated page that loads a CDN library (Three.js scenes). ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
- **Preview with safe zones**, **title/lower-third cards**,
  **punch-in zooms**, **batch renders** and six caption styles.
- **Interactive dashboard** — pipeline map, caption simulator, command
  builder and searchable prompt bank on GitHub Pages.
- **Zero dependencies in the core** (optional extras: `[transcribe]`, `[tracking]`) — standard library only; FFmpeg does the
  heavy lifting. The FFmpeg-rendering actions (render, batch, broll render, mix render/sfx, tracking render, cinema render, extract-audio) print their exact command with `--dry-run`; other dry-run actions print JSON, a message or the plan (broll scan/plan, tracking plan/detect, cinema plan/player); preview/approval extract frames directly.

## Quick start (Windows)

Clean machine (no Git yet)? `git clone` cannot be your first step:
run the remote one-command installer first —
`irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.65/install.ps1 | iex`
— then reopen PowerShell so it sees the new PATH, and only then clone:

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
New-Item -ItemType Directory -Force input, work, output | Out-Null
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

`Setup-ReelForge.ps1 -Install` installs the CLI into this clone's
`.venv`, so it lives at `.venv\Scripts\reelforge.exe` and is **not**
on your PATH: the plugin commands and the MCP server call plain
`reelforge`. Either add this folder's `.venv\Scripts` to your user
PATH, or also run the one-command `install.ps1` above (pip `--user`
plus persistent PATH). Then reopen **Claude Code Desktop** so it
inherits the updated PATH, open this folder, drop a video in
`input\`, and ask (short form inside this clone; with the plugin
installed the namespaced form is `/reelforge-claude-code:edit-video`):

> /edit-video reels — cinematic gold captions, keep my face uncovered,
> show me the pause-cut plan before rendering.

Prefer the terminal? The same pipeline by hand:

```powershell
.venv\Scripts\reelforge.exe doctor
.venv\Scripts\reelforge.exe probe input\source.mp4
.venv\Scripts\reelforge.exe extract-audio input\source.mp4 work\audio.wav
# transcribe needs the optional [transcribe] extra first:
#   pip install "reelforge-claude-code[transcribe]"  (first run downloads the model)
.venv\Scripts\reelforge.exe transcribe work\audio.wav -o work\transcript.json
.venv\Scripts\reelforge.exe plan work\transcript.json --source input\source.mp4 -o work\edl.json
.venv\Scripts\reelforge.exe captions work\transcript.json --edl work\edl.json -o work\captions.ass
.venv\Scripts\reelforge.exe render input\source.mp4 output\final.mp4 --preset reels --edl work\edl.json --captions work\captions.ass --progress-bar
```

No footage handy? `scripts/windows/Render-Example.ps1` (Windows) or
`env -u BASH_ENV -u ENV bash scripts/macos/render-example.sh` (Mac; bash form because the snapshot-published file may lack the executable bit) synthesizes a test clip and runs
the full pipeline on the bundled example transcript.

## Quick start (Mac)

Clean machine (no Git yet)? `git clone` cannot be your first step:
run the remote one-command installer first —
`curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.65/install.sh | env -u BASH_ENV -u ENV bash`
— then reopen Terminal so it sees the new PATH, and only then clone:

```bash
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
mkdir -p input work output
./install.sh   # checks Git (may come with the Command Line Tools), brew installs Python 3.11+/FFmpeg if missing, then pip install + reelforge doctor
```

That one command already installs the package and runs the doctor —
no separate `pip install` or `reelforge doctor` step after it.

Then reopen **Claude Code Desktop** or **Codex Desktop**, open this
folder, drop a video in `input/`, and ask for the edit as above.
Inside this clone the Claude Code command takes its short form,
`/edit-video` (the namespaced `/reelforge-claude-code:edit-video`
form only exists after installing the plugin); in Codex, describe
the mode in chat.
The by-hand pipeline is identical, with the plain `reelforge` command
and forward-slash paths. (`.venv/bin/reelforge` only applies if you
created a `.venv` yourself — the Mac flow does not create one.)

```bash
reelforge doctor
reelforge probe input/source.mp4
reelforge extract-audio input/source.mp4 work/audio.wav
# transcribe needs the optional [transcribe] extra first:
#   pip install "reelforge-claude-code[transcribe]"  (first run downloads the model)
reelforge transcribe work/audio.wav -o work/transcript.json
reelforge plan work/transcript.json --source input/source.mp4 -o work/edl.json
reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass
reelforge render input/source.mp4 output/final.mp4 --preset reels --edl work/edl.json --captions work/captions.ass --progress-bar
```

## Transcription

ReelForge consumes word-timing JSON in the shapes produced by
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) and similar
tools (`segments[].words[]` with `word`/`start`/`end`), a flat `words`
list, or segment-level transcripts as a fallback. Transcription itself
stays pluggable on purpose: local Whisper for privacy, a cloud API for
speed — the edit pipeline does not care. The built-in local adapter
(`reelforge transcribe`) needs the optional extra:
`pip install "reelforge-claude-code[transcribe]"` (faster-whisper,
Python 3.11–3.12). The one-command installers try that extra first and
fall back to the core package with a warning if it cannot install —
editing/rendering still works, transcription stays unavailable until
the extra installs.

## Project layout

```text
src/reelforge/        CLI, edit planning, captions, FFmpeg graphs
.claude/              15 commands, 6 skills, 6 agents (Claude plugin)
hooks/                QA hook (Claude Code plugin)
.claude-plugin/       Plugin + marketplace manifests
.codex/               Codex Desktop MCP config (AGENTS.md rules)
scripts/windows/      PowerShell setup and example render
scripts/macos/        Mac example render (bash)
install.ps1 / .sh      Windows (winget) / Mac (brew) one-command setup
examples/             Example transcript, project file and studio plan
docs/                 Dashboard + FLOW, ECOSYSTEM, STUDIO, VOICE, architecture, roadmap and more
tests/                Unit tests (PYTHONPATH=src python3 -m unittest discover -s tests;
                      PowerShell: $env:PYTHONPATH='src'; py -m unittest discover -s tests)
```

## Honest status

ReelForge is at **v6.4.65**: 3-mode onboarding, companion ecosystem with consent, Claude Code + Codex Desktop (Windows and Mac), Claude Code plugin with 15 slash commands, 6 skills and 6 agents, MCP with 9 tools in both apps, 52 cinema templates, 24 styles, 868 counted prompts/scenes and an interactive dashboard — 1741 unit tests passing.
The full stack — probe, transcribe,
analyze, plan, captions, studio storyboard, kinetic/motion layers,
B-roll compositing, voice-clone workflow, 3D scene generation, preview,
render, verify — works and is tested (note: the
GitHub CI runs the hardened workflows
(pinned actions, least-privilege permissions) on
Windows/macOS/Ubuntu. CI also runs a
basic CLI smoke test on Windows/macOS/Ubuntu and one basic synthesized
FFmpeg render smoke test — plan, captions, render, probe — on
Windows, macOS and Ubuntu. The one-command installers are only
syntax/parse-checked in CI, never executed on a clean machine there. Broader render paths such as a tracked auto-reframe crop and a
ducked music/SFX mix were verified in manual render smokes recorded on
2026-12-16, not in CI; stacked ASS layers, B-roll PiP and cover renders
are covered by unit tests of their command construction, not by an
automated end-to-end render in CI). Voice fidelity depends on the chosen model/sample and
photoreal 3D on real assets/HDRI/GPU; the workflow, QA and render
pipeline are what ReelForge provides — QA evidence, not a guaranteed pass; voice consent is enforced by
the CLI (`voice plan` refuses without `--consent <manifest.json>`
matching the sample and scope; the manifest itself is still a record the
speaker/owner create, not a cryptographic proof). See the
[honest comparison](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/COMPARISON.md) against HyperFrames,
OpenMotion, video-shotcraft and friends: we do not claim to have
surpassed them overall — we claim the Claude Code + Codex Desktop (Windows and Mac) +
talking-head + Portuguese-first niche. Editing quality is
controllable; views and virality are not, and this project will never
promise them.

## Contributing

Issues and pull requests are welcome — see
[CONTRIBUTING.md](https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/CONTRIBUTING.md). Good first contributions: caption
styles, presets, Windows/macOS edge cases (paths with spaces and accents),
and transcription adapters.

## License

MIT © 2026 Roger Pimentel. ReelForge is an independent open-source
project and is not affiliated with or endorsed by Anthropic or OpenAI.
Claude and Claude Code are trademarks of Anthropic; Codex is a trademark
of OpenAI.
