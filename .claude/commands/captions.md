---
description: Generate word-highlighted captions from the transcript, remapped after cuts
allowed-tools: Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**)
argument-hint: '[style: cinematic-gold|clean-white|bold-yellow|neon-cyan|minimal-mono|karaoke-box]'
---

Generate captions with ReelForge from `work/transcript.json`. If
`work/edl.json` exists, remap the captions onto the edited timeline —
never ship source-timeline captions after a cut. Style: $ARGUMENTS
(default: cinematic-gold). Show me the first caption cards and confirm
they stay above the bottom safe zone before I approve a render.
