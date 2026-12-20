---
name: video-editing
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Bash(reelforge extract-audio:*), PowerShell(reelforge extract-audio:*), Bash(reelforge transcribe:*), PowerShell(reelforge transcribe:*), Bash(reelforge plan:*), PowerShell(reelforge plan:*), Bash(reelforge captions:*), PowerShell(reelforge captions:*), Bash(reelforge preview:*), PowerShell(reelforge preview:*), Bash(reelforge render:*), PowerShell(reelforge render:*), Bash(reelforge title:*), PowerShell(reelforge title:*), Bash(reelforge studio:*), PowerShell(reelforge studio:*), Bash(reelforge kinetic:*), PowerShell(reelforge kinetic:*), Bash(reelforge motion:*), PowerShell(reelforge motion:*), Bash(reelforge broll:*), PowerShell(reelforge broll:*), Bash(reelforge voice plan:*), Bash(reelforge voice qa:*), Bash(reelforge voice providers:*), PowerShell(reelforge voice plan:*), PowerShell(reelforge voice qa:*), PowerShell(reelforge voice providers:*), Bash(reelforge 3d:*), PowerShell(reelforge 3d:*), Bash(reelforge qa:*), PowerShell(reelforge qa:*), Bash(reelforge approval:*), PowerShell(reelforge approval:*), Read(input/**), Read(work/**), Read(output/**)
description: Edit and create talking-head video 100% through code with ReelForge Studio — probe, pause cuts, captions, storyboard, kinetic typography, motion graphics, B-roll, voice-clone workflow, 3D scenes, FFmpeg renders and verification. Use whenever the user asks to edit, cut, caption, animate, dub, add B-roll/3D or render a video in the user's project (input/work/output) or this repository.
---

# Video editing with ReelForge

Scope note: this skill's `allowed-tools` pre-approves only the
exact `reelforge` subcommands and `input/**`/`work/**`/
`output/**` reads listed in the frontmatter (the same list the
reelforge-editor agent's scope mirrors, `title` included).
Anything else — pip, installers, other paths — still prompts
for the user's consent.

## Workflow

1. **Doctor + probe.** `reelforge doctor`, then
   `reelforge probe <source>`. Report duration, resolution, audio.
2. **Transcribe.** Extract audio first:
   `reelforge extract-audio input/source.mp4 work/audio.wav`, then
   `reelforge transcribe work/audio.wav -o work/transcript.json`
   (local faster-whisper; needs the `[transcribe]` extra — if it is
   missing, say so and offer the installer, never improvise a script
   or a pip install). Read the transcript before using it;
   recognizers invent words over silence — drop anything not spoken.
3. **Plan the cut.** `reelforge plan work/transcript.json --source
   input/source.mp4 -o work/edl.json`. Show the user how many seconds
   of pauses will be removed. Tune `--max-gap` (0.45s default) and
   `--padding` (0.08s) to the speaker's rhythm.
4. **Captions on the edited timeline** (same preset as the render).
   `reelforge captions work/transcript.json --edl work/edl.json
   --preset <chosen-preset> --style cinematic-gold -o work/captions.ass`.
5. **Preview before rendering.** Extract frames at the title, a caption
   moment and the climax; confirm faces are uncovered and captions sit
   above the bottom safe zone.
6. **Render.** `reelforge render input/source.mp4 output/final.mp4
   --preset <chosen-preset> --edl work/edl.json --captions work/captions.ass
   --progress-bar`.
7. **Studio layers (when asked or when the storyboard calls for them).**
   `reelforge studio` for the storyboard; `reelforge kinetic` and
   `reelforge motion` for ASS layers stacked via repeatable
   `--overlay-ass`; `reelforge broll scan|plan|render` with the license
   manifest checked; `reelforge voice consent|qa|plan` — consent first,
   never clone without documented authorization (voice consent is
   deliberately not pre-approved: the permission prompt is the user's
   consent gate, not an error); `reelforge 3d
   three|blender|shotlist` for 3D inserts, stating asset/GPU needs.
8. **Verify.** `reelforge probe output/final.mp4`; report duration,
   resolution, size. Offer a `--dry-run` command if asked how it works.

## Guardrails

- Never cut inside a word; never cover eyes or mouth with text.
- No music baked in unless the user asks — platform music is chosen in
  the app for licensing and trend reasons.
- No uploading or posting without explicit approval in this session.
- No promises about views, virality or followers.
- Voice/face clones only with a consent manifest; label synthetic media.
- B-roll only with a recorded license; unknown means verify first.

Note: the first `reelforge transcribe` run downloads the faster-whisper model (network, hundreds of MB) — warn the user before that first run.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
