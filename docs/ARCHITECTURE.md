# Architecture

ReelForge is deliberately small: a zero-dependency-core Python package
(optional `[transcribe]`/`[tracking]` extras) that
turns word timings into an edit, and FFmpeg that turns the edit into a
video. An AI agent (Claude Code Desktop or Codex Desktop, Windows or
Mac) is the operator; files are the
interface.

## Pipeline

```text
            probe                plan                 captions
source ─────────────► metadata ───────┐
  │                                   ▼
  ├─ extract-audio ─► transcript ─► edl.json ─► captions.ass ─┐
  │                (word timings)     │                       ▼
  └───────────────────────────────────┴────────────► render ─► final.mp4
                                                              │
                                                         probe (verify)
```

## Modules

- `reelforge.core` — pure, deterministic logic: transcript parsing,
  pause-cut planning, EDL building, timeline remapping, caption
  grouping, ASS/SRT rendering, plus JSON loading and the atomic
  text-write helper; covered by the unit suite.
- `reelforge.ffmpeg_tools` — ffprobe inspection and filter-graph
  construction (trim/concat, framing, subtitles, progress bar,
  loudnorm). Commands are argument lists; the FFmpeg-rendering actions (render, batch, broll render, mix render/sfx, tracking render, cinema render, extract-audio) print theirs with `--dry-run`; other dry-run actions print JSON, a message or the plan (broll scan/plan, tracking plan/detect, cinema plan/player); preview/approval extract frames directly. Ten subcommands accept `--render-timeout` (default 6 hours) — extract-audio/render/preview/transcribe/batch/broll/tracking/mix/approval/cinema — so a stuck FFmpeg cannot pin the CLI forever, but only on their FFmpeg-running actions: it is rejected on `broll scan|plan`, `tracking detect|plan` and `cinema templates|plan|player`, and combined with any `--dry-run`; on `transcribe` it bounds only the FFmpeg audio extraction, not the Whisper inference.
- `reelforge.cli` — the `reelforge` command (34 subcommands):
  `doctor`, `init`, `probe`, `extract-audio`, `plan`, `captions`,
  `render`, `analyze`, `prompts`, `title`, `preview`, `transcribe`,
  `batch`, `studio`, `motion`, `kinetic`, `broll`, `voice`, `3d`,
  `prompts-export`, `tracking`, `retakes`, `mix`, `scenes`,
  `benchmark`, `styles`, `qa`, `approval`, `export`, `cover`, `seo`,
  `mcp`, `cinema`, `ecosystem`.
- Layer modules, each emitting reviewable JSON/ASS/text before any
  render: `studio` (storyboard + cue sheet), `motion`/`kinetic`
  (ASS layers), `broll` (catalog, license manifest, composite),
  `voice` (consent, sample QA, provider plans), `three_d`
  (Three.js/Blender), `tracking`/`retakes`/`audio_mix`,
  `cinema` (52 product-film templates), `styles` (24 recipes),
  `qa` (approval + self-check + timeline export), `distribute`
  (cover/SEO),
  `prompts`/`prompts_extra`/`scenes` (868 counted prompts/scenes),
  `benchmark`, `ecosystem` (13 companion repos, 3 modes) and
  `mcp_server` (9 tools over stdio).

## Design decisions

1. **The EDL is the product.** Cuts are JSON numbers a human or agent
   can review, diff and adjust before any render burns CPU.
2. **Captions live on the edited timeline.** Word timings are remapped
   through the EDL; source-timeline captions after a cut are treated as
   a bug.
3. **Transcription is pluggable.** ReelForge consumes word-timing JSON
   (faster-whisper shape and friends) instead of bundling a model, so
   privacy and speed choices stay with the user.
4. **No hidden state.** No database, no GUI project file, and
   ReelForge itself uses no cloud by default (optional cloud providers
   are the user's explicit choice). ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
   A project folder plus Git history is the whole story.
5. **Honest surface.** Flags that exist work; planned features live in
   the roadmap, not the README.
