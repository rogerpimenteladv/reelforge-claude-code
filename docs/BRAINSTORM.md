# Brainstorm — making ReelForge the best Windows/Claude Code video editor

A living, prioritized brainstorm. Items marked ✅ shipped; the rest are
candidates, ordered by user value per unit of complexity. Nothing here
is promised until it lands with tests.

## Shipped in v0.2.0 ✅

- ✅ Prompt bank: 34 copy-paste briefs in 9 categories, in the CLI
  (`reelforge prompts`), in `docs/PROMPT-BANK.md` and in the dashboard
- ✅ `reelforge analyze`: WPM, pauses, filler words, hook audit,
  estimated edited duration — before cutting anything
- ✅ `reelforge transcribe`: local faster-whisper adapter (optional
  extra), word timestamps, 100% on-device
- ✅ `reelforge preview`: frames with platform safe-zone overlay
- ✅ `reelforge title`: wrapped title card + subtitle + lower-third
  brand ASS, burned in via `render --title-file`
- ✅ Punch-in zooms per EDL segment (`plan --punch-in`)
- ✅ Six caption styles: cinematic-gold, clean-white, bold-yellow,
  neon-cyan, minimal-mono, karaoke-box
- ✅ `reelforge batch`: whole-folder renders with verified summary
- ✅ Futuristic dashboard (GitHub Pages): pipeline map, caption-style
  simulator, command builder, prompt-bank search with copy buttons
- ✅ Honest competitor comparison (`docs/COMPARISON.md`)

## Next — high value, feasible

- **Retake detection:** repeated phrases in the transcript → propose
  keeping the last clean take of each line
- **Silence + loudness report:** integrated LUFS before/after,
  clipping detection, background-noise estimate
- **Caption QA:** reading-speed (chars/sec) warnings, line-length and
  safe-zone validation of ASS files
- **Hook variants:** generate 3 title/hook options from the transcript
  and render 3 covers for A/B choice
- **Cover/thumbnail frame picker:** sharpest, eyes-open frame scoring
  from preview extracts
- **Chapter markers** for YouTube from long pauses and topic shifts
- **SRT/VTT/ASS round-trip** and caption translation track (PT→EN)
- **Music ducking:** optional background track with sidechain ducking
  under speech, loudness-matched
- **B-roll slots in the EDL:** insert images/clips at timestamps with
  Ken Burns moves, still pure JSON
- **Project templates:** lawyer authority, sales VSL, podcast clip,
  course lesson — preset + style + prompts bundled

## Later — bigger bets

- Face-aware reframing (keep the speaker centered in 9:16 crops)
- Word-level emphasis effects: scale/color pop on power words
- HyperFrames export for motion-graphics scenes inside a ReelForge edit
- MCP server so any agent (not only Claude Code) can drive the pipeline
- Windows installer + signed releases; PyPI publication
- Community caption-style gallery with rendered previews
- Metrics diary: optional local CSV of post performance vs. edit choices

## Principles that do not change

1. The timeline is code: JSON in, MP4 out, everything diffable.
2. Local-first and private: media never leaves the machine by default.
3. Windows is a first-class platform, tested in CI.
4. Portuguese-first, English always alongside.
5. Honest docs: roadmap items are not features; no virality promises.
