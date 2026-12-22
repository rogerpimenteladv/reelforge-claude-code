---
description: Generate word-highlighted captions from the transcript, remapped after cuts
allowed-tools: Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[style: cinematic-gold|clean-white|bold-yellow|neon-cyan|minimal-mono|karaoke-box]'
---

Generate captions with ReelForge from `work/transcript.json`. If
`work/edl.json` exists, remap the captions onto the edited timeline —
never ship source-timeline captions after a cut. Style: $ARGUMENTS
(default: cinematic-gold). Show me the first caption cards and confirm
they stay above the bottom safe zone before I approve a render.

Scope note: `allowed-tools` pre-approves NO `reelforge`
subcommand here — nenhum subcomando pré-aprovado; only the
`Read`/`Edit` globs above (any file under the listed trees) are
pre-approved, and every `reelforge …` run still prompts as the
user's consent gate. Anything not listed still prompts
for the user's consent — including the mutating subcommands
`render`, `broll`, `3d`, `approval`, `transcribe`,
`extract-audio` and `preview`, which are deliberately NOT
pre-approved here: their permission prompt is the user's
consent gate for writing/rendering, never work around it.
