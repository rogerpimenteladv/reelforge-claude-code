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
| Captions | `reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass` | word-highlighted ASS/SRT, remapped onto the edited timeline |
| Kinetic typography | `reelforge kinetic work/transcript.json --edl work/edl.json --style impact -o work/kinetic.ass` | impact/cascade/orbit/minimal ASS |
| Motion graphics | `reelforge motion lower-third\|counter\|chart\|callout\|progress ...` | animated ASS layers |
| B-roll | `reelforge broll scan\|plan\|render` | catalog, license-manifested plan, PiP/fullscreen/split composite |
| Voice clone | `reelforge voice consent\|qa\|plan\|providers` | consent manifest, sample QA, provider commands/payloads |
| 3D | `reelforge 3d three\|blender\|shotlist` | Three.js scene, Blender Cycles script, shot list |
| Prompt OS | `reelforge prompts list\|show\|search`, `reelforge prompts-export` | 100 briefs in 17 categories |
| Cinema | `reelforge cinema templates\|plan\|player\|render` | 52 product-film templates; easing/camera live in the plan/player metadata — the FFmpeg render is an animated gradient + kinetic title per scene |
| Tracking + retakes | `reelforge tracking detect\|plan\|render`, `reelforge retakes` | auto-reframe crop path; repeated takes proposed for removal — applied to a new cleaned EDL copy only with `--edl` and `-o`, never editing the original in place |
| Music/SFX mix | `reelforge mix render\|sfx` | sidechain ducking, synthesized SFX, -14 LUFS |
| Styles | `reelforge styles`, `render --style` | 24 style recipes; `render --style` applies the color grade only — caption style, punch-in cadence and music/SFX density are listed by `reelforge styles` and applied in the captions/plan/mix steps, not by `render --style` |
| QA + delivery | `reelforge approval`, `reelforge qa`, `reelforge cover`, `reelforge seo`, `reelforge export` | approval sheet, self-check, cover, SEO pack, CMX3600/FCPXML |
| Ecosystem + MCP | `reelforge ecosystem catalog`, `reelforge mcp` | 13 companion repos (consent-gated), 9 MCP tools |

## Full studio render

Prerequisites (declare/check them before running anything below):
ReelForge installed with `reelforge doctor` green (Python 3.11+ and
FFmpeg/FFprobe on PATH); the `input/`, `work/` and `output/` folders
exist (`mkdir -p input work output` on Mac, or
`New-Item -ItemType Directory -Force input, work, output` in
PowerShell); `input/source.mp4` is the source video;
`work/transcript.json` holds word-level timings for it (from
`reelforge transcribe` with the `[transcribe]` extra, or any
faster-whisper-shaped JSON); `work/edl.json` is the edit plan built
from that transcript (`reelforge plan`); and, if you run the B-roll
steps, `assets/broll/` exists and holds licensed B-roll assets — it
does not ship with the repo, so create it first
(`mkdir -p assets/broll` on Mac/Linux, or
`New-Item -ItemType Directory -Force assets/broll` in PowerShell).

Order matters: run `reelforge analyze` first so `work/analysis.json`
exists before any render (the QA step below consumes it with
`--analysis`); generate `work/captions.ass` before any render that
burns it in; and produce the approval sheet — and get it approved —
before the first render, not after.

Note: `reelforge qa` validates the plan (EDL + analysis + studio
JSON), not the MP4. Verify the rendered MP4 itself with
`reelforge probe` plus preview frames (`reelforge preview`, safe
zones, captions at start/middle/end, face uncovered).

```text
reelforge analyze work/transcript.json -o work/analysis.json
reelforge studio work/transcript.json --edl work/edl.json -o work/studio.json
# Choose ONE text layer per trecho — captions for ordinary speech OR
# kinetic typography for the hook/emphasis phrase,
# never both competing in the same trecho:
reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass
# OR, for a kinetic trecho instead of captions:
reelforge kinetic work/transcript.json --edl work/edl.json -o work/kinetic.ass
# Job-specific layers only on the phrase that has that job:
# lower-third only for the introduction/identification phrase;
# counter only for the phrase that speaks the number/proof.
reelforge motion lower-third "Seu Nome" --subtitle "Sua área" --start <tempo-da-frase-de-apresentação> --duration 4 -o work/lower.ass
reelforge motion counter "risco no contrato" --value 50000 --prefix "R$ " --start <tempo-da-frase-do-número> --duration 4 -o work/counter.ass
# --folder scans inline (equivalent to broll scan + plan --catalog work/catalog.json)
reelforge broll plan --folder assets/broll --transcript work/transcript.json --edl work/edl.json -o work/broll.json
reelforge approval --source input/source.mp4 --edl work/edl.json -o work/approval.html
# STOP: review approval.html (one midpoint source frame per segment —
# cuts/framing only; no safe-zone overlay and no burned captions there)
# and get approval before rendering; check safe zones / face-uncovered
# via reelforge preview on the rendered MP4 below.
reelforge render input/source.mp4 work/base.mp4 --preset reels --edl work/edl.json --captions work/captions.ass --progress-bar
# For a kinetic trecho, use --overlay-ass work/kinetic.ass INSTEAD OF
# --captions work/captions.ass for that trecho. Add
# --overlay-ass work/lower.ass or --overlay-ass work/counter.ass only
# when that layer's timing is limited to its introduction/number phrase;
# do not stack captions + kinetic + lower-third + counter as a default.
reelforge broll render --base work/base.mp4 --plan work/broll.json -o output/final.mp4
reelforge qa --edl work/edl.json --analysis work/analysis.json --studio work/studio.json -o work/qa.json
# qa validates the plan, not the MP4 — check the MP4 with probe + preview:
reelforge probe output/final.mp4
# 1,5,9 are examples only — ajuste aos tempos do seu vídeo
# (start/middle/end of your actual video):
reelforge preview output/final.mp4 --times 1,5,9 --out-dir work/preview
```

## Design rules the checklist encodes — the agent must verify each one

- Hook first: scene 1 is kinetic impact, readable with sound off.
- One visual job per phrase — motion, B-roll and kinetic never compete.
- Numbers on screen must match spoken numbers (counter/proof jobs).
- Face is the anchor: B-roll defaults to PiP, captions stay out of safe zones.
- Licenses and synthetic-media labels are part of the plan, not an afterthought.

See [VOICE.md](VOICE.md) and [MOTION-BROLL-3D.md](MOTION-BROLL-3D.md).
