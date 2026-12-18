# Contributing to ReelForge

Thanks for helping make code-only video editing better. ReelForge is a
small, dependency-free Python project; contributions of every size are
welcome.

## Ground rules

- Python 3.11+, standard library only in `src/reelforge/`.
- Every behavior change ships with a test in `tests/`.
- Windows and macOS are first-class platforms: paths with spaces and
  accents, PowerShell/shell examples, and PATH behavior all matter.
- Honest docs: if a feature does not work yet, it goes in
  `docs/ROADMAP.md`, not the README.
- Never commit media files, transcripts with personal data, or secrets.

## Development setup

```powershell
git clone https://github.com/rogerpimenteladv/reelforge-claude-code.git
cd reelforge-claude-code
powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On Linux/macOS: `python3 -m venv .venv && .venv/bin/pip install -e .`
with FFmpeg installed from your package manager.

## Good first contributions

- New caption styles or platform presets
- Transcription adapters (faster-whisper, whisper.cpp, cloud APIs)
- Windows/macOS edge cases and installer (PowerShell/shell) improvements
- Docs, examples and translations

## Pull requests

Keep them focused, describe the user-visible change, and make sure CI
is green on Windows, macOS and Ubuntu. By contributing you agree your work is
licensed under the MIT License.
