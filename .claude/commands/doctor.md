---
allowed-tools: Bash(reelforge:*), Read, Write
description: Check that Python, FFmpeg and FFprobe are ready on this Windows machine
---

Run `reelforge doctor` and explain the result in plain language. If
FFmpeg or FFprobe is missing, tell me to run
`scripts\windows\Setup-ReelForge.ps1 -Install` in PowerShell and to
reopen Claude Code Desktop afterwards so it inherits the updated PATH.
Do not install anything without my approval.
