#!/bin/sh
# ReelForge setup for macOS (Claude Code Desktop / Codex Desktop)
set -e
need_brew() {
  command -v brew >/dev/null || {
    echo "Homebrew not found, and it is needed to install $1."
    echo "Install it from https://brew.sh (or install $1 manually), then rerun the installer (./install.sh, or the curl command from the README)"
    exit 1
  }
}
# macOS ships /usr/bin/python3 (Command Line Tools, often 3.9): ReelForge
# needs 3.11+, so check the version, not just existence. Brew is only
# required for whatever is actually missing.
PY=""
if command -v python3 >/dev/null && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
  PY="python3"
else
  need_brew "Python 3.11+"
  brew install python
  PY="$(brew --prefix)/bin/python3"
fi
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  need_brew "FFmpeg (ffmpeg + ffprobe)"
  brew install ffmpeg
fi
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || {
  echo "ffmpeg/ffprobe still not on PATH after install; open a new terminal and rerun the installer (./install.sh, or the curl command from the README)"
  exit 1
}
# Homebrew Python is externally managed (PEP 668); --break-system-packages
# needs pip >= 23.0, so upgrade pip first (older pip rejects the flag).
"$PY" -m pip install --upgrade --break-system-packages pip 2>/dev/null || "$PY" -m pip install --upgrade pip
"$PY" -m pip install --upgrade --break-system-packages "reelforge-claude-code[transcribe]"
"$PY" -m reelforge doctor
if ! command -v reelforge >/dev/null; then
  SCRIPTS="$("$PY" -c 'import sysconfig; print(sysconfig.get_path("scripts"))')"
  echo "WARNING: the reelforge command is not on PATH (installed to $SCRIPTS)."
  echo "Add it: export PATH=\"$SCRIPTS:\$PATH\"  (Desktop apps/MCP call reelforge directly.)"
fi
echo "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)."
echo "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code"
echo "then:                 /plugin install reelforge-claude-code@reelforge"
echo "(Plugin commands are namespaced: /reelforge-claude-code:doctor. Codex Desktop uses AGENTS.md + MCP instead.)"
echo "Note: apps opened from Finder may not see /opt/homebrew/bin on PATH; if reelforge is not found inside the Desktop app, reopen it after installing, or add /opt/homebrew/bin to your shell PATH."
echo "Then open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
