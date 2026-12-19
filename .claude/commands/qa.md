---
description: Run ReelForge self-check QA + approval sheet before delivery
allowed-tools: Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**)
argument-hint: [details]
---

Run ReelForge self-check QA + approval sheet before delivery. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge qa --help` first if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
