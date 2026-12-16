# Roadmap

ReelForge v0.1.0 ships the core pipeline: probe, pause-cut planning,
word-highlighted captions, platform presets, FFmpeg render and
verification, operated from Claude Code Desktop on Windows.

Planned, in rough order — none of this exists yet:

- [ ] Automatic local transcription adapter (faster-whisper) so
      `reelforge transcribe` closes the loop without manual steps
- [ ] Preview-frame extraction command with safe-zone overlay for
      caption/face checks before rendering
- [ ] Title cards and lower thirds as ASS/overlay templates
- [ ] Punch-in zooms on emphasis words, driven by the transcript
- [ ] B-roll and multi-clip timelines in the EDL format
- [ ] HyperFrames composition export for motion-graphics-heavy edits
- [ ] Batch mode: one preset applied to a folder of recordings
- [ ] Caption style gallery with rendered previews
- [ ] PyPI release and a signed Windows installer path

Contributions toward any of these are welcome; open an issue first so
the design stays coherent.
