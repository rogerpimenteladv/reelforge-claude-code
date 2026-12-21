---
description: Apply one of the 24 one-command ReelForge editing styles
allowed-tools: Bash(reelforge styles:*), PowerShell(reelforge styles:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(output/**)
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
