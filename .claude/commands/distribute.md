---
description: Cover, SEO pack, caption and hashtags for distribution
allowed-tools: Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[details]'
---

Cover, SEO pack, caption and hashtags for distribution. Details: $ARGUMENTS

Use the real ReelForge CLI subcommands: `reelforge cover`, `reelforge seo`
and `reelforge export` (check `--help` on each if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.

Scope note: `allowed-tools` pre-approves NO `reelforge`
subcommand here — nenhum subcomando pré-aprovado; only the
`Read`/`Edit` globs above (any file under the listed trees) are
pre-approved, and every `reelforge …` run still prompts as the
user's consent gate. Anything not listed still prompts
for the user's consent.
