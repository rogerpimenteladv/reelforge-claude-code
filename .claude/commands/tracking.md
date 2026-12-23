---
description: Face tracking auto-reframe + retake detection
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*), Read(input/**), Read(work/**), Read(output/**), Edit(work/**)
argument-hint: '[details]'
---

Face tracking auto-reframe + retake detection. Details: $ARGUMENTS

First run `reelforge doctor` and compare the `reelforge` version
it reports with this plugin's version (6.4.64): if they differ,
say so plainly — this command may call flags the installed CLI
does not have — and offer the installer to align them; never
silently proceed on a CLI/plugin skew.

Face tracking: `reelforge tracking detect --source input/source.mp4
-o work/faces.json` (needs OpenCV: offer to install it only with the user's explicit
consent — install it with the SAME interpreter `reelforge doctor`
reports as `python_executable`, never assuming `py -3.12`/`python3.12`
is that interpreter (a 3.11/.venv/framework install would get the
extra in the wrong environment):
`'<python_executable>' -P -m pip install 'reelforge-claude-code[tracking]==6.4.64'`
(single-quote the interpreter path exactly like that: a `$` or
backtick in the path expands inside double quotes in both
PowerShell and POSIX shells, and an apostrophe in the path is
escaped as `''` in PowerShell / `'\''` in POSIX shells / `\'`
in fish; `-P` is safe-path, so a module in the current directory
cannot hijack pip),
adding `--user` on Windows only for a non-venv user install and
`--break-system-packages` on Mac only for Homebrew Python (PEP 668);
never bare `pip`/`py -3`/`python3` (Microsoft Store stub, too-new
Python, macOS 3.9) — if doctor does not report `python_executable`,
run the plugin installer first (it installs the engine and
[transcribe], never [tracking]), then re-run doctor, take the new
`python_executable`, run the [tracking] pip install above with it
and verify `'<python_executable>' -P -c 'import cv2'` before detect),
then `reelforge tracking render --source input/source.mp4
--detections work/faces.json -o work/tracked.mp4` — render tracking
on the SOURCE timeline, before the main EDL render, never on the
cut/framed final. Retakes: `reelforge retakes work/transcript.json
--edl work/edl.json -o work/edl-clean.json` (output must differ from
the input EDL; use the clean EDL downstream).
Show the plan before rendering, never cover the speaker's face, keep text
out of platform safe zones, verify the output with `reelforge probe`, and
report exactly what was produced. Never promise virality or followers.

Scope note: this command's `allowed-tools` pre-approves only the
listed `reelforge doctor` command (`reelforge probe` prompts:
its wildcard would read any local path)
and `input/**`/`work/**`/`output/**` reads (plus `Edit(work/**)`).
It does not pre-approve pip or the installers — those still
prompt for the user's consent. The same applies to the skills:
their `allowed-tools` lists pre-approve only the exact
read-only `reelforge` subcommands and paths listed
there; the mutating subcommands (`render`, `broll`, `3d`,
`approval`, `transcribe`, `extract-audio`, `preview`,
`tracking detect`/`tracking render`) are
deliberately NOT pre-approved in any command or skill — each run
prompts as the user's consent gate. Anything else prompts too.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
