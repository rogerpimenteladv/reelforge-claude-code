---
allowed-tools: Bash(reelforge:*), Read, Write
description: Check that Python, FFmpeg and FFprobe are ready on this machine (Windows or Mac)
---

Run `reelforge doctor` and explain the result in plain language. If
FFmpeg or FFprobe is missing: on Windows, tell me to run
`scripts\windows\Setup-ReelForge.ps1 -Install` in PowerShell; on Mac,
tell me to run `./install.sh` (brew installs FFmpeg). Either way, reopen
Claude Code Desktop / Codex Desktop afterwards so it inherits the updated
PATH. Do not install anything without my approval.
