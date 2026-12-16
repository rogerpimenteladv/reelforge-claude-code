# Architecture

ReelForge is deliberately small: a dependency-free Python package that
turns word timings into an edit, and FFmpeg that turns the edit into a
video. An AI agent (Claude Code Desktop) is the operator; files are the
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
  grouping, ASS/SRT rendering. No I/O beyond JSON, fully unit-tested.
- `reelforge.ffmpeg_tools` — ffprobe inspection and filter-graph
  construction (trim/concat, framing, subtitles, progress bar,
  loudnorm). Commands are argument lists, printable with `--dry-run`.
- `reelforge.cli` — the `reelforge` command: `doctor`, `init`,
  `probe`, `extract-audio`, `plan`, `captions`, `render`.

## Design decisions

1. **The EDL is the product.** Cuts are JSON numbers a human or agent
   can review, diff and adjust before any render burns CPU.
2. **Captions live on the edited timeline.** Word timings are remapped
   through the EDL; source-timeline captions after a cut are treated as
   a bug.
3. **Transcription is pluggable.** ReelForge consumes word-timing JSON
   (faster-whisper shape and friends) instead of bundling a model, so
   privacy and speed choices stay with the user.
4. **No hidden state.** No database, no GUI project file, no cloud.
   A project folder plus Git history is the whole story.
5. **Honest surface.** Flags that exist work; planned features live in
   the roadmap, not the README.
