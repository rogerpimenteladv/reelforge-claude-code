---
name: voice-cloning
allowed-tools: Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**)
description: Clone the user's voice with consent using VoiceStudio/Qwen3-TTS class engines, QA in Portuguese, AI label. Use in mode 1.
---

# Voice cloning

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter; anything else
(voice consent included) still prompts for the user's consent.

1. Consent manifest first:
   `reelforge voice consent --speaker "<name>" --owner "<name>"
   --purpose "<purpose>" --sample work/voice-sample.wav
   -o work/consent.json`, then sample QA:
   `reelforge voice qa --sample work/voice-sample.wav`
   (both fail without those flags — never run them bare). Voice consent is
   deliberately not pre-approved: the permission prompt is the user's
   consent gate, not an error.
2. Engine: VoiceStudio (AGPL, external tool) or local TTS; install any third-party engine only with the user's explicit consent, never copy AGPL code into this MIT repo; segment narration naturally.
3. Verify intelligibility word by word; similarity is judged by the user listening.
4. Remind about the platform AI label before posting. Never clone third parties without documented authorization.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
