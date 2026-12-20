# ReelForge vs. the field — an honest comparison

Checked on GitHub on 2026-12-16; star counts for HyperFrames,
video-shotcraft and OpenMotion refreshed 2026-12-18 to match the
[BENCHMARK.md](BENCHMARK.md) / ecosystem catalog snapshot (the other
counts remain the 2026-12-16 approximations). Star counts move; the point is the
shape of each project, not a trophy table. ReelForge does **not** claim
to have surpassed these projects overall (surpassing is never guaranteed) — several are years ahead in
community and motion graphics. It claims a specific niche and tries to
be the best tool *for that niche*: **Claude Code + Codex Desktop
(Windows and Mac) + talking-head video + Portuguese-first +
reviewable JSON + zero dependencies in the core (optional extras:
`[transcribe]`, `[tracking]`) + local by default.**

| Project | Stars (see snapshot note above) | What it is great at | Where ReelForge differs |
| --- | ---: | --- | --- |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 108,040 | HTML-to-video motion graphics, huge ecosystem, Studio app | ReelForge is not a motion-graphics engine; it is a deterministic talking-head pipeline (EDL JSON, word captions, pause cuts) with no Node/browser render stack |
| [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | 27,405 | Cinematic product promos with Remotion shot recipes | ReelForge edits *your recorded footage*; no Remotion license/runtime, FFmpeg only |
| [nexu-io/openmotion](https://github.com/nexu-io/openmotion) | 20,271 | Full-stack agentic motion studio, 300+ guides | ReelForge is deliberately small: stdlib Python + FFmpeg, auditable in an afternoon |
| [0xsline/OpenChatCut](https://github.com/0xsline/OpenChatCut) | ~3,600 | Conversational editor with multi-track timeline UI | ReelForge has no timeline GUI to learn; the timeline is JSON in Git |
| [nateherkai/herk-edit-kit](https://github.com/nateherkai/herk-edit-kit) | ~3,600 | 15 editing skills for Codex/Claude Code | ReelForge ships the executable pipeline under the skill, with tests and CI matrix Windows/macOS/Ubuntu; render smoke passes; badge currently red (guard tests require hardened workflows the integration cannot push) — see README honest status |
| [Vincentwei1021/video-talkcraft](https://github.com/Vincentwei1021/video-talkcraft) | ~2,900 | Voiceover explainer motion design | ReelForge targets recorded speech, captions remapped after cuts, PT-BR first |
| [haidrrrry/claude-remotion-skill](https://github.com/haidrrrry/claude-remotion-skill) | ~1,800 | Teaching Claude to drive Remotion | ReelForge needs no Remotion; Windows (winget) and Mac (brew) setup |
| [Vibha-Ramprakash/claude-video-effects](https://github.com/Vibha-Ramprakash/claude-video-effects) | ~1,600 | 56 face-tracking effects | ReelForge ships face tracking/auto-reframe, not an effects library; correctness of cuts/captions/sync comes first |
| [cartesiancs/cartcut](https://github.com/cartesiancs/cartcut) | ~850 | Agent-first editor bet | ReelForge lives inside Claude Code + Codex Desktop (Windows/Mac), with prompt bank and dashboard |
| [barefootford/buttercut](https://github.com/barefootford/buttercut) | ~640 | Editing video with Claude Code | ReelForge adds EDL review, analyze, preview safe zones, batch, bilingual docs |

## Where ReelForge is ahead today

- **Reviewability:** every cut is a number in `edl.json`; every caption
  is text; The FFmpeg-rendering actions (render, batch, broll render, mix render/sfx, tracking render, cinema render, extract-audio) print their exact command with `--dry-run`; other dry-run actions print JSON, a message or the plan (broll scan/plan, tracking plan/detect, cinema plan/player); preview/approval extract frames directly.
- **Caption sync after cuts** is a tested invariant, not a hope.
- **Desktop-first:** Claude Code + Codex, Windows/Mac setup, PATH guidance,
  CI matrix Windows/macOS/Ubuntu; render smoke passes; badge currently red (guard tests require hardened workflows the integration cannot push) — see README honest status; paths with spaces/accents treated as normal.
- **Portuguese-first prompt bank, dashboard and PT README; technical
  docs in English** — prompt bank (100 briefs + 768 scenes) PT-first,
  README in EN and PT-BR; most competitors are English- or Chinese-first.
- **Privacy:** local transcription option, no uploads by ReelForge by
  default (media only leaves the machine through ReelForge if you
  explicitly choose an optional cloud provider or open a generated
  page that loads a CDN library), media excluded from Git by default. ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
- **Zero Python dependencies** in the core; the only optional extras
  are `[transcribe]` (faster-whisper, local transcription) and
  `[tracking]` (opencv-python, local face detection for tracking).

## Where ReelForge is behind — openly

- Effect libraries and photoreal 3D assets (motion graphics, kinetic
  type, B-roll compositing and face tracking ship; a stock/effects
  library and real HDRI/PBR assets do not).
- Multi-track timelines and a visual editor UI (the dashboard guides
  and builds commands; it is not a timeline).
- Community size, downloads, contributors and battle-testing.
- Automatic transcription quality depends on the optional Whisper model.

The roadmap in [ROADMAP.md](ROADMAP.md) and the brainstorm in
[BRAINSTORM.md](BRAINSTORM.md) exist to close these gaps in the open,
one tested feature at a time.


## Studio update (v1.0, 2026-12-16; current v6.4.50)

ReelForge ships a studio storyboard planner, kinetic typography, ASS
motion graphics, a license-aware B-roll engine, a consent-first
voice-clone workflow, Three.js/Blender 3D generators, face tracking,
retake detection, ducked music/SFX mix, 52 cinema templates, 24
styles, MCP + plugin and a 100-prompt bank (868 prompts/scenes
counted). That closes the *feature checklist* gap for
talking-head production in its niche. It does not erase the community,
ecosystem and adoption gap versus the projects above, and this project
still does not claim to have surpassed them overall or to be "the best
in the world" — that is a claim only public benchmarks, users and time
can earn. The claim remains the niche, now with a full studio stack.
