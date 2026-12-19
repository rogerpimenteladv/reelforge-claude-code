# ReelForge — instructions for Codex Desktop (Windows and Mac)

ReelForge lives inside the agent app: Claude Code Desktop and Codex
Desktop, on Windows and Mac. Read CLAUDE.md for the full editing rules;
they apply identically here.

## First interaction: offer the 3 modes

1. **Reference + narration** — user sends reference video(s), narration
   text and a voice sample to clone (consent first). Analyze references
   shot by shot, clone the voice, build a storyboard that surpasses
   each reference technique, render, QA-loop until pass.
2. **Edit with reference** — user sends reference video(s) + raw video.
   Analyze, probe/transcribe, plan cuts/captions/motion designed to surpass the
   references (measured in the QA loop), render, QA-loop.
3. **Edit from scratch** — user sends raw video, picks a style
   (24 styles / 52 cinema templates / 768 scenes), full pipeline.

## Ecosystem (optional companions, consent before install)

`reelforge ecosystem catalog [--mode 1|2|3]` lists companion GitHub
projects (rea-video, hypit, openmotion, OpenMontage, popost, reelmimic,
MotionClone, capsule-cinema, BlendClone, video-remake-kit, VoiceStudio,
HyperFrames, video-shotcraft) with license and role. Offer them at
first run; install ONLY what the user approves. AGPL/unclear-license
tools run externally; never copy their code into this MIT repo.

## Loop engineering

Every mode ends in the QA loop: render -> approval sheet + safe zones
+ caption sync + loudness + reference-match -> fix -> re-render, until
QA passes or the user stops. Show the plan before rendering. Never
promise virality, followers or perfect cloning.


Full user sequence: docs/FLOW.md (install -> ecosystem choice -> 3 modes -> QA loop -> delivery). Dynamic workflows/loop/connectors: docs/WORKFLOWS.md.
