# Voice-clone studio

ReelForge is the production layer around real voice models: consent,
sample QA, script segmentation, exact provider commands/payloads and
synthetic-media disclosure. The model itself is your choice of local
(XTTS, F5-TTS, OpenVoice) or cloud (ElevenLabs) — with the local
providers ReelForge itself sends media nowhere. ReelForge itself uploads nothing; note the agent app is separate — whatever you share with Claude Code/Codex, or files the agent reads in the session, is processed by that app's provider (Anthropic/OpenAI) under its terms, so a local pipeline does not mean the agent provider sees nothing.

## Non-negotiable order

1. **Consent first.** `reelforge voice consent --speaker "Você" --owner "Você"
   --purpose "conteúdo educativo" --sample input/voz.wav -o work/consent.json`
   Never clone a third party without documented authorization.
2. **Sample QA.** `reelforge voice qa --sample input/voz.wav` — 16-bit PCM WAV,
   minimum 6s to pass QA (record 30–120s of clean speech — that range is the recommendation, not a gate), sample rate at least 16 kHz, no clipping, low silence ratio, and RMS at least 0.03 (below that QA fails with "signal too quiet; move closer to the microphone").
3. **Plan.** `reelforge voice plan --provider xtts --purpose "conteúdo educativo"
   --sample input/voz.wav --consent work/consent.json --script work/roteiro.txt
   -o work/voice-plan.json` gives exact commands. The plan `--purpose`
   must match the consent manifest exactly, a `--provider` recorded
   at consent time (`voice consent --provider …`) binds the plan to
   that provider, and a cloud provider (ElevenLabs) additionally
   requires consent recorded with `--allow-cloud` — the script text
   leaves the machine, so local-only consent never authorizes it.
   Local providers give exact commands per chunk; ElevenLabs gives
   API payloads (key only in
   `ELEVENLABS_API_KEY`, never in chat or Git).
4. **Synthesize + join**, then mix under the edit and re-caption.
5. **Label it.** Use the disclosure text from the consent manifest and the
   platform's AI label where required.

## Providers

| Provider | Kind | Notes |
|---|---|---|
| Coqui XTTS v2 | local | Zero-shot from ~6s; check model license for commercial use |
| F5-TTS | local | Strong PT-BR community models; reference-audio cloning; WARNING: the F5TTS_v1_Base weights are CC-BY-NC-4.0 (non-commercial) — do not use them for commercial work |
| OpenVoice | local | Tone-color conversion over a base TTS |
| ElevenLabs | cloud | Instant/professional cloning; paid; rights + disclosure rules apply |

## OpenVoice converter template

OpenVoice is not a TTS and ReelForge does not bundle it: it converts
the *tone color* of speech a base TTS already synthesized, using your
consented reference sample. `reelforge voice plan --provider openvoice --purpose "conteúdo educativo"
--sample input/voz.wav --consent work/consent.json --script work/roteiro.txt -o work/voice-plan.json`
therefore emits a two-step plan per chunk — (1) synthesize base speech
with a TTS of your choice, (2) convert tone color with OpenVoice.
Step 2 is yours to run; the template below is the converter script
that plan points to. Adapt paths, and check the upstream OpenVoice
repo for the current API, checkpoint download and license before use.

What you must provide (none of this ships with ReelForge):

- Python environment with OpenVoice installed from the upstream
  OpenVoice repo (the plan's install hint warns the PyPI name is
  not verified as the same project — do not `pip install
  openvoice` blindly) plus its dependencies (e.g. PyTorch).
- OpenVoice checkpoints downloaded from upstream (converter config +
  weights, e.g. `checkpoints_v2/converter/`).
- A base TTS that writes one WAV per script chunk (any engine you
  have rights to use), and the consented reference sample that passed
  `reelforge voice qa`.

```python
#!/usr/bin/env python3
"""Convert base-TTS chunks to the reference tone color with OpenVoice.

Usage (single line; py on Windows, python3 on Mac/Linux):
  py openvoice_convert.py --reference input/voz.wav --converter-dir checkpoints_v2/converter --base-dir work/base --out-dir work
Expects work/base/voice-000.wav, voice-001.wav, ... (one per chunk,
as named in work/voice-plan.json) and writes the converted files as
work/voice-000.wav, work/voice-001.wav, ... — the exact paths the
plan's join_command reads (work/voice-list.txt lists voice-000.wav,
... relative to work/). Template only: verify class/function
names against the OpenVoice version you installed.
"""
import argparse
from pathlib import Path

from openvoice import se_extractor
from openvoice.api import ToneColorConverter


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True, help="consented reference WAV")
    ap.add_argument("--converter-dir", required=True,
                    help="folder with config.json + checkpoint.pth")
    ap.add_argument("--base-dir", default="work/base")
    ap.add_argument("--out-dir", default="work")
    ap.add_argument("--device", default="cpu")  # or "cuda" if available
    args = ap.parse_args()

    converter = ToneColorConverter(
        f"{args.converter_dir}/config.json", device=args.device)
    converter.load_ckpt(f"{args.converter_dir}/checkpoint.pth")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    se_dir = out_dir / "se"
    se_dir.mkdir(parents=True, exist_ok=True)

    # Speaker embedding of the target (reference) voice, extracted once.
    target_se, _ = se_extractor.get_se(
        args.reference, converter, target_dir=str(se_dir), vad=False)

    for base_wav in sorted(Path(args.base_dir).glob("voice-*.wav")):
        source_se, _ = se_extractor.get_se(
            str(base_wav), converter, target_dir=str(se_dir), vad=False)
        converter.convert(
            audio_src_path=str(base_wav),
            src_se=source_se,
            tgt_se=target_se,
            output_path=str(out_dir / base_wav.name),
            message="@ReelForge",  # watermark message, per upstream
        )
        print("converted", base_wav.name)


if __name__ == "__main__":
    main()
```

Then join the converted chunks in plan order with the plan's
join_command (FFmpeg concat over work/voice-list.txt),
mix under the edit, re-caption, and label the result as synthetic —
same consent and disclosure rules as every other provider. If the
upstream API differs in your installed version, fix the template to
match upstream; ReelForge does not vendor or patch OpenVoice.

Quality truth: clone fidelity depends on the model, the sample and the
language. ReelForge provides the workflow and QA tooling; consent is
enforced by the CLI — `voice plan` requires `--consent
<manifest.json>` and validates it against the sample and scope,
refusing to emit a plan without a valid manifest (the manifest is
a record the speaker/owner create, not a cryptographic proof). ReelForge does not guarantee that a
clone is indistinguishable from the person, and it must never be used to
impersonate anyone.
