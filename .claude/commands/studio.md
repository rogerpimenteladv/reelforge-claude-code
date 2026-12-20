---
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge 3d:*), PowerShell(reelforge 3d:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**), Edit(output/**), Bash(reelforge title:*), PowerShell(reelforge title:*)
description: Full studio edit — storyboard, kinetic type, motion, B-roll, voice/3D plan
argument-hint: '[video/style details]'
---

Run the ReelForge Studio workflow on the video in `input/`. Details: $ARGUMENTS

1. `reelforge doctor`, `reelforge probe`, transcribe with word timings.
2. `reelforge plan work/transcript.json --punch-in -o work/edl.json` for the EDL; show cuts before rendering.
3. `reelforge studio work/transcript.json --edl work/edl.json -o work/studio.json` for the storyboard; review scene jobs with the owner.
4. Generate captions + kinetic + motion layers; stack with `--overlay-ass`.
5. `reelforge broll scan/plan/render` with the license manifest checked.
6. Voice clone only with a consent manifest
   (`reelforge voice consent --speaker "<name>" --owner "<name>"
   --purpose "<purpose>" --sample work/voice-sample.wav
   -o work/consent.json`, then `reelforge voice qa
   --sample work/voice-sample.wav`)
   and sample QA (voice consent is deliberately not pre-approved: the
   permission prompt is the user's consent gate, not an error); 3D via
   `reelforge 3d` when the storyboard asks for it.
7. Render, probe, preview safe zones, report duration/resolution/size.
   Never promise views; label synthetic media where required.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
