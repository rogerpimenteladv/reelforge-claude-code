---
description: Create a cinematic product film from the 52 ReelForge cinema templates
allowed-tools: Bash(reelforge cinema --help), PowerShell(reelforge cinema --help), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[details]'
---

Create a cinematic product film from the 52 ReelForge cinema templates. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge cinema --help` first if unsure of flags).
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
