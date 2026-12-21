# Brainstorm — making ReelForge the best Claude Code + Codex Desktop video editor (Windows and Mac)

A living, prioritized brainstorm. Items marked ✅ shipped; the rest are
candidates, ordered by user value per unit of complexity. Nothing here
is promised until it lands with tests.

## Shipped ✅

- ✅ Retake detection, music ducking + synthesized SFX, B-roll slots
  with license manifest, face-aware reframing, MCP server (9 tools),
  PyPI publication, 52 cinema templates, 24 styles, approval sheet +
  self-check QA, timeline export, cover + SEO pack, 3-mode onboarding
  with a consent-gated companion ecosystem (v6.x)
- ✅ Prompt bank: 100 copy-paste briefs in 17 categories (34 in v0.2.0), in the CLI
  (`reelforge prompts`), in `docs/PROMPT-BANK.md` and in the dashboard
- ✅ `reelforge analyze`: WPM, pauses, filler words, hook audit,
  estimated edited duration — before cutting anything
- ✅ `reelforge transcribe`: local faster-whisper adapter (optional
  extra), word timestamps, transcription itself runs on-device (media stays local; the Whisper model downloads once on first use). ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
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
- ✅ YouTube chapter markers (basic): `reelforge seo` emits chapters,
  remappable onto the edited timeline with `--edl`

## Next — high value, feasible

(Canonical ordered list: ROADMAP.md; this file is the wider candidate pool.)

- **Silence + loudness report:** integrated LUFS before/after,
  clipping detection, background-noise estimate
- **Caption QA (CLI reading-speed check; the caption-qa skill already ships):** reading-speed (chars/sec) warnings, line-length and
  safe-zone validation of ASS files
- **Hook variants:** generate 3 title/hook options from the transcript
  and render 3 covers for A/B choice
- **Cover/thumbnail frame picker:** sharpest, eyes-open frame scoring
  from preview extracts
- **Chapter markers, improved:** topic-shift detection for YouTube
  chapters (basic chapters already ship via `reelforge seo`)
- **SRT/VTT/ASS round-trip** and caption translation track (PT→EN)
- **Project templates:** lawyer authority, sales VSL, podcast clip,
  course lesson — preset + style + prompts bundled

## Later — bigger bets

- Word-level emphasis effects: scale/color pop on power words
- HyperFrames export for motion-graphics scenes inside a ReelForge edit
- Signed Windows installer (PyPI publication already ships)
- Community caption-style gallery with rendered previews
- Metrics diary: optional local CSV of post performance vs. edit choices

## Principles that do not change

1. The timeline is code: JSON in, MP4 out, everything diffable.
2. Local-first and private: ReelForge itself never sends media off
   the machine by default. ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
3. Windows and Mac are first-class platforms. CI matrix Windows/macOS/Ubuntu with hardened workflows (pinned actions, least-privilege permissions); render smoke passes — see README honest status.
4. Portuguese-first prompt bank, dashboard and PT README; technical
   docs in English; README pair EN/PT-BR.
5. Honest docs: roadmap items are not features; no virality promises.
