---
allowed-tools: Bash(reelforge doctor:*), Read(input/**), Read(work/**), Read(output/**)
description: Check that Python, FFmpeg and FFprobe are ready on this machine (Windows or Mac)
---

Run `reelforge doctor` and explain the result in plain language.
Compare the `reelforge` version it reports with this plugin's
version (6.4.21): if they differ, say so plainly — commands may call
flags the installed CLI does not have — and offer the installer
below to align them (never silently proceed on a skew).

- If `reelforge` itself is not found (CLI missing, not just FFmpeg):
  install it first — Windows: `powershell -ExecutionPolicy Bypass -File
  "${CLAUDE_PLUGIN_ROOT}/install.ps1"` (the installer at the plugin
  root, never an editable install inside the plugin cache);
  Mac: `sh "${CLAUDE_PLUGIN_ROOT}/install.sh"` (via `sh`, so it does
  not depend on the exec bit). The pip package alone does not install
  this plugin's commands/skills/agents. These installers are
  deliberately not pre-approved in `allowed-tools`: the permission
  prompt is the user's consent — never work around it.
- If FFmpeg or FFprobe is missing, same installers above (winget/brew).
- Either way, reopen Claude Code Desktop / Codex Desktop afterwards so
  it inherits the updated PATH.
- Invocation: plugin commands are namespaced —
  `/reelforge-claude-code:doctor`, `/reelforge-claude-code:edit-video`,
  `/reelforge-claude-code:onboard`. Plain `/doctor` is Claude Code's
  built-in diagnostic, NOT ReelForge. (Opening a clone of this repo
  also exposes short forms, except where a built-in shadows them.)
- Transcription needs the optional extra, pinned to this plugin's
  version and installed only with the user's explicit consent —
  Windows: `py -3 -m pip install "reelforge-claude-code[transcribe]==6.4.21"`;
  Mac: `python3 -m pip install "reelforge-claude-code[transcribe]==6.4.21"`
  (never bare `pip`: Store stub on Windows, PEP 668 on Mac). The
  installers above already include it, falling back to the core
  package with a clear warning if the extra cannot install.
- The QA hook needs a POSIX shell on Windows (Git Bash, bundled with
  Git for Windows); without it the hook may error — install Git or
  ignore/disable the hook, renders are unaffected.

Do not install anything without my approval.
