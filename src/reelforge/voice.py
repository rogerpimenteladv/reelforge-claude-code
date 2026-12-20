"""Voice-clone studio: consent, sample QA and provider adapters.

ReelForge does not pretend a stdlib script *is* a voice model. It provides
the production layer around real models — consent manifest, sample quality
checks, script segmentation, exact local/cloud commands and payloads, and
synthetic-media disclosure — so Claude Code can run the whole workflow
without ever cloning a voice without documented permission.
"""

from __future__ import annotations

import errno
import json
import math
import os
import re
import shlex
import stat
import sys
import unicodedata
import wave
from array import array
from collections import Counter
from pathlib import Path
from typing import Any

# No "," or "@" in the allowlist: in PowerShell a bare comma builds an
# array argument and a leading @ starts splatting/array literals, so a
# token like "a,b" or "@file" must be single-quoted, never raw.
_PS_SAFE = re.compile(r"^[A-Za-z0-9_%+=:./\\-]+$")


_CTRL_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f"
    r"\u2028\u2029\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff]")


def _reject_controls(value: str, label: str) -> None:
    if _CTRL_RE.search(value):
        raise ValueError(
            f"{label} contains control/bidi characters that would "
            "break paste-safety (terminal escapes); remove them")


def _powershell_quote(command) -> str:
    """Paste-safe for PowerShell: allowlist raw, else single quotes.

    Only inert tokens (paths/flags/numbers) stay unquoted; anything with
    $, `, ;, &, |, (), {}, quotes, spaces or newlines is single-quoted
    ('' escapes an apostrophe), so "$(...)", "$HOME" or "; rm ..." in
    user text can never execute or expand when pasted. list2cmdline is
    cmd.exe quoting and is NOT safe in PowerShell.
    """
    command = list(command)
    parts = []
    for arg in command:
        arg = str(arg)
        _reject_controls(arg, "command argument")
        if arg and _PS_SAFE.match(arg):
            parts.append(arg)
        else:
            parts.append("'" + arg.replace("'", "''") + "'")
    if not parts:
        return ""
    # PowerShell parses a leading quoted string or a path-like token
    # ('C:\tools\tts.exe', '.\tts.exe', './tts') as an expression, not
    # a command invocation: the call operator is required, otherwise
    # the pasted command errors or just echoes the path.
    first_raw = str(command[0]) if command else ""
    if parts[0].startswith("'") or "\\" in first_raw or "/" in first_raw:
        return "& " + " ".join(parts)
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
    if not isinstance(speaker, str) or not isinstance(owner, str) \
            or not isinstance(purpose, str) or not isinstance(sample, str):
        raise ValueError("speaker, owner, purpose and sample must be strings")
    if not isinstance(commercial, bool):
        # "false"/0/1 from a forged caller must not silently become
        # a truthy commercial_use in a consent record.
        raise ValueError(
            f"commercial must be a boolean: {commercial!r}")
    from .core import _require_encodable, require_visible_text, strip_c0
    for _label, _value in (("speaker", speaker), ("owner", owner),
                           ("purpose", purpose), ("sample", sample)):
        _require_encodable(_value, f"consent {_label}")
    if len(sample) > 4096:
        raise ValueError(
            f"sample path too long: {len(sample)} chars (cap 4096)")
    # Control chars (terminal escapes, forged log lines) never belong
    # in a consent record; caps keep the manifest a record, not a blob.
    speaker = " ".join(strip_c0(speaker).split())
    owner = " ".join(strip_c0(owner).split())
    purpose = strip_c0(purpose).strip()
    for label, value, cap in (("speaker", speaker, 200),
                              ("owner", owner, 200),
                              ("purpose", purpose, 1000)):
        if len(value) > cap:
            raise ValueError(
                f"{label} too long: {len(value)} chars (cap {cap})")
    if not speaker or not owner or not purpose:
        raise ValueError("speaker, owner and purpose are required for voice consent")
    # Combining-mark-only names are invisible in the record.
    require_visible_text(speaker, "consent speaker")
    require_visible_text(owner, "consent owner")
    require_visible_text(purpose, "consent purpose")
    if not sample.strip():
        raise ValueError("a reference sample path is required for voice consent")
    from .core import validate_local_path
    validate_local_path(sample, label="voice sample")
    try:
        sample_exists = Path(sample).is_file()
    except OSError:
        sample_exists = False
    return {
        "version": 1,
        "speaker": speaker,
        "authorized_by": owner,
        "purpose": purpose,
        "commercial_use": commercial,
        "reference_sample": sample,
        "sample_exists": sample_exists,
        "warnings": ([] if sample_exists else [
            f"reference sample not found yet: {sample}; record/copy it "
            "before generating any clone"]),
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
    from .core import validate_local_path
    validate_local_path(path, label="voice sample")
    if os.path.islink(path):
        # O_NOFOLLOW does not exist on Windows: without this
        # pre-check a symlinked sample was accepted there.
        raise ValueError(
            "symlink não aceito; passe arquivo real "
            f"(não o link): {path}")
    frames = samples_n = clipped_n = silent_n = 0
    peak = sumsq = 0.0
    sample_sum = 0
    distinct: set[int] = set()
    # Regular file via O_NONBLOCK+fstat: wave.open on a FIFO blocks
    # forever, and stat-then-open races a swap to symlink/FIFO.
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) \
        | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise ValueError(
                "symlink não aceito; passe arquivo real "
                f"(não o link): {path}") from error
        raise ValueError(f"invalid WAV sample: {error}") from error
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(
                f"voice sample is not a regular file: {path}")
        raw_file = os.fdopen(fd, "rb")
        fd = -1
    finally:
        if fd >= 0:
            os.close(fd)
    # wave.open(fileobj) does NOT close a caller-supplied file object
    # (only a path it opened itself): raw_file must be closed on the
    # success path and on every validation error inside the with.
    try:
        try:
            handle_cm = wave.open(raw_file, "rb")
        except (wave.Error, EOFError) as error:
            raise ValueError(f"invalid WAV sample: {error}") from error
        with handle_cm as handle:
            channels, width, rate = (
                handle.getnchannels(), handle.getsampwidth(),
                handle.getframerate(),
            )
            if channels <= 0 or channels > 2:
                raise ValueError(
                    f"reference sample channel count out of range: {channels}")
            if rate <= 0 or rate > 192_000:
                raise ValueError(
                    f"reference sample has an invalid sample rate: {rate}")
            if width != 2:
                raise ValueError("reference sample must be 16-bit PCM WAV")
            # A reference sample is 30-120s of speech; cap QA at 15 min so
            # a multi-GB WAV cannot pin the CLI. Checked by file size first
            # (fast reject), then by frames actually read (forged headers).
            max_frames = rate * 15 * 60
            try:
                # fstat on the opened fd, not Path.stat(): the path
                # could have been swapped after the O_NOFOLLOW open.
                file_size = os.fstat(raw_file.fileno()).st_size
            except OSError:
                file_size = 0
            max_bytes = min(max_frames * channels * width
                            + 1024 * 1024, 256 * 1024 * 1024)
            if file_size > max_bytes:
                raise ValueError(
                    f"reference sample too large: {file_size} bytes "
                    f"(cap 15 min at {rate} Hz/{channels}ch = {max_bytes} "
                    "bytes); trim it to 30-120s of clean speech")
            # Duration/stats come from samples actually read, in chunks: a
            # forged header claiming hours over a tiny file must not pass.
            while True:
                raw = handle.readframes(65536)
                if not raw:
                    break
                usable_bytes = len(raw) - len(raw) % (2 * channels)
                samples = array("h")
                samples.frombytes(raw[:usable_bytes])
                if sys.byteorder == "big":
                    samples.byteswap()
                # ALL channels: a clipped/muted right channel must not hide
                # behind a clean left one. count stays in frames.
                frames += len(samples) // channels
                if frames > max_frames:
                    raise ValueError(
                        "reference sample longer than 15 min "
                        f"({frames / rate:.0f}s at {rate} Hz); trim it to "
                        "30-120s of clean speech")
                # Block statistics over distinct values (<=65536 per chunk,
                # C-accelerated counting) instead of a per-sample loop.
                counts = Counter(samples)
                samples_n += len(samples)
                if counts:
                    peak = max(peak, max(counts), -min(counts))
                distinct.update(counts)
                for value, count in counts.items():
                    sumsq += value * value * count
                    sample_sum += value * count
                    if value >= 32760 or value <= -32760:
                        clipped_n += count
                    if -328 < value < 328:
                        silent_n += count
    finally:
        raw_file.close()
    if not frames:
        raise ValueError("empty audio sample")
    peak /= 32768
    # Denominators are per-sample (all channels), duration per-frame:
    # dividing stereo sums by frames inflated RMS by sqrt(channels) and
    # could push clipped/silence ratios above 1.
    rms = math.sqrt(sumsq / samples_n) / 32768
    clipped = clipped_n / samples_n
    silent = silent_n / samples_n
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
    mean = sample_sum / samples_n / 32768 if samples_n else 0.0
    if duration >= 6 and rms > 0 and peak / rms < 1.8:
        # A pure tone (crest factor ~1.41) passed every level check
        # as a "ready" speech sample; speech crest is far higher.
        issues.append(
            "constant-amplitude tone-like signal (peak/RMS "
            f"{peak / rms:.2f}); record real speech, not a tone")
    if abs(mean) > 0.02 or len(distinct) < 16:
        issues.append(
            "constant/DC signal (no speech variation); re-record "
            "clean speech")
    return {
        "path": str(path), "duration": round(duration, 3), "sample_rate": rate,
        "channels": channels, "peak": round(peak, 4), "rms": round(rms, 4),
        "clipped_ratio": round(clipped, 5), "silence_ratio": round(silent, 4),
        "dc_offset": round(mean, 4), "ready": not issues, "issues": issues,
    }


