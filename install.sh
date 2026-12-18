#!/bin/sh
# ReelForge setup for macOS (Claude Code Desktop / Codex Desktop)
set -e
command -v brew >/dev/null || { echo "Homebrew not found: install it from https://brew.sh then rerun ./install.sh"; exit 1; }
# macOS ships /usr/bin/python3 (Command Line Tools, often 3.9): ReelForge
# needs 3.11+, so check the version, not just existence. After a brew
# install, call brew's python3 by path - /usr/bin may still win on PATH.
PY=""
if command -v python3 >/dev/null && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
  PY="python3"
else
  brew install python
  PY="$(brew --prefix)/bin/python3"
fi
command -v ffmpeg >/dev/null || brew install ffmpeg
# --break-system-packages: Homebrew Python is externally managed (PEP 668),
# so a plain pip3 install fails on a fresh Mac.
"$PY" -m pip install --upgrade --break-system-packages reelforge-claude-code
"$PY" -m reelforge doctor
echo "Open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
