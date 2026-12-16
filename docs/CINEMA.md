# ReelForge Cinema — product-film motion engine

Original scene engine distilled from studying premium product films.
No third-party footage, text or assets: the techniques, reimplemented.

## Templates (12)
morph-blob-hero · prompt-to-product · dot-matrix-reveal · dashboard-flythrough ·
neon-finance · editorial-collage · color-morph · phone-calm · orbit-cards ·
data-counters · split-compare · logo-resolve

## Commands
```powershell
reelforge cinema templates
reelforge cinema plan --title "Meu Produto"
reelforge cinema player --title "Meu Produto" -o cinema.html
reelforge cinema render --title "Meu Produto" --templates morph-blob-hero,prompt-to-product,logo-resolve -o filme.mp4
```

Every scene carries easing, camera move and palette in the plan JSON, so
Claude Code Desktop can art-direct scene by scene and re-render deterministically.
