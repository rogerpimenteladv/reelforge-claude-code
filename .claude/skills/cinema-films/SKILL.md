---
name: cinema-films
allowed-tools: Bash(reelforge cinema templates), PowerShell(reelforge cinema templates), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**)
description: Create cinematic product films with the 52 original ReelForge cinema templates. Use for product launches, app promos, kinetic manifestos, dashboards, logo resolves and any scene-first motion film.
---

# Cinema films with ReelForge

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter; anything else
still prompts for the user's consent.

1. `reelforge cinema templates` — 52 original templates (morph-blob-hero,
   prompt-to-product, kinetic-manifesto, chat-to-calendar, clock-spiral,
   fear-greed, file-rain, mono-collage-story, ...).
2. Pick 3-6 templates that tell one story: hook scene, proof scene,
   product scene, logo-resolve. One idea per scene.
3. `reelforge cinema plan --templates a,b,c --title "X" -o work/cinema.json`
   — review easing, camera and palette per scene.
4. `reelforge cinema player --templates a,b,c --title "X" -o work/cinema.html` for a
   playable preview; `reelforge cinema render --templates a,b,c --title "X" -o output/cinema.mp4`
   for the MP4. Verify with `reelforge probe`.
5. Rules: original assets only, text in safe zones. Honest limits:
   per-scene easing/camera are plan metadata — the HTML player uses a
   fixed ease-out-cubic and the FFmpeg render is gradient + kinetic
   title with a 0.5s xfade between scenes (no match cut/morph). Never
   promise a transition the MP4 does not contain, and never import
   third-party footage and present it as ReelForge output.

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
