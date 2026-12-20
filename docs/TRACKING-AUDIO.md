# Face tracking, retakes and audio mix

## Face tracking (`reelforge tracking`)

Detections are JSON boxes `[{t,x,y,w,h}]` from any engine, or local
OpenCV Haar with the optional `[tracking]` extra
(`pip install "reelforge-claude-code[tracking]"`, which installs
`opencv-python`; without the extra, `tracking detect` cannot run and
you feed detection JSON from another engine instead). ReelForge
smooths the path (exponential + deadband, no jitter), builds an
auto-reframe crop keeping the face at headroom height, and renders with
a piecewise-linear FFmpeg crop expression. Boxes only — no identity
recognition, and by default ReelForge sends nothing out (detections
come from a local engine unless you explicitly feed in boxes from a
cloud engine you chose). ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.

```text
reelforge tracking detect --source input/wide.mp4 -o work/detections.json
reelforge tracking plan --source input/wide.mp4 --detections work/detections.json -o work/crop.json
reelforge tracking render --source input/wide.mp4 --detections work/detections.json -o output/vertical.mp4
```

## Retakes (`reelforge retakes`)

Repeated phrases within 45s are matched by token similarity; earlier
takes are proposed for removal. This is propose-not-apply by default:
without `--edl` and `-o`, `reelforge retakes` only reports the proposed
removals and changes nothing; with `--edl` and `-o`, it writes a new
cleaned EDL copy and never edits the original EDL in place.
Review first: intentional rhetorical repetition looks like a retake.

## Music/SFX mix (`reelforge mix`)

Voice is the sidechain key: music ducks automatically under speech.
SFX cues come from the studio cue sheet; whoosh/pop/hit/tick/riser/
chime can be synthesized with FFmpeg (`reelforge mix sfx --kind pop -o pop.wav`), no sample pack needed. Final
loudnorm -14 LUFS.

Prerequisite: `assets/music.mp3` does not ship with the repo — it is
your own licensed music file, so place it there first (create
`assets/` if needed: `mkdir -p assets` on Mac/Linux, or
`New-Item -ItemType Directory -Force assets` in PowerShell).
Likewise `work/base.mp4` is your rendered base video and
`work/studio.json` is your studio cue sheet (from `reelforge studio`);
neither ships with the repo.

```text
reelforge mix render --video work/base.mp4 --music assets/music.mp3 --studio work/studio.json -o output/final.mp4
```
