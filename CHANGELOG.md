# Changelog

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
