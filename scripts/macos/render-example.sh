#!/usr/bin/env bash
set +x +v
# Limit: inherited xtrace + PS4='$(...)' expands while tracing
# the line above, before set +x runs; run via a shell without PS4
# set (env -u PS4 -u SHELLOPTS) if that matters.
# End-to-end smoke test: synthesize a clip, plan cuts, caption, render.
# Uses the bundled example transcript and an FFmpeg-generated test video,
# so it works on a fresh Mac with no camera footage. The output lands in
# output/example-final.mp4.
set -euo pipefail
# Installer parity: drop relative/empty PATH entries before
# resolving anything by bare name (a planted ./ffmpeg or
# ./reelforge in the cwd would run before validation), and keep
# PYTHONHOME/PYTHONPATH from hijacking the reelforge entry point.
export PYTHONSAFEPATH=1
unset PYTHONHOME PYTHONPATH PYTHONINSPECT PYTHONVERBOSE \
  PYTHONPROFILEIMPORTTIME PYTHONOPTIMIZE PYTHONDEBUG \
  PYTHONHASHSEED PYTHONIOENCODING PYTHONUTF8 PYTHONMALLOC \
  PYTHONWARNINGS PY_PYTHON PY_PYTHON3 PYTHONPYCACHEPREFIX PYTHONDEVMODE PYTHONBREAKPOINT PYTHONLEGACYWINDOWSFSENCODING PYTHONLEGACYWINDOWSSTDIO PYTHONCOERCECLOCALE \
  DYLD_INSERT_LIBRARIES DYLD_LIBRARY_PATH \
  DYLD_FALLBACK_LIBRARY_PATH DYLD_FRAMEWORK_PATH \
  DYLD_FALLBACK_FRAMEWORK_PATH LD_PRELOAD FFREPORT
_clean_path=""; _old_ifs="$IFS"; IFS=:
set -f
for _p in ${PATH:-}; do
  case "$_p" in
    /*) _clean_path="${_clean_path:+$_clean_path:}$_p" ;;
  esac
done
set +f
IFS="$_old_ifs"; PATH="$_clean_path"; export PATH
unset _clean_path _old_ifs _p
# Resolve a symlinked invocation (e.g. ~/bin/render-example -> clone)
# before cd: dirname of the link would land outside the clone and the
# version-skew guard below would silently read the wrong tree.
SCRIPT_PATH="$0"
case "$SCRIPT_PATH" in
  */*) ;;
  *) SCRIPT_PATH="$(command -v "$SCRIPT_PATH" 2>/dev/null || printf '%s' "$SCRIPT_PATH")" ;;
