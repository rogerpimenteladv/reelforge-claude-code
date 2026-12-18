# Voice-clone studio

ReelForge is the production layer around real voice models: consent,
sample QA, script segmentation, exact provider commands/payloads and
synthetic-media disclosure. The model itself is your choice of local
(XTTS, F5-TTS, OpenVoice) or cloud (ElevenLabs) — media stays local with
the local providers.

## Non-negotiable order

1. **Consent first.** `reelforge voice consent --speaker "Você" --owner "Você"
   --purpose "conteúdo educativo" --sample input/voz.wav -o work/consent.json`
   Never clone a third party without documented authorization.
2. **Sample QA.** `reelforge voice qa --sample input/voz.wav` — 16-bit PCM WAV,
   30–120s of clean speech, no clipping, low silence ratio.
3. **Plan.** `reelforge voice plan --provider xtts --sample input/voz.wav
   --script work/roteiro.txt -o work/voice-plan.json` gives exact commands
   per chunk; ElevenLabs gives API payloads (key only in
   `ELEVENLABS_API_KEY`, never in chat or Git).
4. **Synthesize + join**, then mix under the edit and re-caption.
5. **Label it.** Use the disclosure text from the consent manifest and the
   platform's AI label where required.

## Providers

| Provider | Kind | Notes |
|---|---|---|
| Coqui XTTS v2 | local | Zero-shot from ~6s; check model license for commercial use |
| F5-TTS | local | Strong PT-BR community models; reference-audio cloning |
| OpenVoice | local | Tone-color conversion over a base TTS |
| ElevenLabs | cloud | Instant/professional cloning; paid; rights + disclosure rules apply |

Quality truth: clone fidelity depends on the model, the sample and the
language. ReelForge guarantees the workflow, consent and QA — not that a
clone is indistinguishable from the person, and it must never be used to
impersonate anyone.
