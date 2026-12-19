# ReelForge Cinema — product-film motion engine

Original scene engine distilled from studying premium product films.
No third-party footage, text or assets: the techniques, reimplemented.

Scope of the render: the FFmpeg render is an animated gradient plus a
kinetic title per scene. Easing and camera moves live only in the
plan/player metadata — they art-direct the plan and the HTML player,
they are not motion in the rendered video. The dashboard's canvas
demos are illustrative previews, not FFmpeg render output.

## Templates (52)
morph-blob-hero · prompt-to-product · dot-matrix-reveal · dashboard-flythrough ·
neon-finance · editorial-collage · color-morph · phone-calm · orbit-cards ·
data-counters · split-compare · logo-resolve · kinetic-manifesto ·
chat-to-calendar · glass-orb-logo · cursor-click-cta · orbit-rings-growth ·
gallery-flythrough · type-wall · playlist-phone · timeline-cost ·
shield-3d-reveal · pixel-dissolve-intro · score-gauge · glow-kinetic-dark ·
hud-lesson · code-to-motion · form-stamp · neon-evolution · clock-spiral ·
puzzle-focus · brick-build · retro-progress · cutting-mat-flatlay ·
field-question · serif-kinetic · mono-collage-story · graph-paper-logos ·
red-platform-worth · ladder-adapt · noir-search-cta · grid-posts ·
followers-crowd · growth-card · file-rain · invoice-card · orbit-avatars ·
emoji-rain-free · fear-greed · coin-stacks · meditate-glow ·
neon-shapes-kinetic

## Commands
```text
reelforge cinema templates
reelforge cinema plan --title "Meu Produto"
reelforge cinema player --title "Meu Produto" -o cinema.html
reelforge cinema render --title "Meu Produto" --templates morph-blob-hero,prompt-to-product,logo-resolve -o filme.mp4
```

Every scene carries easing, camera move and palette in the plan JSON, so
the agent — Claude Code Desktop or Codex Desktop — can art-direct
scene by scene and re-render deterministically.
