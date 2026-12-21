---
description: Plan and composite B-roll with license manifest
allowed-tools: Bash(reelforge broll --help), PowerShell(reelforge broll --help), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[details]'
---

Plan and composite B-roll with license manifest. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge broll --help` first if unsure of flags).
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
for the user's consent — including the mutating subcommands
`render`, `broll`, `3d`, `approval`, `transcribe`,
`extract-audio` and `preview`, which are deliberately NOT
pre-approved here: their permission prompt is the user's
consent gate for writing/rendering, never work around it.
