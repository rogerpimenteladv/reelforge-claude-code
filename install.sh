#!/bin/sh
# ReelForge setup for macOS (Claude Code Desktop / Codex Desktop)
set -e
# A clean Mac (or an app launched from Finder) often has Homebrew
# installed but NOT on PATH: probe the two standard prefixes and put
# the brew prefix on this session's PATH before checking anything.
BREW=""
find_brew() {
  if command -v brew >/dev/null 2>&1; then
    BREW="$(command -v brew)"
  elif [ -x /opt/homebrew/bin/brew ]; then
    BREW="/opt/homebrew/bin/brew"
  elif [ -x /usr/local/bin/brew ]; then
    BREW="/usr/local/bin/brew"
  else
    BREW=""
    return 0
  fi
  # shellenv also exports HOMEBREW_PREFIX etc.; if it fails or prints
  # nothing, at least prepend the prefix's bin dir so brew-installed
  # tools resolve.
  shellenv_out="$("$BREW" shellenv 2>/dev/null)" || shellenv_out=""
  if [ -n "$shellenv_out" ]; then
    eval "$shellenv_out"
  else
    PATH="$(dirname "$BREW"):$PATH"
  fi
  export PATH
  hash -r 2>/dev/null || true
}
need_brew() {
  find_brew
  [ -n "$BREW" ] || {
    echo "Homebrew not found, and it is needed to install $1."
    echo "Install it from https://brew.sh (or install $1 manually), then rerun the installer (./install.sh, or the curl command from the README)"
    exit 1
  }
}
find_brew
# macOS ships /usr/bin/python3 (Command Line Tools, often 3.9): ReelForge
# needs 3.11+, so check the version, not just existence. Brew is only
# required for whatever is actually missing.
PY=""
if command -v python3 >/dev/null && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
  PY="python3"
else
  need_brew "Python 3.11+"
  # Pin 3.12: it is the newest line the [transcribe] extra
  # (faster-whisper) reliably ships wheels for.
  "$BREW" install python@3.12
  find_brew
  PY="$("$BREW" --prefix python@3.12)/bin/python3.12"
  [ -x "$PY" ] || PY="$("$BREW" --prefix)/bin/python3"
fi
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  need_brew "FFmpeg (ffmpeg + ffprobe)"
  "$BREW" install ffmpeg
  # The prefix may only now be on PATH (clean Mac): refresh before
  # verifying, so a successful install is not reported as missing.
  find_brew
fi
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || {
  echo "ffmpeg/ffprobe still not on PATH after install; open a new terminal and rerun the installer (./install.sh, or the curl command from the README)"
  exit 1
}
# Homebrew Python is externally managed (PEP 668); --break-system-packages
# needs pip >= 23.0, so upgrade pip first (older pip rejects the flag).
"$PY" -m pip install --upgrade --break-system-packages pip 2>/dev/null || "$PY" -m pip install --upgrade pip
# Prefer the [transcribe] extra, but never abort the core install if it
# cannot build/install on this Python (e.g. no faster-whisper wheel yet
# for a brand-new Python): fall back to the core package and say so.
if ! "$PY" -m pip install --upgrade --break-system-packages "reelforge-claude-code[transcribe]"; then
  echo "WARNING: reelforge-claude-code[transcribe] could not be installed on this Python."
  echo "Installing the core package instead: editing/rendering works, but transcription"
  echo "(faster-whisper) will be UNAVAILABLE until you install the extra on Python 3.11-3.12:"
  echo "  $PY -m pip install \"reelforge-claude-code[transcribe]\""
  "$PY" -m pip install --upgrade --break-system-packages reelforge-claude-code
fi
# pip may put the reelforge command in a scripts dir that is not on
# PATH (user-site or the brew prefix). Persist it in ~/.zprofile
# (idempotent: keyed on the exact export line) and use it this session.
SCRIPTS="$("$PY" -c 'import sysconfig; print(sysconfig.get_path("scripts"))')"
if [ -n "$SCRIPTS" ]; then
  ZPROFILE="$HOME/.zprofile"
  EXPORT_LINE="export PATH=\"$SCRIPTS:\$PATH\""
  if ! grep -Fq "$EXPORT_LINE" "$ZPROFILE" 2>/dev/null; then
    printf '\n# ReelForge PATH (added by install.sh)\n%s\n' "$EXPORT_LINE" >> "$ZPROFILE"
    echo "Added $SCRIPTS to PATH in ~/.zprofile (new terminal sessions)."
  fi
  case ":$PATH:" in
    *":$SCRIPTS:"*) ;;
    *) PATH="$SCRIPTS:$PATH"; export PATH; hash -r 2>/dev/null || true ;;
  esac
fi
"$PY" -m reelforge doctor
if ! command -v reelforge >/dev/null; then
  echo "WARNING: the reelforge command is still not on PATH in this session (installed to $SCRIPTS)."
  echo "Open a new terminal, or run: export PATH=\"$SCRIPTS:\$PATH\""
fi
echo "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)."
echo "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code"
echo "then:                 /plugin install reelforge-claude-code@reelforge"
echo "(Plugin commands are namespaced: /reelforge-claude-code:doctor. Codex Desktop uses AGENTS.md + MCP instead.)"
echo "IMPORTANT: close and REOPEN Claude Code Desktop / Codex Desktop now. The MCP server"
echo "calls plain 'reelforge' from the app's PATH, and an already-open app (or one launched"
echo "from Finder, which may not read ~/.zprofile or see /opt/homebrew/bin) will not find it"
echo "until it is reopened after this install."
echo "Then open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
