---
description: Mix music with ducking and synthesized SFX under the voice
allowed-tools: Bash(reelforge mix --help), PowerShell(reelforge mix --help), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[details]'
---

Mix music with ducking and synthesized SFX under the voice. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge mix --help` first if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.

Scope note: `allowed-tools` pre-approves only the exact
`reelforge … --help`/listed command above, as an exact match with
no wildcard — match exato, sem curinga: no extra arguments or
paths are pre-approved. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
