---
description: First-run onboarding: offer the 3 ReelForge modes and companion ecosystem
allowed-tools: Bash(reelforge:*), Bash(git clone:*), Bash(pip install:*), Read, Write
argument-hint: [mode/details]
---

First-run onboarding: offer the 3 ReelForge modes and companion ecosystem. Details: $ARGUMENTS

Run `reelforge ecosystem onboard --mode <1|2|3>` and follow the plan:
ask ONLY for the inputs of the chosen mode, offer companion repos from
`reelforge ecosystem catalog` and install only with explicit consent
(check licenses; AGPL tools stay external). Then execute the full
workflow with subagents (orchestrator, reference-analyst, reelforge-editor,
voice-clone, cinema-director, reelforge-qa) and the QA loop until pass.