def segment_script(text: str, *, max_chars: int = 240) -> list[dict[str, Any]]:
    """Split narration into TTS-sized chunks on sentence boundaries."""
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) \
            or not 1 <= max_chars <= 10000:
        raise ValueError(f"max_chars must be an integer 1-10000: {max_chars!r}")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("script is empty")
    if len(text) > 1_000_000:
        raise ValueError(f"script too long: {len(text)} chars (cap 1000000)")
    _reject_controls(text, "script")
    from .core import require_visible_text
    require_visible_text(text, "script")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"script must be encodable text: {error}")
    sentences = []
    for raw in re.split(r"(?<=[.!?…])\s+", text.strip()):
        # Offset hard-split: slicing the remainder each round made
        # a 200k unpunctuated run quadratic.
        pos = 0
        while len(raw) - pos > max_chars:
            cut = raw.rfind(" ", pos, pos + max_chars + 1)
            if cut <= pos:
                cut = pos + max_chars
            piece = raw[pos:cut].strip()
            if piece:
                sentences.append(piece)
            pos = cut
            while pos < len(raw) and raw[pos] == " ":
                pos += 1
        tail = raw[pos:].strip()
        if tail:
            sentences.append(tail)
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


def provider_plan(provider: str, *, sample: str | Path, script: str,
                  output: str | Path = "output/voice.wav",
                  language: str = "pt") -> dict[str, Any]:
    """Exact commands/payloads to synthesize ``script`` in the cloned voice."""
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}; choose from {sorted(PROVIDERS)}")
    if not isinstance(sample, (str, Path)) \
            or not isinstance(output, (str, Path)):
        # str(None) used to become a literal "None" path in the plan.
        raise ValueError(
            f"voice sample/output must be paths: {sample!r} / {output!r}")
    sample = str(sample)
    output = str(output)
    from .core import _require_encodable
    _require_encodable(sample, "voice sample")
    _require_encodable(output, "voice output")
    if isinstance(script, str):
        _require_encodable(script, "voice script")
    if os.path.islink(output):
        # The join runs ffmpeg -y on this path: following a link
        # truncates whatever it points at, like atomic outputs
        # already refuse.
        raise ValueError(
            f"voice output is a symlink: {output}; pass a real "
            "file path (not the link)")
    if Path(output).exists() and not Path(output).is_file():
        raise ValueError(
            f"voice output exists and is not a regular file: "
            f"{output}; choose another output path")
    for _ancestor in Path(output).parents:
        if str(_ancestor) in ("", "."):
            continue
        try:
            _exists = _ancestor.exists()
        except OSError:
            _exists = False
        if _exists and not _ancestor.is_dir():
            raise ValueError(
                f"voice output parent {_ancestor} exists and is "
                "not a directory; the setup mkdir would fail -- "
                "choose another output path")
    if Path("work").exists() and not Path("work").is_dir():
        raise ValueError(
            "work exists and is not a directory; the voice setup "
            "writes chunks under work/ — move it aside first")
    if not sample.strip():
        raise ValueError("voice plan needs a non-empty --sample reference path")
    from .core import validate_local_path, validate_output_extension
    validate_local_path(sample, label="voice sample")
    # Join uses stream copy of WAV chunks: a .mp3/.m4a target would hold
    # WAV data under the wrong extension.
    validate_output_extension(output, {".wav"}, label="voice output")
    if len(sample) > 29_000 or len(output) > 29_000:
        raise ValueError(
            "voice plan command exceeds the Windows command-line "
            "limit (~32767 chars); shorten sample/output paths")
    if not isinstance(language, str) or not re.fullmatch(
            r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", language or ""):
        raise ValueError(
            f"language must be a language code like 'pt' or "
            f"'pt-BR': {language!r}")
    _sample_ext = Path(sample).suffix.lower()
    _allowed_ext = {".wav", ".mp3", ".flac", ".ogg", ".m4a"} \
        if provider in ("f5", "openvoice", "elevenlabs") else {".wav"}
    if _sample_ext not in _allowed_ext:
        raise ValueError(
            f"provider {provider!r} needs a reference sample in "
            f"{sorted(_allowed_ext)}; got {sample!r}")
    _XTTS_LANGS = {"en", "es", "fr", "de", "it", "pt", "pl", "tr",
                   "ru", "nl", "cs", "ar", "zh-cn", "ja", "hu", "ko",
                   "hi"}
    if provider == "xtts":
        _lang_key = language.lower()
        if _lang_key not in _XTTS_LANGS:
            _base = _lang_key.split("-")[0]
            if _base in _XTTS_LANGS:
                language = _base
            else:
                raise ValueError(
                    f"xtts language {language!r} is not supported; "
                    f"choose from {sorted(_XTTS_LANGS)}")
        else:
            language = _lang_key
    if provider != "xtts" and language != "pt":
        # Only XTTS consumes --language; accepting it silently for
        # the other providers promised a control that does nothing.
        raise ValueError(
            f"provider {provider!r} does not take a language "
            f"option (only xtts does); drop --language {language} "
            "or choose xtts")
    info = PROVIDERS[provider]
    chunks = segment_script(script)
    # ElevenLabs default response is MP3: pin the format and name
    # chunks .mp3, joining by re-encode (stream-copying MP3 data
    # named .wav produced a mislabeled join).
    chunk_ext = "mp3" if provider == "elevenlabs" else "wav"
    # Setup/synthesis must never write through a pre-planted
    # symlink in work/ (redirect/Set-Content would truncate the
    # link target, e.g. the reference sample).
    for _p in ["work", "work/voice-list.txt"] + [
            f"work/voice-{c['index']:03d}.{chunk_ext}"
            for c in chunks]:
        if os.path.islink(_p):
            raise ValueError(
                f"{_p} is a symlink; remove it before running the "
                "voice setup (it would redirect writes to its "
                "target)")
        if _p != "work":
            try:
                _exists = Path(_p).exists()
            except OSError:
                _exists = False
            if _exists and not Path(_p).is_file():
                # A directory named work/voice-000.wav / the list
                # file: rm -f / redirect in setup fails on it.
                raise ValueError(
                    f"{_p} exists and is not a regular file; "
                    "remove it before running the voice setup")
    # The join step writes `output` by concatenating work/voice-NNN.wav
    # chunks: an output that IS one of those chunks (or the list file,
    # or the sample) would be overwritten/truncated by its own join.
    # normcase: NTFS/APFS are case-insensitive, so Voice.WAV vs
    # voice.wav is the same file even before it exists. NFC too:
    # APFS/NTFS treat NFC "é" and NFD "e+combining acute" as the
    # same name, so an NFD-spelled output would overwrite an NFC
    # sample (and vice versa) while string-compare saw no clash.
    def _key(path: str) -> str:
        return unicodedata.normalize(
            "NFC", os.path.normcase(
                str(Path(path).resolve()))).casefold()

    _out = _key(output)
    _reserved_paths = [f"work/voice-{c['index']:03d}.{e}"
                       for c in chunks for e in ("wav", "mp3")]
    _reserved_paths += ["work/voice-list.txt", sample]
    _reserved = {_key(path) for path in _reserved_paths}
    if _out in _reserved:
        raise ValueError(
            f"voice output {output!r} collides with a synthesis chunk, "
            "the join list or the sample; choose another output path")
    # Setup deletes stale work/voice-*.wav chunks from earlier runs
    # (see setup_commands): a sample/output living under that exact
    # pattern in ./work would be deleted before synthesis/join, so
    # refuse it up front instead of destroying the reference voice.
    _work_dir = Path("work").resolve()
    for _label, _path in (("sample", sample), ("output", output)):
        _resolved = Path(_path).resolve()
        if _resolved.parent == _work_dir and re.fullmatch(
                r"voice-.*\.(wav|mp3)", _resolved.name, re.IGNORECASE):
            raise ValueError(
                f"voice {_label} {_path!r} matches work/voice-*.wav, "
                "which setup_commands deletes as stale chunks; move "
                "it outside work/ or rename it")
    # Hardlink alias: a different name for the SAME inode as the
    # sample/chunk/list passes every string compare, then the join
    # truncates the sample through its alias. samefile is the only
    # check that sees it (both must exist).
    if Path(output).exists():
        for _path in _reserved_paths:
            try:
                _same = Path(_path).exists() and os.path.samefile(
                    output, _path)
            except OSError:
                _same = False
            if _same:
                raise ValueError(
                    f"voice output {output!r} is the same file "
                    f"(hardlink) as {_path!r}; choose another "
                    "output path")
    try:
        sample_exists = Path(sample).is_file()
    except OSError:
        sample_exists = False
    plan: dict[str, Any] = {
        "provider": provider, **info, "sample": sample, "language": language,
        "output": output, "chunks": chunks,
        # Every chunk's destination, index-aligned with chunks: the
        # join concatenates exactly these files, so each synthesis
        # step (command, converter or API response) must write its
        # chunk here before join_command runs.
        "chunk_outputs": [f"work/voice-{c['index']:03d}.{chunk_ext}"
                          for c in chunks],
        "sample_exists": sample_exists,
        "warnings": ([] if sample_exists else [
            f"reference sample not found yet: {sample}; the commands "
            "below will fail until it exists"]),
        "requires_consent_manifest": True,
    }
    quote = (_powershell_quote if os.name == "nt" else shlex.join)
    if provider == "xtts":
        plan["commands"] = [
            quote(["tts", "--model_name",
                   "tts_models/multilingual/multi-dataset/xtts_v2",
                   "--speaker_wav",
                   "./" + sample if sample.startswith("-") else sample,
                   "--language_idx", language,
                   # --flag=value: a chunk that IS a flag ("-h",
                   # "--out_path=...") must stay text, never become
                   # a TTS option (help exit 0 = false success).
                   f"--text={chunk['text']}",
                   "--out_path", f"work/voice-{chunk['index']:03d}.wav"])
            for chunk in chunks
        ]
    elif provider == "f5":
        plan["commands"] = [
            quote(["f5-tts_infer-cli", "--model", "F5TTS_v1_Base",
                   # Never an empty argument: PowerShell/shlex drop or
                   # mangle "" and F5 then parses the next flag as text.
                   "--ref_audio",
                   "./" + sample if sample.startswith("-") else sample,
                   "--ref_text",
                   "[transcreva aqui o texto exato da amostra]",
                   f"--gen_text={chunk['text']}",
                   "--output_dir", "work",
                   "--output_file", f"voice-{chunk['index']:03d}.wav"])
            for chunk in chunks
        ]
    elif provider == "openvoice":
        plan["commands"] = [
            "# 1) synthesize base speech with your TTS of choice, then:",
            "# 2) convert tone color with OpenVoice using reference "
            + re.sub(r"[\r\n]+", " ", sample),
            # No executable command writes the chunks for OpenVoice,
            # so each chunk's destination is spelled out: without
            # it the join would silently concatenate stale files
            # (setup now deletes those, so a missing destination
            # fails loudly instead of joining an old voice).
            *[
                f"# chunk {chunk['index']}: save the converted audio "
                f"as work/voice-{chunk['index']:03d}.wav"
                for chunk in chunks
            ],
            "# See docs/VOICE.md for the converter script template.",
        ]
    else:  # elevenlabs
        plan["api"] = {
            "endpoint": "POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
            "headers": {"xi-api-key": "$ELEVENLABS_API_KEY",
                        "Content-Type": "application/json"},
            "payloads": [
                {"text": chunk["text"], "model_id": "eleven_multilingual_v2",
                 "voice_settings": {"stability": 0.55, "similarity_boost": 0.85,
                                    "style": 0.25, "use_speaker_boost": True}}
                for chunk in chunks
            ],
            # Payloads stay pure API bodies; where each response
            # must be saved lives beside them, index-aligned, so
            # the join never picks up a stale chunk from a
            # previous run (setup deletes those first).
            "chunk_outputs": plan["chunk_outputs"],
            "save_note": (
                "Save each payload's audio response to the matching "
                "chunk_outputs path (payload i -> chunk_outputs[i]) "
                "before running join_command."),
        }
    quote = (_powershell_quote if os.name == "nt" else shlex.join)
    plan["join_list_file"] = "work/voice-list.txt"
    plan["join_list_content"] = "".join(
        f"file 'voice-{chunk['index']:03d}.{chunk_ext}'\n"
        for chunk in chunks)
    _join_codec = (["-c:a", "pcm_s16le"] if chunk_ext == "mp3"
                   else ["-c", "copy"])
    plan["join_command"] = quote(
        ["ffmpeg", "-nostdin", "-hide_banner", "-y",
         "-f", "concat", "-safe", "0",
         "-i", "work/voice-list.txt", *_join_codec,
         "./" + output if output.startswith("-") else output])
    # Executable from zero: the synthesis commands write work/voice-NNN
    # .wav and join_command reads work/voice-list.txt, but nothing
    # created work/, the output folder or the list file. setup_commands
    # does all three, per platform, with safe quoting, and must run
    # BEFORE commands/join_command.
    output_dir = Path(output.replace("\\", "/")).parent
    dirs = ["work"]
    if str(output_dir) not in ("", "."):
        dirs.append(output_dir.as_posix())

    def _ps_literal(text: str) -> str:
        return "'" + text.replace("'", "''") + "'"

    windows_setup = [
        "New-Item -ItemType Directory -Force -Path "
        + _ps_literal(directory.replace("/", "\\")) + " | Out-Null"
        for directory in dirs
    ]
    # Delete stale chunks from earlier runs BEFORE synthesis: a
    # failed/skipped synthesis (or a provider with no executable
    # command, openvoice/elevenlabs) must never let join_command
    # concatenate an old voice-*.wav as if it were this script.
    # -Include without -Recurse (or a wildcard path) matches NOTHING
    # in PowerShell, so stale chunks survived: one -Filter per ext.
    windows_setup.append(
        "Get-ChildItem -LiteralPath 'work' -Filter 'voice-*.wav' "
        "-File | Remove-Item -Force; "
        "Get-ChildItem -LiteralPath 'work' -Filter 'voice-*.mp3' "
        "-File | Remove-Item -Force; "
        "Remove-Item -LiteralPath 'work\\voice-list.txt' "
        "-Force -ErrorAction SilentlyContinue")
    # Generate the list by count (chunk indexes are 0..n-1): embedding
    # every line would blow the Windows command-line limit on long
    # scripts, and no user text enters either command.
    count = len(chunks)
    windows_setup.append(
        f"0..{count - 1} | ForEach-Object "
        "{ \"file 'voice-{0:d3}." + chunk_ext + "'\" -f $_ } | "
        "Set-Content -LiteralPath 'work\\voice-list.txt' -Encoding ascii")
    posix_setup = ["mkdir -p " + " ".join(shlex.quote(d) for d in dirs)]
    posix_setup.append(
        "find work -maxdepth 1 -type f -name 'voice-*.wav' -delete; "
        "find work -maxdepth 1 \\( -type f -o -type l \\) "
        "\\( -name 'voice-*.wav' -o -name 'voice-*.mp3' \\) "
        "-delete; rm -f work/voice-list.txt")
    posix_setup.append(
        f"i=0; while [ $i -lt {count} ]; do "
        "printf \"file 'voice-%03d." + chunk_ext + "'\\n\" $i; "
        "i=$((i+1)); "
        "done > " + shlex.quote("work/voice-list.txt"))
    plan["setup_commands_by_platform"] = {
        "windows": windows_setup, "posix": posix_setup}
    plan["setup_commands"] = (
        windows_setup if os.name == "nt" else posix_setup)
    plan["setup_note"] = (
        "Run setup_commands first (creates work/ and the output folder, "
        "deletes stale work/voice-*.wav chunks from earlier runs and "
        "writes work/voice-list.txt), then synthesize every chunk to "
        "its chunk_outputs destination, and only then run join_command "
        "(it concatenates exactly chunk_outputs; a missing chunk "
        "fails instead of joining an old recording).")
    # Paste-commands obey the same Windows ceiling as argv builders:
    # a 31k-char sample/output path must fail at plan time, not when
    # pasted into PowerShell on Windows.
    for _cmd in [*plan.get("commands", []), plan["join_command"],
                 *windows_setup, *posix_setup]:
        # Windows counts UTF-16 code units, not code points:
        # an emoji-heavy path passed len() and died at paste.
        try:
            _units = len(_cmd.encode("utf-16-le")) // 2
        except UnicodeEncodeError as error:
            raise ValueError(
                f"voice plan command contains unencodable text: "
                f"{error}")
        if _units > 30_000:
            raise ValueError(
                "voice plan command exceeds the Windows command-line "
                "limit (~32767 chars); shorten sample/output paths")
    return plan


def dubbing_plan(words_text: str, *, target_language: str) -> dict[str, Any]:
    """Checklist + segmentation for dubbing a narration into another language."""
    if not isinstance(target_language, str) or not re.fullmatch(
            r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*",
            target_language or ""):
        raise ValueError(
            f"target_language must be a language code like 'pt' "
            f"or 'pt-BR': {target_language!r}")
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
    # Serialize/validate BEFORE any filesystem side effect: a forged
    # plan (NaN, unserializable) must not leave a freshly created
    # directory tree behind. atomic_write_text creates the parent.
    if not isinstance(plan, dict):
        raise ValueError(f"voice plan must be an object: {plan!r}")
    try:
        content = json.dumps(plan, ensure_ascii=False, indent=2,
                             allow_nan=False) + "\n"
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError(f"voice plan is not JSON-serializable: {error}") from error
    try:
        content.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(
            f"voice plan contains unencodable text: {error}") from error
    from .core import atomic_write_text, validate_local_path
    validate_local_path(path, label="voice plan output")
    target = Path(path)
    atomic_write_text(content, target)
    return target
