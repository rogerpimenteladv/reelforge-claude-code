---
description: Mode 1/2: surpass reference video(s) shot by shot
allowed-tools: Bash(reelforge ecosystem catalog:*), Bash(reelforge ecosystem onboard:*), Bash(reelforge doctor:*), Bash(reelforge probe:*), Bash(reelforge extract-audio:*), Bash(reelforge transcribe:*), Bash(reelforge plan:*), Bash(reelforge captions:*), Bash(reelforge preview:*), Bash(reelforge render:*), Bash(reelforge studio:*), Bash(reelforge kinetic:*), Bash(reelforge motion:*), Bash(reelforge broll:*), Bash(reelforge voice:*), Bash(reelforge 3d:*), Bash(reelforge qa:*), Bash(reelforge approval:*), Bash(reelforge cinema:*), Bash(reelforge tracking:*), Bash(reelforge retakes:*), Bash(reelforge mix:*), Bash(reelforge styles:*), Bash(reelforge cover:*), Bash(reelforge seo:*), Bash(reelforge export:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**), Write(output/**)
argument-hint: [mode/details]
---

Mode 1/2: surpass reference video(s) shot by shot. Details: $ARGUMENTS

Ask first: mode 1 (reference + narration + voice clone) or mode 2
(edit raw video surpassing the reference)? Then run
`reelforge ecosystem onboard --mode <1|2>` for the chosen mode and
follow the plan: ask ONLY for the inputs of that mode, offer companion repos from
`reelforge ecosystem catalog` and install only with explicit consent
(check licenses; AGPL tools stay external). Then execute the full
workflow with subagents (reelforge-claude-code:orchestrator, reelforge-claude-code:reference-analyst, reelforge-claude-code:reelforge-editor,
reelforge-claude-code:voice-clone, reelforge-claude-code:cinema-director, reelforge-claude-code:reelforge-qa; short names only inside a repo clone) and the QA loop until pass.

Cloning or pip-installing a companion is deliberately not pre-approved
in `allowed-tools`: the permission prompt is the user's consent for
that specific install — never work around it.
