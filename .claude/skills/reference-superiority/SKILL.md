---
name: reference-superiority
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Read(input/**), Read(work/**), Read(output/**)
description: 'Surpass reference videos technique by technique: shot analysis, matrix of gaps, storyboard, QA loop. Use in modes 1 and 2.'
---

# Reference superiority

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter; anything else
still prompts for the user's consent.

1. Analyze each reference shot by shot (rea-video/video-remake-kit only with the user's explicit consent after checking its license; never install third-party tools silently, never copy their code).
2. Build a technique matrix: where the reference is strong, where our render must beat it (hook second 1, kinetic type, camera movement, B-roll, SFX sync, caption design).
3. Storyboard original scenes — surpass techniques, never copy footage or text.
4. Render, then QA loop: approval sheet, safe zones, caption sync, loudness, reference-match score. Fix and re-render until pass, max iterations reached, or the user stops.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
