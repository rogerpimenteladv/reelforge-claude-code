# ReelForge — instructions for Claude Code

You are working in ReelForge, a Windows-first, code-only video editor
driven from Claude Code Desktop. Read this before changing or running
anything.

## What this project is

- A dependency-free Python CLI (`src/reelforge/`) plus FFmpeg/FFprobe.
- Every edit decision is a file: transcript JSON → EDL JSON → ASS
  captions → FFmpeg filter graph → MP4. Nothing is hidden in a GUI.
- The user edits by describing the outcome in Claude Code Desktop;
  you run the pipeline, show the plan, render, and verify the output.

## Non-negotiable editing rules

1. Run `reelforge doctor` first. If FFmpeg is missing on Windows, point
   the user to `scripts\windows\Setup-ReelForge.ps1 -Install` and tell
   them to reopen Claude Code Desktop afterwards (PATH inheritance).
2. Probe the source (`reelforge probe`) before promising anything
   about resolution, duration or audio.
3. Never cut inside a word. Pause removal comes from word timings via
   `reelforge plan`; keep 30–200 ms of breathing room around cuts.
4. After cutting, captions MUST be remapped with
   `reelforge captions --edl work/edl.json`. Captions on the source
   timeline after a cut are a bug, not a style choice.
5. Keep captions and titles out of platform safe zones (top ~12%,
   bottom ~22% on Reels/TikTok/Shorts) and never cover the speaker's
   face. Extract preview frames and look at them before final render.
6. Prefer `--dry-run` to show the exact FFmpeg command when the user
   asks how a render works. Never invent flags.
7. Verify every render with `reelforge probe` on the output and report
   duration, resolution and size. If a step fails, show the real error.
8. Never upload, publish, post or send a video anywhere without the
   owner's explicit approval in the current session.
9. Never promise virality, views or followers. Editing quality is
   controllable; distribution is not.
10. Media files never enter Git. `.gitignore` already excludes them;
    do not force-add recordings, renders or transcripts with personal
    data.

## Development rules

- Python 3.11+, standard library only in `src/reelforge/`.
- New behavior needs a test in `tests/` (`python -m unittest`).
- Windows paths in docs use backslashes; code uses `pathlib` and must
  keep working with spaces and accents in folder names.
- Keep the CLI honest: a flag that exists must work; a feature that
  does not exist belongs in `docs/ROADMAP.md`, not in the README.
