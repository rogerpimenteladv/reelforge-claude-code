---
description: Cover, SEO pack, caption and hashtags for distribution
allowed-tools: Bash(reelforge cover:*), PowerShell(reelforge cover:*), Bash(reelforge export:*), PowerShell(reelforge export:*), Bash(reelforge seo:*), PowerShell(reelforge seo:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[details]'
---

Cover, SEO pack, caption and hashtags for distribution. Details: $ARGUMENTS

Use the real ReelForge CLI subcommands: `reelforge cover`, `reelforge seo`
and `reelforge export` (check `--help` on each if unsure of flags).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
