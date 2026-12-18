---
allowed-tools: Bash(reelforge:*), Read, Write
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
- Invocation: inside a clone of this repo the commands are `/doctor`,
  `/edit-video`, `/onboard`; installed as a plugin they are namespaced:
  `/reelforge-claude-code:doctor`, etc.

Do not install anything without my approval.
