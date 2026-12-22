---
description: Run ReelForge self-check QA + approval sheet before delivery
allowed-tools: Read(input/**), Read(work/**), Read(output/**)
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