esac
LINK_HOPS=0
while [ -L "$SCRIPT_PATH" ]; do
  LINK_HOPS=$((LINK_HOPS + 1))
  if [ "$LINK_HOPS" -gt 40 ]; then
    echo "render-example: too many symlink hops (>40) resolving '$0' - symlink loop? Fix the link chain and rerun." >&2
    exit 1
  fi
  LINK_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
  LINK_TARGET="$(readlink "$SCRIPT_PATH")"
  case "$LINK_TARGET" in
    /*) SCRIPT_PATH="$LINK_TARGET" ;;
    *) SCRIPT_PATH="$LINK_DIR/$LINK_TARGET" ;;
  esac
done
cd "$(dirname "$SCRIPT_PATH")/../.."
if [ ! -f pyproject.toml ] || [ ! -f examples/transcript.json ]; then
  echo "render-example: pyproject.toml/examples not found under $(pwd) - run it from a ReelForge clone (scripts/macos/render-example.sh), not via a stray copy or broken symlink." >&2
  exit 1
fi

if [ -x ".venv/bin/reelforge" ]; then
  REELFORGE=".venv/bin/reelforge"
else
  REELFORGE="reelforge"
fi

{ command -v ffmpeg >/dev/null 2>&1 && ffmpeg -version >/dev/null 2>&1; } || { echo "ffmpeg not found or not runnable: run ./install.sh first, then reopen the terminal."; exit 1; }
{ command -v ffprobe >/dev/null 2>&1 && ffprobe -version >/dev/null 2>&1; } || { echo "ffprobe not found or not runnable: run ./install.sh first, then reopen the terminal."; exit 1; }
{ command -v "$REELFORGE" >/dev/null 2>&1 || [ -x "$REELFORGE" ]; } && "$REELFORGE" --version >/dev/null 2>&1 || { echo "reelforge not found or not runnable ('$REELFORGE --version' failed): run ./install.sh first, then reopen the terminal."; exit 1; }
# A stale .venv must not smoke-test old code as if it were this clone.
CLONE_VERSION=$(sed -n 's/^version[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' pyproject.toml | head -1)
if [ -z "$CLONE_VERSION" ]; then
  echo "render-example: could not parse version from pyproject.toml; refusing to smoke-test without the version-skew guard." >&2
  exit 1
fi
RF_VERSION=$("$REELFORGE" --version)
if [ "$RF_VERSION" != "$CLONE_VERSION" ]; then
  echo "reelforge version skew: '$REELFORGE' reports $RF_VERSION but this clone is $CLONE_VERSION."
  if [ "$REELFORGE" = ".venv/bin/reelforge" ]; then
    echo "Reinstall into that venv: .venv/bin/python -m pip install -e . -- ./install.sh does not fix this venv's skew (without the venv active it installs the pinned package elsewhere, and with it active it ends INCOMPLETE), and this script keeps preferring .venv."
  else
    echo "Reinstall it (./install.sh) so the smoke tests this code."
  fi
  exit 1
fi
# A symlinked parent dir would make every write below land in
# the link target: remove the link itself (never its target)
# before mkdir, exactly like the output files.
for smoke_dir in input work output; do
  if [ -L "$smoke_dir" ]; then
    echo "WARNING: $smoke_dir is a symlink; removing the link (not its target) before the smoke render."
    rm -f "$smoke_dir"
  elif [ -e "$smoke_dir" ] && [ ! -d "$smoke_dir" ]; then
    # A regular file (or fifo/device) named input/work/output:
    # mkdir -p would die with a raw error; name it instead and
    # never delete the user's file.
    echo "render-example: '$smoke_dir' exists but is not a directory (regular file or special file). Rename/remove it yourself, then rerun; nothing was overwritten." >&2
    exit 1
  fi
done
mkdir -p input work output
# A symlinked smoke output (extracted zip, prepared clone) would make
# ffmpeg -y / the render truncate the LINK TARGET: remove the link
# itself (never its target) before writing any of them.
if [ -f "output/example-final.mp4" ]; then
  echo "WARNING: output/example-final.mp4 already exists and will be overwritten by this smoke render."
fi
for smoke_out in work/example.mp4 work/example-edl.json work/example-captions.ass output/example-final.mp4; do
  if [ -L "$smoke_out" ]; then
    echo "WARNING: $smoke_out is a symlink; removing the link (not its target) before the smoke render."
    rm -f "$smoke_out"
  elif [ -e "$smoke_out" ] && [ ! -f "$smoke_out" ]; then
    # A directory (or fifo/socket) with the smoke output name:
    # ffmpeg/render would die with a raw error. Name it and
    # never delete the user's directory.
    echo "render-example: '$smoke_out' exists but is not a regular file (directory or special file). Rename/remove it yourself, then rerun; nothing was overwritten." >&2
    exit 1
  elif [ -f "$smoke_out" ]; then
    # Hardlink: ffmpeg -y truncates the shared inode (the user's
    # other name for the file). Smoke outputs are regenerated
    # fresh, so removing the name first is always safe -- but say
    # so: a user file with this name must not vanish silently.
    echo "WARNING: $smoke_out already exists and will be removed/regenerated by this smoke render."
    rm -f "$smoke_out"
  fi
done

# Always synthesize the clip fresh in work/: reusing input/example.mp4
# by size alone rendered a truncated clip (or the user's own file that
# happened to share the name) as if it were the bundled example.
ffmpeg -hide_banner -y \
  -f lavfi -i "testsrc2=size=720x1280:rate=30:duration=8" \
  -f lavfi -i "sine=frequency=220:duration=8" \
  -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
  "work/example.mp4"

"$REELFORGE" probe "work/example.mp4"
"$REELFORGE" plan "examples/transcript.json" --source "work/example.mp4" -o "work/example-edl.json"
"$REELFORGE" captions "examples/transcript.json" --edl "work/example-edl.json" \
  --preset reels --style cinematic-gold -o "work/example-captions.ass"
"$REELFORGE" render "work/example.mp4" "output/example-final.mp4" \
  --preset reels --edl "work/example-edl.json" --captions "work/example-captions.ass" \
  --progress-bar

[ -s "output/example-final.mp4" ] || { echo "Render reported success but output/example-final.mp4 was not created."; exit 1; }
echo
echo "Example render ready: output/example-final.mp4"
