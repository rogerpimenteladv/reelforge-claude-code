---
description: 'First-run onboarding: offer the 3 ReelForge modes and companion ecosystem'
allowed-tools: Bash(reelforge ecosystem catalog:*), PowerShell(reelforge ecosystem catalog:*), Bash(reelforge ecosystem onboard:*), PowerShell(reelforge ecosystem onboard:*), Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: [mode/details]
---

First-run onboarding: offer the 3 ReelForge modes and companion ecosystem. Details: $ARGUMENTS

Run `reelforge ecosystem onboard --mode <1|2|3>` and follow the plan:
ask ONLY for the inputs of the chosen mode, offer companion repos from
`reelforge ecosystem catalog` and install only with explicit consent
(check licenses; AGPL tools stay external). Then execute the full
workflow with subagents (reelforge-claude-code:orchestrator, reelforge-claude-code:reference-analyst, reelforge-claude-code:reelforge-editor,
reelforge-claude-code:voice-clone, reelforge-claude-code:cinema-director, reelforge-claude-code:reelforge-qa; short names only inside a repo clone) and the QA loop until pass.
Cloning or pip-installing a companion is deliberately not pre-approved
in `allowed-tools`: the permission prompt is the user's consent for
that specific install — never work around it.
