#!/usr/bin/env bash
# End-to-end smoke test: synthesize a clip, plan cuts, caption, render.
# Uses the bundled example transcript and an FFmpeg-generated test video,
# so it works on a fresh Mac with no camera footage. The output lands in
# output/example-final.mp4.
set -euo pipefail
cd "$(dirname "$0")/../.."

if [ -x ".venv/bin/reelforge" ]; then
  REELFORGE=".venv/bin/reelforge"
else
  REELFORGE="reelforge"
fi

{ command -v ffmpeg >/dev/null 2>&1 && ffmpeg -version >/dev/null 2>&1; } || { echo "ffmpeg not found or not runnable: run ./install.sh first, then reopen the terminal."; exit 1; }
{ command -v ffprobe >/dev/null 2>&1 && ffprobe -version >/dev/null 2>&1; } || { echo "ffprobe not found or not runnable: run ./install.sh first, then reopen the terminal."; exit 1; }
{ command -v "$REELFORGE" >/dev/null 2>&1 || [ -x "$REELFORGE" ]; } && "$REELFORGE" --version >/dev/null 2>&1 || { echo "reelforge not found or not runnable ('$REELFORGE --version' failed): run ./install.sh first, then reopen the terminal."; exit 1; }
# A stale .venv must not smoke-test old code as if it were this clone.
CLONE_VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml | head -1)
RF_VERSION=$("$REELFORGE" --version)
if [ -n "$CLONE_VERSION" ] && [ "$RF_VERSION" != "$CLONE_VERSION" ]; then
  echo "reelforge version skew: '$REELFORGE' reports $RF_VERSION but this clone is $CLONE_VERSION."
  echo "Reinstall into the venv (./install.sh or pip install -e .) so the smoke tests this code."
  exit 1
fi
mkdir -p input work output

# Regenerate a partial clip left by an interrupted run.
if [ ! -s "input/example.mp4" ] || [ "$(wc -c < input/example.mp4)" -lt 10000 ]; then
  ffmpeg -hide_banner -y \
    -f lavfi -i "testsrc2=size=720x1280:rate=30:duration=8" \
    -f lavfi -i "sine=frequency=220:duration=8" \
    -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
    "input/example.mp4"
fi

"$REELFORGE" probe "input/example.mp4"
"$REELFORGE" plan "examples/transcript.json" --source "input/example.mp4" -o "work/example-edl.json"
"$REELFORGE" captions "examples/transcript.json" --edl "work/example-edl.json" \
  --preset reels --style cinematic-gold -o "work/example-captions.ass"
"$REELFORGE" render "input/example.mp4" "output/example-final.mp4" \
  --preset reels --edl "work/example-edl.json" --captions "work/example-captions.ass" \
  --progress-bar

[ -s "output/example-final.mp4" ] || { echo "Render reported success but output/example-final.mp4 was not created."; exit 1; }
echo
echo "Example render ready: output/example-final.mp4"
