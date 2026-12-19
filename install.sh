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
# Prefer 3.12/3.11 (the [transcribe] wheel range) over a newer default.
for cand in python3.12 python3.11 python3; do
  if command -v "$cand" >/dev/null && "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY="$cand"; break
  fi
done
if [ -n "$VIRTUAL_ENV" ]; then
  echo "WARNING: a virtualenv is active ($VIRTUAL_ENV). ReelForge will install"
  echo "into it and its bin/ will NOT be persisted to ~/.zprofile; deactivate"
  echo "and rerun for a permanent user install."
fi
if [ -n "$PY" ]; then
  :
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
# /usr/bin/git is a Command Line Tools stub on a clean Mac: it exists
# but fails (or prompts) until CLT is installed. Validate by running it.
git_ok() { command -v git >/dev/null 2>&1 && git --version >/dev/null 2>&1 && xcode-select -p >/dev/null 2>&1; }
if ! git_ok; then
  echo "Git not usable: the Claude Code plugin marketplace clones via Git."
  find_brew
  if [ -n "$BREW" ]; then
    "$BREW" install git || true
    find_brew
  else
    echo "Install the Command Line Tools (xcode-select --install) or Homebrew + git, then rerun."
  fi
  git_ok || echo "WARNING: git still not usable; /plugin marketplace add will fail until Git is installed."
fi
"$PY" -m ensurepip --upgrade >/dev/null 2>&1 || true
# Homebrew Python is externally managed (PEP 668); --break-system-packages
# needs pip >= 23.0, so upgrade pip first (older pip rejects the flag).
"$PY" -m pip install --upgrade --break-system-packages pip 2>/dev/null \
  || "$PY" -m pip install --upgrade pip \
  || { echo "ERROR: could not upgrade pip with $PY; fix pip (or install Python 3.12 via brew) and rerun."; exit 1; }
# Prefer the [transcribe] extra, but never abort the core install if it
# cannot build/install on this Python (e.g. no faster-whisper wheel yet
# for a brand-new Python): fall back to the core package and say so.
# Pin to this plugin's version so CLI and plugin cannot skew; fall
# back to latest (with warning) if the pin is not on PyPI yet.
if ! "$PY" -m pip install --upgrade --break-system-packages "reelforge-claude-code[transcribe]==6.4.21" \
   && ! { echo "Pinned 6.4.21 not installable yet; trying latest [transcribe]..."; \
          "$PY" -m pip install --upgrade --break-system-packages "reelforge-claude-code[transcribe]"; }; then
  echo "WARNING: reelforge-claude-code[transcribe] could not be installed on this Python."
  echo "Installing the core package instead: editing/rendering works, but transcription"
  echo "(faster-whisper) will be UNAVAILABLE until you install the extra on Python 3.11-3.12:"
  echo "  python3.12 -m pip install \"reelforge-claude-code[transcribe]\"  (use Python 3.11-3.12, not the one that just failed)"
  "$PY" -m pip install --upgrade --break-system-packages "reelforge-claude-code==6.4.21" \
    || "$PY" -m pip install --upgrade --break-system-packages reelforge-claude-code
fi
# pip may put the reelforge command in a scripts dir that is not on
# PATH (user-site or the brew prefix). Persist it in ~/.zprofile
# (idempotent: keyed on the exact export line) and use it this session.
# Locate the REAL executable: framework Python without write access
# falls back to a user install (~/Library/Python/3.x/bin), which the
# default scripts scheme does not report.
SCRIPTS="$("$PY" -c '
import os, site, sysconfig
cands = [sysconfig.get_path("scripts")]
try:
    cands.append(sysconfig.get_path("scripts", "osx_framework_user"))
except Exception:
    pass
cands.append(os.path.join(site.getuserbase(), "bin"))
for c in cands:
    if c and os.path.isfile(os.path.join(c, "reelforge")):
        print(c); break
else:
    print(cands[0])
')"
if [ -n "$SCRIPTS" ] && [ -n "$HOME" ] && [ -z "$VIRTUAL_ENV" ]; then
  ZPROFILE="$HOME/.zprofile"
  ESCAPED=$(printf '%s' "$SCRIPTS" | sed "s/'/'\\\\''/g")
  EXPORT_LINE="export PATH='$ESCAPED':\$PATH"
  if ! grep -Fq "$EXPORT_LINE" "$ZPROFILE" 2>/dev/null; then
    if printf '\n# ReelForge PATH (added by install.sh)\n%s\n' "$EXPORT_LINE" >> "$ZPROFILE" 2>/dev/null; then
      echo "Added $SCRIPTS to PATH in ~/.zprofile (new terminal sessions; zsh login shells)."
    else
      echo "WARNING: could not write $ZPROFILE; add this line to your shell profile manually:"
      echo "  $EXPORT_LINE"
    fi
  fi
  case ":$PATH:" in
    *":$SCRIPTS:"*) ;;
    *) PATH="$SCRIPTS:$PATH"; export PATH; hash -r 2>/dev/null || true ;;
  esac
fi
"$PY" -m reelforge doctor
if ! command -v reelforge >/dev/null; then
  echo "ERROR: reelforge installed to $SCRIPTS but does not resolve on PATH;"
  echo "plugin commands and the MCP server call plain 'reelforge' and would fail."
  echo "Fix with: export PATH=\"$SCRIPTS:\$PATH\"  (then reopen the app) and rerun."
  exit 1
fi
echo "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)."
echo "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code"
echo "then:                 /plugin install reelforge-claude-code@reelforge"
echo "(Plugin commands are namespaced: /reelforge-claude-code:doctor.)"
echo "Codex Desktop (no plugin): in your own project, register the MCP server globally with:"
echo "  codex mcp add reelforge -- reelforge mcp"
echo "and copy AGENTS.md from the repo clone into your project (or open the clone itself, where .codex/config.toml already registers it)."
echo "IMPORTANT: close and REOPEN Claude Code Desktop / Codex Desktop now. The MCP server"
echo "calls plain 'reelforge' from the app's PATH, and an already-open app (or one launched"
echo "from Finder, which may not read ~/.zprofile or see /opt/homebrew/bin) will not find it"
echo "until it is reopened after this install."
echo "Then open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
