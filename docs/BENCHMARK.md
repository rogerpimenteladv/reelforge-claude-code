# ReelForge benchmark — feature checklist vs. adoption

Checked 2026-12-16; star counts for HyperFrames, video-shotcraft and OpenMotion refreshed 2026-12-18 to match the ecosystem catalog snapshot (the other counts remain the 2026-12-16 approximations). Feature cells = shipped + verifiable in the public repo/README on the check date; competitor unknowns count as missing and may understate them. Stars/adoption reported separately and never blended into the feature score. ReelForge leads this specific 20-item talking-head checklist; it does not lead adoption, community or ecosystem, and no blended 'best in the world' claim is made.

| Project | Checklist | Prompt/scene library | Stars (adoption) |
| --- | ---: | ---: | ---: |
| ReelForge | 20/20 (100%) | 868 | ~0 |
| ghost-editor | 11/20 (55%) | n/a | ~1,403 |
| HyperFrames | 10/20 (50%) | n/a | 108,040 |
| OpenFilm | 10/20 (50%) | n/a | ~10,821 |
| OpenMotion | 9/20 (45%) | 300 | 20,271 |
| Pireel | 8/20 (40%) | n/a | ~1,581 |
| video-shotcraft | 7/20 (35%) | 124 | 27,405 |
| awesome-opus5-5-videos | 5/20 (25%) | 703 | n/a |

## Checklist

1. talking-head pause cuts from word timings
2. word-highlighted captions remapped after cuts
3. storyboard/studio planner
4. kinetic typography
5. motion graphics (lower-third/counter/chart/callout)
6. B-roll plan + license manifest + composite
7. voice-clone workflow with consent + QA (consent enforced by
   the CLI: `voice plan` requires `--consent <manifest.json>`
   validated against the sample/scope before a plan for an
   external clone provider is emitted; the manifest is a record,
   not a cryptographic proof)
8. 3D scene generation (web + photoreal tier; photoreal output depends
   on user-supplied assets/HDRI and suitable GPU/render setup — those
   assets and hardware are not shipped or guaranteed)
9. face tracking / auto-reframe
10. retake detection
11. music ducking + SFX cue mix
12. prompt/scene library (counted)
13. interactive dashboard
14. Claude Code + Codex Desktop workflow (Windows/Mac)
15. zero-dependency core + tests/CI (CI matrix Windows/macOS/Ubuntu; render smoke passes; badge currently red (guard tests require hardened workflows the integration cannot push) — see README honest status)
16. Portuguese-first
17. MCP server for any agent
18. one-command style recipes (20+)
19. approval sheet + self-check QA
20. timeline export (Premiere/DaVinci)

## What this does and does not prove

- Proves: on this fixed talking-head production checklist, ReelForge ships every item, including a counted library of 868 prompts/scenes (100 curated briefs + 768 generated original scenes), face tracking, retake detection and ducked music/SFX mixing.
- Does not prove: superiority in community, ecosystem, render quality of every competitor scene, or adoption. HyperFrames/OpenMotion/video-shotcraft remain far ahead there, and awesome-opus5-5-videos remains a curated wall of real viral videos with 418 live remakes — a different asset class from a generated library.
