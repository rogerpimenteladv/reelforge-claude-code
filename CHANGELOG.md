# Changelog

## 0.2.0 — 2026-12-16

- Prompt bank: 34 copy-paste briefs in 9 categories
  (`reelforge prompts list|show|search`, `docs/PROMPT-BANK.md`)
- `reelforge analyze` editorial analytics (WPM, pauses, fillers, hook)
- `reelforge transcribe` local faster-whisper adapter (optional extra)
- `reelforge preview` frames with platform safe-zone overlay
- `reelforge title` title/subtitle/lower-third ASS cards,
  `render --title-file`
- Punch-in zooms per EDL segment (`plan --punch-in`)
- Caption styles neon-cyan, minimal-mono and karaoke-box (six total)
- `reelforge batch` whole-folder renders
- Interactive futuristic dashboard on GitHub Pages (`docs/index.html`):
  pipeline map, caption simulator, command builder, prompt search
- Hero/pipeline SVG artwork, honest competitor comparison and a
  public brainstorm/roadmap
- 20 unit tests

## 0.1.0 — 2026-12-16

First public release.

- `reelforge doctor`, `init`, `probe`, `extract-audio`, `plan`,
  `captions` and `render` commands
- Pause removal from word timings with a reviewable JSON EDL
- Word-highlighted ASS captions (three styles) remapped onto the
  edited timeline, plus SRT export
- Reels/TikTok/Shorts/YouTube/square/portrait presets with cover,
  contain and blur-fill framing, loudness normalization and an
  optional progress bar
- Claude Code integration: `CLAUDE.md`, `video-editing` skill and
  `/edit-video`, `/captions`, `/doctor` slash commands
- Windows PowerShell setup (winget) and example render scripts
- Unit tests and CI on Windows and Ubuntu, including a real FFmpeg
  render smoke test
