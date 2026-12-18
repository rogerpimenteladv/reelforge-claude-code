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

mkdir -p input work output

if [ ! -f "input/example.mp4" ]; then
  ffmpeg -hide_banner -y \
    -f lavfi -i "testsrc2=size=720x1280:rate=30:duration=8" \
    -f lavfi -i "sine=frequency=220:duration=8" \
    -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
    "input/example.mp4"
fi

"$REELFORGE" probe "input/example.mp4"
"$REELFORGE" plan "examples/transcript.json" --source "input/example.mp4" -o "work/edl.json"
"$REELFORGE" captions "examples/transcript.json" --edl "work/edl.json" \
  --preset reels --style cinematic-gold -o "work/captions.ass"
"$REELFORGE" render "input/example.mp4" "output/example-final.mp4" \
  --preset reels --edl "work/edl.json" --captions "work/captions.ass" \
  --progress-bar

echo
echo "Example render ready: output/example-final.mp4"
