---
name: distribution
allowed-tools: Bash(reelforge cover:*), PowerShell(reelforge cover:*), Bash(reelforge seo:*), PowerShell(reelforge seo:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**)
description: 'Distribution pack: cover typography, SEO keywords, caption with exactly 5 hashtags, chapters and pinned comment. Use after the final render.'
---

# Distribution

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter; anything else
still prompts for the user's consent.

1. `reelforge cover "TITLE" --subtitle "promise" -o work/cover.ass` —
   scene-in-action cover, never a serious posed portrait.
2. `reelforge seo work/transcript.json -o work/seo.json` — hook, keywords,
   exactly 5 hashtags, chapters.
3. Caption: keyword in the first line, send/save CTA to a named person.
   No comment-to-receive mechanics. Never promise reach or followers.
4. Realistic AI image/voice: remind the user to enable the platform AI
   label before posting.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
