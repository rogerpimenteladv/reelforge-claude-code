---
name: voice-cloning
allowed-tools: Bash(reelforge voice:*), PowerShell(reelforge voice:*), Bash(reelforge probe:*), PowerShell(reelforge probe:*), Read(input/**), Read(work/**), Read(output/**)
description: Clone the user's voice with consent using VoiceStudio/Qwen3-TTS class engines, QA in Portuguese, AI label. Use in mode 1.
---

# Voice cloning

1. Consent manifest first:
   `reelforge voice consent --speaker "<name>" --owner "<name>"
   --purpose "<purpose>" --sample work/voice-sample.wav
   -o work/consent.json`, then sample QA:
   `reelforge voice qa --sample work/voice-sample.wav`
   (both fail without those flags — never run them bare).
2. Engine: VoiceStudio (AGPL, external tool) or local TTS; segment narration naturally.
3. Verify intelligibility word by word; similarity is judged by the user listening.
4. Remind about the platform AI label before posting. Never clone third parties without documented authorization.
