---
allowed-tools: Bash(reelforge:*), Bash(powershell:*), Bash(*install.sh*), Read, Write
description: Check that Python, FFmpeg and FFprobe are ready on this machine (Windows or Mac)
---

Run `reelforge doctor` and explain the result in plain language.

- If `reelforge` itself is not found (CLI missing, not just FFmpeg):
  install it first — Windows: `powershell -ExecutionPolicy Bypass -File
  "${CLAUDE_PLUGIN_ROOT}/scripts/windows/Setup-ReelForge.ps1" -Install`;
  Mac: `"${CLAUDE_PLUGIN_ROOT}/install.sh"`. The pip package alone does
  not install this plugin's commands/skills/agents.
- If FFmpeg or FFprobe is missing, same installers above (winget/brew).
- Either way, reopen Claude Code Desktop / Codex Desktop afterwards so
  it inherits the updated PATH.
- Invocation: plugin commands are namespaced —
  `/reelforge-claude-code:doctor`, `/reelforge-claude-code:edit-video`,
  `/reelforge-claude-code:onboard`. Plain `/doctor` is Claude Code's
  built-in diagnostic, NOT ReelForge. (Opening a clone of this repo
  also exposes short forms, except where a built-in shadows them.)
- Transcription needs the optional extra:
  `pip install "reelforge-claude-code[transcribe]"` (installers include
  it; a plain `pip install reelforge-claude-code` does not).
- The QA hook needs a POSIX shell on Windows (Git Bash, bundled with
  Git for Windows); without it the hook may error — install Git or
  ignore/disable the hook, renders are unaffected.

Do not install anything without my approval.
