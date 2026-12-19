---
description: 'First-run onboarding: offer the 3 ReelForge modes and companion ecosystem'
allowed-tools: Bash(reelforge ecosystem catalog:*), PowerShell(reelforge ecosystem catalog:*), Bash(reelforge ecosystem onboard:*), PowerShell(reelforge ecosystem onboard:*), Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: [mode/details]
---

First-run onboarding: offer the 3 ReelForge modes and companion ecosystem. Details: $ARGUMENTS

This command only plans and offers; it does not execute the edit.
Run `reelforge ecosystem onboard --mode <1|2|3>` and present the plan:
ask ONLY for the inputs of the chosen mode, offer companion repos from
`reelforge ecosystem catalog` and install only with explicit consent
(check licenses; AGPL tools stay external). Then hand off: tell the
user which command/agent runs the chosen mode next (e.g.
`/reelforge-claude-code:edit-video`, or the
reelforge-claude-code:orchestrator / reelforge-claude-code:reference-analyst /
reelforge-claude-code:reelforge-editor / reelforge-claude-code:voice-clone /
reelforge-claude-code:cinema-director / reelforge-claude-code:reelforge-qa
agents; short names only inside a repo clone) and stop there — rendering
and the QA loop belong to that handoff, not to onboarding.
Cloning or pip-installing a companion is deliberately not pre-approved
in `allowed-tools`: the permission prompt is the user's consent for
that specific install — never work around it.
