# ReelForge Studio (v1.0)

One transcript in, a full production plan out — then deterministic renders
for every layer. Everything is JSON/ASS/text first, so Claude Code Desktop
on Windows can review each decision before a single frame is rendered.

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

## Full studio render

```powershell
.venv\Scripts\reelforge.exe studio work\transcript.json --edl work\edl.json -o work\studio.json
.venv\Scripts\reelforge.exe kinetic work\transcript.json --edl work\edl.json -o work\kinetic.ass
.venv\Scripts\reelforge.exe motion lower-third "Seu Nome" --subtitle "Sua área" -o work\lower.ass
.venv\Scripts\reelforge.exe motion counter "risco no contrato" --value 50000 --prefix "R$ " -o work\counter.ass
.venv\Scripts\reelforge.exe render input\source.mp4 work\base.mp4 --preset reels --edl work\edl.json --captions work\captions.ass --overlay-ass work\kinetic.ass --overlay-ass work\lower.ass --overlay-ass work\counter.ass --progress-bar
.venv\Scripts\reelforge.exe broll plan --folder assets\broll --transcript work\transcript.json --edl work\edl.json -o work\broll.json
.venv\Scripts\reelforge.exe broll render --base work\base.mp4 --plan work\broll.json -o output\final.mp4
.venv\Scripts\reelforge.exe probe output\final.mp4
```

## Design rules the planner enforces

- Hook first: scene 1 is kinetic impact, readable with sound off.
- One visual job per phrase — motion, B-roll and kinetic never compete.
- Numbers on screen must match spoken numbers (counter/proof jobs).
- Face is the anchor: B-roll defaults to PiP, captions stay out of safe zones.
- Licenses and synthetic-media labels are part of the plan, not an afterthought.

See [VOICE.md](VOICE.md) and [MOTION-BROLL-3D.md](MOTION-BROLL-3D.md).
