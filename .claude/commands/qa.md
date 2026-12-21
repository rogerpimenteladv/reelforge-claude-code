---
description: Run ReelForge self-check QA + approval sheet before delivery
allowed-tools: Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**)
argument-hint: '[details]'
---

Run ReelForge self-check QA + approval sheet before delivery. Details: $ARGUMENTS

Use the ReelForge CLI (`reelforge qa --help` first if unsure of flags).
1. `reelforge qa --edl work/edl.json -o work/qa.json` (writes a file,
   so it prompts — that prompt is the consent gate).
2. `reelforge approval --source input/source.mp4 --edl work/edl.json
   -o work/approval.html` for the approval sheet (also prompts;
   deliberately not pre-approved). Inspect both before delivery.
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
