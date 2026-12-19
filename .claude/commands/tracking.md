---
description: Face tracking auto-reframe + retake detection
allowed-tools: Bash(reelforge tracking:*), Bash(reelforge retakes:*), Bash(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Write(work/**)
argument-hint: [details]
---

Face tracking auto-reframe + retake detection. Details: $ARGUMENTS

Face tracking: `reelforge tracking detect --source input/source.mp4
-o work/faces.json` (needs OpenCV: offer to install it only with the user's explicit
consent — Windows: `py -3 -m pip install "reelforge-claude-code[tracking]==6.4.20"`;
Mac: `python3 -m pip install "reelforge-claude-code[tracking]==6.4.20"`;
never bare `pip`, which may be the Microsoft Store stub or hit PEP 668),
then `reelforge tracking render --source input/source.mp4
--detections work/faces.json -o work/tracked.mp4` — render tracking
on the SOURCE timeline, before the main EDL render, never on the
cut/framed final. Retakes: `reelforge retakes work/transcript.json
--edl work/edl.json -o work/edl-clean.json` (output must differ from
the input EDL; use the clean EDL downstream).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
