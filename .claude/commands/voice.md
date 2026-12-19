---
description: Voice-clone workflow with consent, QA and provider plan
allowed-tools: Bash(reelforge voice:*), PowerShell(reelforge voice:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**)
argument-hint: [details]
---

Voice-clone workflow with consent, QA and provider plan. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge voice --help` first if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
