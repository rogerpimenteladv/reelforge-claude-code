---
name: caption-qa
allowed-tools: Bash(reelforge approval:*), PowerShell(reelforge approval:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Read(input/**), Read(work/**), Read(output/**)
description: 'Caption quality assurance: safe zones, remapping after cuts, contrast, reading speed and approval sheet. Use before delivering any captioned video.'
---

# Caption QA

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter (the same list the
reelforge-qa agent's scope mirrors, `doctor` included).
Anything else — caption regeneration, pip, installers — still
prompts for the user's consent.

1. Captions MUST be remapped after cuts (regeneration is NOT pre-approved
   by this skill -- it prompts for consent, and the reelforge-qa agent
   reports caption defects instead of regenerating): `reelforge captions
   work/transcript.json --edl work/edl.json`.
2. Safe zones: top ~12%, bottom ~22% on Reels/TikTok/Shorts. Never cover
   the face. Extract preview frames and look at them.
3. `reelforge approval --source input/source.mp4 --edl work/edl.json -o work/approval.html`
   (SOURCE timeline, before the final render — never the cut final)
   — frame at every cut for human approval.
4. `reelforge qa --edl work/edl.json` (add `--studio work/studio.json`
   ONLY if a studio plan exists) —
   self-check before delivery. Report pass/fail item by item.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
