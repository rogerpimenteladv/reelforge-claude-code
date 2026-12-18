"""Voice-clone studio: consent, sample QA and provider adapters.

ReelForge does not pretend a stdlib script *is* a voice model. It provides
the production layer around real models — consent manifest, sample quality
checks, script segmentation, exact local/cloud commands and payloads, and
synthetic-media disclosure — so Claude Code can run the whole workflow
without ever cloning a voice without documented permission.
"""

from __future__ import annotations

import json
import math
import os
import re
import shlex
import subprocess
import struct
import wave
from pathlib import Path
from typing import Any

def _powershell_quote(command) -> str:
    """Paste-safe for PowerShell: single quotes, '' escapes an apostrophe.

    list2cmdline is cmd.exe quoting: in PowerShell "$(...)" and "$HOME"
    inside double quotes would execute/expand when pasted.
    """
    parts = []
    for arg in command:
        arg = str(arg)
        if arg and not any(c in arg for c in " \t'\"") and not arg.startswith("-"):
            parts.append(arg)
        elif arg.startswith("-") and " " not in arg and "'" not in arg:
            parts.append(arg)
        else:
            parts.append("'" + arg.replace("'", "''") + "'")
    return " ".join(parts)

PROVIDERS = {
    "xtts": {
        "kind": "local",
        "name": "Coqui XTTS v2",
        "install": "pip install TTS",
        "notes": "Zero-shot cloning from ~6s of clean speech; check model license for commercial use.",
    },
    "f5": {
        "kind": "local",
        "name": "F5-TTS",
        "install": "pip install f5-tts",
        "notes": "Flow-matching TTS with reference-audio cloning; strong PT-BR community models.",
    },
    "openvoice": {
        "kind": "local",
        "name": "OpenVoice",
        "install": "pip install openvoice (see upstream repo)",
        "notes": "Tone-color conversion on top of a base TTS voice.",
    },
    "elevenlabs": {
        "kind": "cloud",
        "name": "ElevenLabs",
        "install": "API key in ELEVENLABS_API_KEY (never commit it)",
        "notes": "Instant/professional cloning; paid plans; verify rights and disclosure rules.",
    },
}


def consent_manifest(*, speaker: str, owner: str, purpose: str,
                     sample: str, commercial: bool = False) -> dict[str, Any]:
    """A consent record that must exist before any clone is generated."""
    if not speaker.strip() or not owner.strip() or not purpose.strip():
        raise ValueError("speaker, owner and purpose are required for voice consent")
    if not sample.strip():
        raise ValueError("a reference sample path is required for voice consent")
    return {
        "version": 1,
        "speaker": speaker,
        "authorized_by": owner,
        "purpose": purpose,
        "commercial_use": commercial,
        "reference_sample": sample,
        "rules": [
            "Clone only the named speaker, only for the stated purpose.",
            "Label synthetic speech where the platform requires an AI label.",
            "Never use the clone to impersonate, deceive or sign anything.",
            "Delete the voice model if the speaker revokes consent.",
        ],
        "disclosure_text": (
            "Narração gerada com clone de voz autorizado do próprio autor."
        ),
    }


def analyze_wav_sample(path: str | Path) -> dict[str, Any]:
    """Quality-check a WAV reference sample with the standard library."""
    with wave.open(str(path), "rb") as handle:
        channels, width, rate, frames = (
            handle.getnchannels(), handle.getsampwidth(),
            handle.getframerate(), handle.getnframes(),
        )
        raw = handle.readframes(frames)
    if width != 2:
        raise ValueError("reference sample must be 16-bit PCM WAV")
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    mono = samples[::channels] if channels > 1 else samples
    if not mono:
        raise ValueError("empty audio sample")
    peak = max(abs(s) for s in mono) / 32768
    rms = math.sqrt(sum(s * s for s in mono) / len(mono)) / 32768
    clipped = sum(1 for s in mono if abs(s) >= 32760) / len(mono)
    silent = sum(1 for s in mono if abs(s) < 328) / len(mono)
    duration = frames / rate
    issues = []
    if duration < 6:
        issues.append("sample shorter than 6s; record 30-120s of clean speech")
    if peak > 0.98 or clipped > 0.001:
        issues.append("clipping detected; lower input gain and re-record")
    if rms < 0.03:
        issues.append("signal too quiet; move closer to the microphone")
    if silent > 0.45:
        issues.append("too much silence; trim pauses from the reference")
    if rate < 16000:
        issues.append("sample rate below 16 kHz")
    return {
        "path": str(path), "duration": round(duration, 3), "sample_rate": rate,
        "channels": channels, "peak": round(peak, 4), "rms": round(rms, 4),
        "clipped_ratio": round(clipped, 5), "silence_ratio": round(silent, 4),
        "ready": not issues, "issues": issues,
    }


