# Motion graphics, kinetic typography, B-roll and 3D

## Motion + kinetic (ASS/libass, burned by FFmpeg)

Vector drawing, clipping, movement, rotation, scale pops and fades —
the ASS layer is deterministic on Windows, Mac and Linux with zero
 extra installs; burned rendering depends on locally available fonts
 (libass metrics/line breaks change without the same font).

- `motion lower-third` — sliding name/role plate, safe-zone aware.
- `motion counter` — eased count-up for money/percent/days (`--decimals 0-4`, e.g. `--value 89.90 --decimals 2` keeps centavos).
- `motion chart` — animated bars with clip reveals.
- `motion callout` — pulsing rings pointing at a detail (`--x`/`--y` 0-1 anchor, defaults 0.72/0.34).
- `motion progress` — segmented progress dots.
- `kinetic` — word-by-word type in `impact`, `cascade`, `orbit`,
  `minimal`; emphasis words and numbers go gold and larger.

Stack layers with repeatable `--overlay-ass` on `reelforge render`.

## B-roll (JSON plan, license manifest, FFmpeg composite)

Prerequisite: `assets/broll/` does not ship with the repo — create it
first (`mkdir -p assets/broll` on Mac/Linux, or
`New-Item -ItemType Directory -Force assets/broll` in PowerShell).
Then drop media in `assets/broll/`; add `<file>.json` sidecars with
`title`, `tags`, `license`, `source`, `credit`. Then:

```text
reelforge broll scan --folder assets/broll -o work/catalog.json
reelforge broll plan --catalog work/catalog.json --transcript work/transcript.json --edl work/edl.json -o work/broll.json
reelforge broll render --base work/base.mp4 --plan work/broll.json -o output/final.mp4
```

Modes: `pip` (gold-bordered inset, face stays anchor), `fullscreen`,
`split`. Unmatched slots come back with a `search_query` for stock/AI
generation. Unknown licenses are flagged — verify before publishing.

## 3D (two honest tiers)

- `3d three` — Three.js hero scene (loads Three.js from CDN; needs network on first open): gold particles,
  orbiting camera, pedestal, ACES tone mapping. Stylized, instant.
- `3d blender` — Blender Python with Cycles, HDRI-ready world lighting,
  PBR gold/dark materials, keyframed hero + cinematic camera. This is
  the photoreal-capable tier.
- `3d shotlist` — shots, lenses, moves and the realism requirements.

Photoreal truth: primitives stay stylized. Ultrarrealistic output needs
a real model (GLTF/FBX), 2K+ PBR textures, an HDRI, 256+ Cycles samples
with denoising and GPU time. ReelForge generates the scene, lighting,
camera and render pipeline — assets and compute decide the ceiling.
