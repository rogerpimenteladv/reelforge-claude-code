---
name: reference-superiority
allowed-tools: Bash(reelforge ecosystem catalog:*), PowerShell(reelforge ecosystem catalog:*), Bash(reelforge ecosystem onboard:*), PowerShell(reelforge ecosystem onboard:*), Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge 3d:*), PowerShell(reelforge 3d:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Bash(reelforge cinema:*), PowerShell(reelforge cinema:*), Bash(reelforge tracking:*), PowerShell(reelforge tracking:*), Bash(reelforge retakes:*), PowerShell(reelforge retakes:*), Bash(reelforge mix:*), PowerShell(reelforge mix:*), Bash(reelforge styles:*), PowerShell(reelforge styles:*), Bash(reelforge cover:*), PowerShell(reelforge cover:*), Bash(reelforge seo:*), PowerShell(reelforge seo:*), Bash(reelforge export:*), PowerShell(reelforge export:*), Read(input/**), Read(work/**), Read(output/**)
description: 'Surpass reference videos technique by technique: shot analysis, matrix of gaps, storyboard, QA loop. Use in modes 1 and 2.'
---

# Reference superiority

1. Analyze each reference shot by shot (rea-video/video-remake-kit only with the user's explicit consent after checking its license; never install third-party tools silently, never copy their code).
2. Build a technique matrix: where the reference is strong, where our render must beat it (hook second 1, kinetic type, camera movement, B-roll, SFX sync, caption design).
3. Storyboard original scenes — surpass techniques, never copy footage or text.
4. Render, then QA loop: approval sheet, safe zones, caption sync, loudness, reference-match score. Fix and re-render until pass, max iterations reached, or the user stops.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.