def segment_script(text: str, *, max_chars: int = 240) -> list[dict[str, Any]]:
    """Split narration into TTS-sized chunks on sentence boundaries."""
    if not text.strip():
        raise ValueError("script is empty")
    sentences = []
    for raw in re.split(r"(?<=[.!?…])\s+", text.strip()):
        while len(raw) > max_chars:  # hard-split unpunctuated runs
            cut = raw.rfind(" ", 0, max_chars + 1)
            if cut <= 0:
                cut = max_chars
            sentences.append(raw[:cut].strip())
            raw = raw[cut:].strip()
        if raw:
            sentences.append(raw)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if not sentence:
            continue
        if len(current) + len(sentence) + 1 > max_chars and current:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return [
        {"index": i, "text": chunk, "chars": len(chunk),
         "estimated_seconds": round(len(chunk) / 14.5, 1)}
        for i, chunk in enumerate(chunks)
    ]


def provider_plan(provider: str, *, sample: str, script: str,
                  output: str = "output/voice.wav", language: str = "pt") -> dict[str, Any]:
    """Exact commands/payloads to synthesize ``script`` in the cloned voice."""
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}; choose from {sorted(PROVIDERS)}")
    if not sample.strip():
        raise ValueError("voice plan needs a non-empty --sample reference path")
    info = PROVIDERS[provider]
    chunks = segment_script(script)
    plan: dict[str, Any] = {
        "provider": provider, **info, "sample": sample, "language": language,
        "output": output, "chunks": chunks,
        "requires_consent_manifest": True,
    }
    quote = (_powershell_quote if os.name == "nt" else shlex.join)
    if provider == "xtts":
        plan["commands"] = [
            quote(["tts", "--model_name",
                   "tts_models/multilingual/multi-dataset/xtts_v2",
                   "--speaker_wav", sample, "--language_idx", language,
                   "--text", chunk["text"],
                   "--out_path", f"work/voice-{chunk['index']:03d}.wav"])
            for chunk in chunks
        ]
    elif provider == "f5":
        plan["commands"] = [
            quote(["f5-tts_infer-cli", "--model", "F5TTS_v1_Base",
                   "--ref_audio", sample, "--ref_text", "",
                   "--gen_text", chunk["text"], "--output_dir", "work",
                   "--output_file", f"voice-{chunk['index']:03d}.wav"])
            for chunk in chunks
        ]
    elif provider == "openvoice":
        plan["commands"] = [
            "# 1) synthesize base speech with your TTS of choice, then:",
            f"# 2) convert tone color with OpenVoice using reference {sample}",
            "# See docs/VOICE.md for the converter script template.",
        ]
    else:  # elevenlabs
        plan["api"] = {
            "endpoint": "POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            "headers": {"xi-api-key": "$ELEVENLABS_API_KEY",
                        "Content-Type": "application/json"},
            "payloads": [
                {"text": chunk["text"], "model_id": "eleven_multilingual_v2",
                 "voice_settings": {"stability": 0.55, "similarity_boost": 0.85,
                                    "style": 0.25, "use_speaker_boost": True}}
                for chunk in chunks
            ],
        }
    quote = (_powershell_quote if os.name == "nt" else shlex.join)
    plan["join_list_file"] = "work/voice-list.txt"
    plan["join_list_content"] = "".join(
        f"file 'voice-{chunk['index']:03d}.wav'\n" for chunk in chunks)
    plan["join_command"] = quote(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
         "-i", "work/voice-list.txt", "-c", "copy", output])
    return plan


def dubbing_plan(words_text: str, *, target_language: str) -> dict[str, Any]:
    """Checklist + segmentation for dubbing a narration into another language."""
    return {
        "target_language": target_language,
        "steps": [
            "Transcribe with word timings (reelforge transcribe).",
            "Translate preserving numbers, names and legal terms; human-review.",
            "Synthesize with the consented voice clone (reelforge voice plan).",
            "Time-stretch segments to the original phrase boundaries (atempo).",
            "Re-caption in the target language; label synthetic voice.",
            "QA lip-sync tolerance: phrase starts within 120 ms of original.",
        ],
        "source_chunks": segment_script(words_text),
    }


def dump_plan(plan: dict[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                      encoding="utf-8")
    return target
