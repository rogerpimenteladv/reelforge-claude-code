---
description: Edit the video in input/ end to end (probe, pause cuts, captions, render, verify)
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**)
argument-hint: '[preset: reels|tiktok|shorts|youtube|square|portrait] [style notes]'
---

Edit my video 100% through code using ReelForge.

Preset and notes: $ARGUMENTS (default preset: reels)

Follow the reelforge-claude-code:video-editing skill exactly (short
name only inside a repo clone). Propagate the chosen preset to
EVERY step that takes one — captions AND render use
`--preset <chosen>` (never silently fall back to reels), and check
safe zones for that preset: doctor, probe, extract audio,
transcribe with word timings, plan the pause cuts and show me the EDL
summary before rendering, generate captions remapped onto the edited
timeline, preview frames to confirm my face is never covered, render,
then probe the output and report duration, resolution and file size.

Do not upload or post anything. Do not promise views or virality.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.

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
