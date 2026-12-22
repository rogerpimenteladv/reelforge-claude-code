---
name: distribution
allowed-tools: Read(input/**), Read(work/**), Read(output/**)
description: 'Distribution pack: cover typography, SEO keywords, caption with exactly 5 hashtags, chapters and pinned comment. Use after the final render.'
---

# Distribution

Scope note: this skill's `allowed-tools` pre-approves no
`reelforge` subcommand — only the `input/**`/`work/**`/
`output/**` reads listed in the frontmatter; every
`reelforge …` run still prompts for the user's consent.

1. `reelforge cover "TITLE" --subtitle "promise" -o work/cover.ass` —
   scene-in-action cover, never a serious posed portrait.
2. `reelforge seo work/transcript.json -o work/seo.json` — hook, keywords,
   exactly 5 hashtags, chapters.
3. Caption: keyword in the first line, send/save CTA to a named person.
   No comment-to-receive mechanics. Never promise reach or followers.
4. Realistic AI image/voice: remind the user to enable the platform AI
   label before posting.

Scope note: `allowed-tools` pre-approves NO `reelforge`
subcommand here — nenhum subcomando pré-aprovado; only the
`Read`/`Edit` globs above (any file under the listed trees) are
pre-approved, and every `reelforge …` run still prompts as the
user's consent gate. Anything not listed still prompts
for the user's consent.
