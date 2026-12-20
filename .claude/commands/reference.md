---
description: 'Mode 1/2: surpass reference video(s) shot by shot'
allowed-tools: Bash(reelforge ecosystem catalog:*), PowerShell(reelforge ecosystem catalog:*), Bash(reelforge ecosystem onboard:*), PowerShell(reelforge ecosystem onboard:*), Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge 3d:*), PowerShell(reelforge 3d:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Bash(reelforge cinema:*), PowerShell(reelforge cinema:*), Bash(reelforge tracking:*), PowerShell(reelforge tracking:*), Bash(reelforge retakes:*), PowerShell(reelforge retakes:*), Bash(reelforge mix:*), PowerShell(reelforge mix:*), Bash(reelforge styles:*), PowerShell(reelforge styles:*), Bash(reelforge cover:*), PowerShell(reelforge cover:*), Bash(reelforge seo:*), PowerShell(reelforge seo:*), Bash(reelforge export:*), PowerShell(reelforge export:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**), Bash(reelforge title:*), PowerShell(reelforge title:*)
argument-hint: '[mode/details]'
---

Mode 1/2: surpass reference video(s) shot by shot. Details: $ARGUMENTS

Ask first: mode 1 (reference + narration + voice clone) or mode 2
(edit raw video surpassing the reference)? Then run
`reelforge ecosystem onboard --mode <1|2>` for the chosen mode and
follow the plan: ask ONLY for the inputs of that mode, offer companion repos from
`reelforge ecosystem catalog` and install only with explicit consent
(check licenses; AGPL tools stay external). Then execute the full
workflow with subagents (reelforge-claude-code:orchestrator, reelforge-claude-code:reference-analyst, reelforge-claude-code:reelforge-editor,
reelforge-claude-code:voice-clone, reelforge-claude-code:cinema-director, reelforge-claude-code:reelforge-qa; short names only inside a repo clone) and the QA loop until pass.

Cloning or pip-installing a companion is deliberately not pre-approved
in `allowed-tools`: the permission prompt is the user's consent for
that specific install — never work around it.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
