---
description: Edit the video in input/ end to end (probe, pause cuts, captions, render, verify)
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge voice:*), PowerShell(reelforge voice:*), Bash(reelforge 3d:*), PowerShell(reelforge 3d:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**), Write(output/**)
argument-hint: '[preset: reels|tiktok|shorts|youtube|square|portrait] [style notes]'
---

Edit my video 100% through code using ReelForge.

Preset and notes: $ARGUMENTS (default preset: reels)

Follow the reelforge-claude-code:video-editing skill exactly (short
name only inside a repo clone). Propagate the chosen preset to
EVERY step that takes one — captions AND render use
`--preset <chosen>` (never silently fall back to reels), and check
safe zones for that preset: doctor, probe, extract audio,
transcribe with word timings, plan the pause cuts and show me the EDL
summary before rendering, generate captions remapped onto the edited
timeline, preview frames to confirm my face is never covered, render,
then probe the output and report duration, resolution and file size.

Do not upload or post anything. Do not promise views or virality.
