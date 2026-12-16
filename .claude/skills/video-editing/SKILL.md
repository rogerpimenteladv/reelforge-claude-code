---
name: video-editing
description: Edit a talking-head video 100% through code with ReelForge — probe, remove pauses from word timings, generate word-highlighted captions, render vertical/horizontal presets with FFmpeg, and verify the output. Use whenever the user asks to edit, cut, caption or render a video in this repository.
---

# Video editing with ReelForge

## Workflow

1. **Doctor + probe.** `reelforge doctor`, then
   `reelforge probe <source>`. Report duration, resolution, audio.
2. **Transcribe.** Extract audio first:
   `reelforge extract-audio input/source.mp4 work/audio.wav`.
   Transcribe with a word-timestamp engine (faster-whisper recommended)
   into `work/transcript.json`. Read the transcript before using it;
   recognizers invent words over silence — drop anything not spoken.
3. **Plan the cut.** `reelforge plan work/transcript.json --source
   input/source.mp4 -o work/edl.json`. Show the user how many seconds
   of pauses will be removed. Tune `--max-gap` (0.45s default) and
   `--padding` (0.08s) to the speaker's rhythm.
4. **Captions on the edited timeline.**
   `reelforge captions work/transcript.json --edl work/edl.json
   --preset reels --style cinematic-gold -o work/captions.ass`.
5. **Preview before rendering.** Extract frames at the title, a caption
   moment and the climax; confirm faces are uncovered and captions sit
   above the bottom safe zone.
6. **Render.** `reelforge render input/source.mp4 output/final.mp4
   --preset reels --edl work/edl.json --captions work/captions.ass
   --progress-bar`.
7. **Verify.** `reelforge probe output/final.mp4`; report duration,
   resolution, size. Offer a `--dry-run` command if asked how it works.

## Guardrails

- Never cut inside a word; never cover eyes or mouth with text.
- No music baked in unless the user asks — platform music is chosen in
  the app for licensing and trend reasons.
- No uploading or posting without explicit approval in this session.
- No promises about views, virality or followers.
