---
description: Generate word-highlighted captions from the transcript, remapped after cuts
allowed-tools: Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[style: cinematic-gold|clean-white|bold-yellow|neon-cyan|minimal-mono|karaoke-box]'
---

Generate captions with ReelForge from `work/transcript.json`. If
`work/edl.json` exists, remap the captions onto the edited timeline —
never ship source-timeline captions after a cut. Style: $ARGUMENTS
(default: cinematic-gold). Show me the first caption cards and confirm
they stay above the bottom safe zone before I approve a render.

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
