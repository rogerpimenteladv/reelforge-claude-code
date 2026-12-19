# Face tracking, retakes and audio mix

## Face tracking (`reelforge tracking`)

Detections are JSON boxes `[{t,x,y,w,h}]` from any engine, or local
OpenCV Haar with the optional `opencv-python` package. ReelForge
smooths the path (exponential + deadband, no jitter), builds an
auto-reframe crop keeping the face at headroom height, and renders with
a piecewise-linear FFmpeg crop expression. Boxes only — no identity
recognition, and by default nothing leaves the machine (detections
come from a local engine unless you explicitly feed in boxes from a
cloud engine you chose).

```text
reelforge tracking detect --source input/wide.mp4 -o work/detections.json
reelforge tracking plan --source input/wide.mp4 --detections work/detections.json -o work/crop.json
reelforge tracking render --source input/wide.mp4 --detections work/detections.json -o output/vertical.mp4
```

## Retakes (`reelforge retakes`)

Repeated phrases within 45s are matched by token similarity; earlier
takes are proposed for removal and can be subtracted from the EDL.
Review first: intentional rhetorical repetition looks like a retake.

## Music/SFX mix (`reelforge mix`)

Voice is the sidechain key: music ducks automatically under speech.
SFX cues come from the studio cue sheet; whoosh/pop/hit/tick/riser/
chime can be synthesized with FFmpeg, no sample pack needed. Final
loudnorm -14 LUFS.

```text
reelforge mix render --video work/base.mp4 --music assets/music.mp3 --studio work/studio.json -o output/final.mp4
```
