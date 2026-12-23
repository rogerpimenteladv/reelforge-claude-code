# ReelForge on Windows with Claude Code Desktop

This is the Windows path: Claude Code Desktop open on this folder,
edits driven by prompts instead of a timeline GUI. ReelForge also
runs on Mac (`./install.sh`, brew) and inside Codex Desktop on both
systems — see [FLOW.md](FLOW.md) for the complete sequence and the
3 first-interaction modes.

## 1. Install the prerequisites

You need Git, Python 3.11+ and FFmpeg (which provides `ffmpeg` and
`ffprobe`). Git is a hard prerequisite, not an optional extra: the
plugin route below (`/plugin marketplace add ...`) clones the
marketplace with Git, and the repo-clone route needs it too. On a
clean machine (no Git yet) you cannot start from a clone or from the
plugin: run the remote one-command installer first — it installs
Git, Python 3.11+ and FFmpeg via winget, pip-installs ReelForge,
persists PATH and runs the doctor. Requires winget (App Installer from the Microsoft Store, standard
on Windows 11); without it, install Git, Python 3.11+ and FFmpeg
manually first:

```powershell
irm https://raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/v6.4.67/install.ps1 | iex
```

Then reopen PowerShell and Claude Code Desktop so both see the new
PATH, and only then clone the repo or add the plugin marketplace.

If you already have this clone (so Git is present), the setup script
checks Git/Python/FFmpeg first and installs only with your explicit
`-Install` flag:

```powershell
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
```

`-Install` uses winget to install whatever is missing (`Git.Git`,
`Python.Python.3.12`, `Gyan.FFmpeg`), creates
`.venv`, installs ReelForge into it (trying the `[transcribe]` extra,
falling back to the core package with a warning) and runs
`reelforge doctor`. Note the PATH consequence: the CLI then lives at
`.venv\Scripts\reelforge.exe` and is **not** on your PATH, while the
plugin commands and the MCP server call plain `reelforge`. Either add
this folder's `.venv\Scripts` to your user PATH, or also run the
one-command `install.ps1` from the repo root (pip `--user` plus
persistent PATH) — then reopen Claude Code Desktop.

**Important:** after installing, close and reopen Claude Code Desktop.
Windows apps inherit PATH at launch; a Claude session opened before the
install will not see FFmpeg.

## 2. Open the project in Claude Code Desktop

Two ways in — pick one:

- **Plugin (recommended):** Git must already be installed (step 1 —
  on a clean machine, the remote `install.ps1` above brings it
  before you touch the plugin). In Claude Code Desktop, run
  `/plugin marketplace add rogerpimenteladv/reelforge-claude-code`,
  then `/plugin install reelforge-claude-code@reelforge`. Plugin
  commands are namespaced: `/reelforge-claude-code:doctor`,
  `/reelforge-claude-code:edit-video`, and so on. The plugin does not
  embed the CLI/MCP engine: if you did not run the one-command
  installer above, also run `pip install reelforge-claude-code==6.4.67`
  (pinned to match the plugin; an unpinned install risks CLI/plugin
  skew; with Python 3.11+ and FFmpeg on PATH) so the plugin commands and
  the MCP server have the `reelforge` binary to call, then reopen
  Claude Code Desktop.
- **Repo clone, no plugin:** open this repository folder. Claude Code
  reads `CLAUDE.md`, the 6 skills in `.claude/skills/`, the 15 slash
  commands in `.claude/commands/` and the 6 agents in
  `.claude/agents/` automatically, and the commands take their short
  forms (`/edit-video`, `/captions`, …). There is no short `/doctor`
  for ReelForge in this mode — plain `/doctor` is Claude Code's
  built-in; run `reelforge doctor` in the terminal instead.

## 3. Edit a video by prompt

1. Create the working folders if they do not exist yet
   (`New-Item -ItemType Directory -Force input, work, output | Out-Null`
   in PowerShell, from the project root), then put your recording in
   `input\` (for example `input\source.mp4`).
2. Confirm the machine is ready once: with the plugin,
   `/reelforge-claude-code:doctor`; in a clone without the plugin,
   `reelforge doctor` in the terminal (plain `/doctor` is Claude
   Code's built-in, not ReelForge).
3. Run (plugin form shown; in a clone without the plugin the short
   form is `/edit-video`):

   ```text
   /reelforge-claude-code:edit-video reels — cinematic gold captions, tight pause cuts,
   show me the plan before rendering, never cover my face.
   ```

4. Claude probes the file, extracts audio, transcribes with word
   timings, builds `work\edl.json`, shows you how much pause time will
   be removed, generates captions remapped onto the edited timeline,
   previews frames, renders `output\final.mp4` and verifies it with
   ffprobe.

## 4. Review like code

- `work\edl.json` — every cut, as numbers. Edit and re-render.
- `work\captions.ass` — every caption card and highlight.
- `--dry-run` on the FFmpeg-rendering actions (render, batch,
  broll render, mix render/sfx, tracking render, cinema render,
  extract-audio) — the exact FFmpeg command, e.g.
  `reelforge render ... --dry-run`; other dry-run actions print
  JSON, a message or the plan (broll scan/plan, tracking
  plan/detect, cinema plan/player); preview/approval extract
  frames directly.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `ffmpeg was not found on PATH` | Run setup with `-Install`, then reopen Claude Code Desktop |
| PowerShell refuses the script | Use `-ExecutionPolicy Bypass` as shown above |
| Captions out of sync after cuts | Regenerate with `reelforge captions work/transcript.json --edl work/edl.json -o work/captions.ass` |
| Face covered by captions | Preview frames first; switch caption style (margins are fixed per style) or edit the MarginV field in the Style line of work/captions.ass and re-render |
| Path with spaces/accents fails | Quote paths in PowerShell; ReelForge itself uses `pathlib` throughout |

## Privacy

By default the ReelForge pipeline runs locally: your video, transcript
and renders stay in the project folder, and `.gitignore` keeps media
out of Git. ReelForge uploads or posts nothing unless you explicitly
choose an optional cloud provider (e.g. ElevenLabs voice) or open a
generated page that loads a CDN library (Three.js scenes). ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.
