---
description: Voice-clone workflow with consent, QA and provider plan
allowed-tools: Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[details]'
---

Voice-clone workflow with consent, QA and provider plan. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge voice --help` first if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers. `reelforge voice consent` is deliberately not pre-approved: the permission prompt is the user's consent gate, not an error.
