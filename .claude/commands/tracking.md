---
description: Face tracking auto-reframe + retake detection
allowed-tools: Bash(reelforge tracking:*), PowerShell(reelforge tracking:*), Bash(reelforge retakes:*), PowerShell(reelforge retakes:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[details]'
---

Face tracking auto-reframe + retake detection. Details: $ARGUMENTS

Face tracking: `reelforge tracking detect --source input/source.mp4
-o work/faces.json` (needs OpenCV: offer to install it only with the user's explicit
consent — Windows: `py -3.12 -m pip install --user "reelforge-claude-code[tracking]==6.4.38"`;
Mac: `python3.12 -m pip install --break-system-packages "reelforge-claude-code[tracking]==6.4.38"`;
never bare `pip`/`py -3`/`python3`, which may be the Microsoft Store
stub, a too-new Python, macOS 3.9, or hit PEP 668 — if
`py -3.12`/`python3.12` does not exist, run the plugin installer
instead of improvising another Python),
then `reelforge tracking render --source input/source.mp4
--detections work/faces.json -o work/tracked.mp4` — render tracking
on the SOURCE timeline, before the main EDL render, never on the
cut/framed final. Retakes: `reelforge retakes work/transcript.json
--edl work/edl.json -o work/edl-clean.json` (output must differ from
the input EDL; use the clean EDL downstream).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
