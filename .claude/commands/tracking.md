---
description: Face tracking auto-reframe + retake detection
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Bash(reelforge tracking:*), PowerShell(reelforge tracking:*), Bash(reelforge retakes:*), PowerShell(reelforge retakes:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[details]'
---

Face tracking auto-reframe + retake detection. Details: $ARGUMENTS

Face tracking: `reelforge tracking detect --source input/source.mp4
-o work/faces.json` (needs OpenCV: offer to install it only with the user's explicit
consent — install it with the SAME interpreter `reelforge doctor`
reports as `python_executable`, never assuming `py -3.12`/`python3.12`
is that interpreter (a 3.11/.venv/framework install would get the
extra in the wrong environment):
`"<python_executable>" -m pip install "reelforge-claude-code[tracking]==6.4.43"`,
adding `--user` on Windows only for a non-venv user install and
`--break-system-packages` on Mac only for Homebrew Python (PEP 668);
never bare `pip`/`py -3`/`python3` (Microsoft Store stub, too-new
Python, macOS 3.9) — if doctor does not report `python_executable`,
run the plugin installer first (it installs the engine and
[transcribe], never [tracking]), then re-run doctor, take the new
`python_executable`, run the [tracking] pip install above with it
and verify `"<python_executable>" -c "import cv2"` before detect),
then `reelforge tracking render --source input/source.mp4
--detections work/faces.json -o work/tracked.mp4` — render tracking
on the SOURCE timeline, before the main EDL render, never on the
cut/framed final. Retakes: `reelforge retakes work/transcript.json
--edl work/edl.json -o work/edl-clean.json` (output must differ from
the input EDL; use the clean EDL downstream).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.
