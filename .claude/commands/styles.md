---
description: Apply one of the 24 one-command ReelForge editing styles
allowed-tools: Bash(reelforge styles:*), PowerShell(reelforge styles:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(output/**)
argument-hint: '[details]'
---

Apply one of the 24 one-command ReelForge editing styles. Details: $ARGUMENTS

List with `reelforge styles`, inspect with `reelforge styles show <id>`,
then APPLY the chosen style by rendering with it:
`reelforge render input/source.mp4 output/final.mp4 --style <id>`
(add `--edl`/`--captions` as the edit requires). Listing alone is
not applying. Note `--style` carries the grade; do not combine it
with `--grade`.
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
