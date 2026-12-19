---
allowed-tools: Bash(reelforge doctor:*), Bash(reelforge probe:*), Bash(reelforge extract-audio:*), Bash(reelforge transcribe:*), Bash(reelforge plan:*), Bash(reelforge captions:*), Bash(reelforge preview:*), Bash(reelforge render:*), Bash(reelforge studio:*), Bash(reelforge kinetic:*), Bash(reelforge motion:*), Bash(reelforge broll:*), Bash(reelforge voice:*), Bash(reelforge 3d:*), Bash(reelforge qa:*), Bash(reelforge approval:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**), Write(output/**)
description: Full studio edit — storyboard, kinetic type, motion, B-roll, voice/3D plan
argument-hint: [video/style details]
---

Run the ReelForge Studio workflow on the video in `input/`. Details: $ARGUMENTS

1. `reelforge doctor`, `reelforge probe`, transcribe with word timings.
2. `reelforge plan work/transcript.json --punch-in -o work/edl.json` for the EDL; show cuts before rendering.
3. `reelforge studio work/transcript.json --edl work/edl.json -o work/studio.json` for the storyboard; review scene jobs with the owner.
4. Generate captions + kinetic + motion layers; stack with `--overlay-ass`.
5. `reelforge broll scan/plan/render` with the license manifest checked.
6. Voice clone only with a consent manifest
   (`reelforge voice consent --speaker "<name>" --owner "<name>"
   --purpose "<purpose>" --sample work/voice-sample.wav
   -o work/consent.json`, then `reelforge voice qa
   --sample work/voice-sample.wav`)
   and sample QA; 3D via `reelforge 3d` when the storyboard asks for it.
7. Render, probe, preview safe zones, report duration/resolution/size.
   Never promise views; label synthetic media where required.
