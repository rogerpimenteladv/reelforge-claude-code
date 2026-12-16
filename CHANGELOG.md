# Changelog

## 2.0.0 — 2026-12-16 (Tracking + Scene Library)

- Face tracking: detection smoothing, auto-reframe crop paths, callout
  anchors, optional local OpenCV detection (boxes only)
- Retake detection applied to the EDL (keep the clean last take)
- Music/SFX mix: sidechain ducking, studio cue placement, synthesized SFX
- Scene library: 768 original scene prompts (12x8x8) with executable
  canvas previews; 868 counted prompts/scenes with the curated bank
- Public benchmark: feature checklist vs adoption, kept separate
- Dashboard: scene gallery with search/copy + benchmark table
- 44 unit tests; tracked-crop and ducked-mix render smokes verified

## 1.0.0 — 2026-12-16 (Studio)

- Studio planner: transcript -> storyboard JSON with scene jobs, cues, QA
- Motion graphics ASS: lower-third, counter, chart, callout, progress
- Kinetic typography: impact, cascade, orbit, minimal styles
- B-roll engine: catalog + sidecar metadata, semantic matching,
  license manifest, PiP/fullscreen/split FFmpeg compositing
- Voice-clone studio: consent manifest, WAV QA, provider plans
  (XTTS, F5-TTS, OpenVoice, ElevenLabs), disclosure text
- 3D: Three.js hero scenes, Blender Cycles scripts, shot lists
- Prompt OS: 100 briefs in 17 categories + prompts-export
- Render: repeatable --overlay-ass layer stacking
- 35 unit tests; studio render smoke verified end to end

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
