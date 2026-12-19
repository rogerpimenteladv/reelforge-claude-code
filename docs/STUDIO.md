# ReelForge Studio

One transcript in, a full production plan out — then deterministic renders
for every layer. Everything is JSON/ASS/text first, so Claude Code
Desktop or Codex Desktop (Windows or Mac) can review each decision
before a single frame is rendered.

## The layers

| Layer | Command | Output |
|---|---|---|
| Storyboard + cue sheet | `reelforge studio work/transcript.json --edl work/edl.json -o work/studio.json` | scenes with job/visual/SFX/music + QA checklist |
| Pause cuts | `reelforge plan ... --punch-in` | EDL JSON |
| Captions | `reelforge captions ... --edl work/edl.json` | word-highlighted ASS/SRT |
| Kinetic typography | `reelforge kinetic work/transcript.json --edl work/edl.json --style impact -o work/kinetic.ass` | impact/cascade/orbit/minimal ASS |
| Motion graphics | `reelforge motion lower-third\|counter\|chart\|callout\|progress ...` | animated ASS layers |
| B-roll | `reelforge broll scan\|plan\|render` | catalog, license-manifested plan, PiP/fullscreen/split composite |
| Voice clone | `reelforge voice consent\|qa\|plan\|providers` | consent manifest, sample QA, provider commands/payloads |
| 3D | `reelforge 3d three\|blender\|shotlist` | Three.js scene, Blender Cycles script, shot list |
| Prompt OS | `reelforge prompts list\|show\|search`, `reelforge prompts-export` | 100 briefs in 17 categories |
| Cinema | `reelforge cinema templates\|plan\|player\|render` | 52 product-film templates, eased scenes |
| Tracking + retakes | `reelforge tracking`, `reelforge retakes` | auto-reframe crop path; repeated takes removed from the EDL |
| Music/SFX mix | `reelforge mix` | sidechain ducking, synthesized SFX, -14 LUFS |
| Styles | `reelforge styles`, `render --style` | 24 style recipes; `render --style` applies the color grade only — caption style, punch-in cadence and music/SFX density are listed by `reelforge styles` and applied in the captions/plan/mix steps, not by `render --style` |
| QA + delivery | `reelforge approval`, `reelforge qa`, `reelforge cover`, `reelforge seo`, `reelforge export` | approval sheet, self-check, cover, SEO pack, CMX3600/FCPXML |
| Ecosystem + MCP | `reelforge ecosystem catalog`, `reelforge mcp` | 13 companion repos (consent-gated), 9 MCP tools |

## Full studio render

```text
reelforge studio work/transcript.json --edl work/edl.json -o work/studio.json
reelforge kinetic work/transcript.json --edl work/edl.json -o work/kinetic.ass
reelforge motion lower-third "Seu Nome" --subtitle "Sua área" -o work/lower.ass
reelforge motion counter "risco no contrato" --value 50000 --prefix "R$ " -o work/counter.ass
reelforge render input/source.mp4 work/base.mp4 --preset reels --edl work/edl.json --captions work/captions.ass --overlay-ass work/kinetic.ass --overlay-ass work/lower.ass --overlay-ass work/counter.ass --progress-bar
reelforge broll plan --folder assets/broll --transcript work/transcript.json --edl work/edl.json -o work/broll.json
reelforge broll render --base work/base.mp4 --plan work/broll.json -o output/final.mp4
reelforge approval --source input/source.mp4 --edl work/edl.json -o work/approval.html
reelforge qa --edl work/edl.json --studio work/studio.json -o work/qa.json
reelforge probe output/final.mp4
```

## Design rules the checklist encodes — the agent must verify each one

- Hook first: scene 1 is kinetic impact, readable with sound off.
- One visual job per phrase — motion, B-roll and kinetic never compete.
- Numbers on screen must match spoken numbers (counter/proof jobs).
- Face is the anchor: B-roll defaults to PiP, captions stay out of safe zones.
- Licenses and synthetic-media labels are part of the plan, not an afterthought.

See [VOICE.md](VOICE.md) and [MOTION-BROLL-3D.md](MOTION-BROLL-3D.md).
