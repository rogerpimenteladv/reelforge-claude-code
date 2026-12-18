#!/bin/sh
# ReelForge setup for macOS (Claude Code Desktop / Codex Desktop)
set -e
command -v ffmpeg >/dev/null || brew install ffmpeg
pip3 install --upgrade reelforge-claude-code
reelforge doctor
echo "Open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
