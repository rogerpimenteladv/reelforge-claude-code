"""Music/SFX mixing: sidechain ducking, cue placement, synthetic SFX.

The voice is the sidechain key: music automatically ducks under speech
and returns in pauses. SFX cues come from the studio cue sheet and are
placed with sample-accurate delays. Built-in SFX can be synthesized with
FFmpeg so a project needs no sample pack to start.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path
from typing import Any

def _safe(path: str | Path) -> str:
    text = str(path)
    return "./" + text if text.startswith("-") else text


SFX_RECIPES = {
    "whoosh": "anoisesrc=d=0.45:c=pink:a=0.5,bandpass=f=900:w=1400,afade=t=in:d=0.12,afade=t=out:st=0.25:d=0.2",
    "pop": "sine=frequency=520:d=0.09,afade=t=out:st=0.03:d=0.06",
    "hit": "sine=frequency=64:d=0.5,afade=t=out:st=0.08:d=0.42,volume=1.6",
    "tick": "sine=frequency=1400:d=0.035,afade=t=out:st=0.01:d=0.025",
    "riser": "anoisesrc=d=1.2:c=white:a=0.25,highpass=f=400,afade=t=in:d=1.1,afade=t=out:st=1.1:d=0.1",
    "chime": "sine=frequency=1180:d=0.6,afade=t=out:st=0.1:d=0.5",
}


def synth_sfx_command(kind: str, output: str | Path) -> list[str]:
    if kind not in SFX_RECIPES:
        raise ValueError(f"unknown sfx {kind!r}; choose from {sorted(SFX_RECIPES)}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    return [ffmpeg, "-hide_banner", "-y", "-f", "lavfi", "-i", SFX_RECIPES[kind],
            "-ar", "48000", _safe(output)]


def cue_sheet_from_studio(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Map studio scene SFX cues to concrete synth kinds + timestamps."""
    mapping = [
        ("whoosh", "whoosh"), ("sub hit", "hit"), ("pop", "pop"),
        ("tick", "tick"), ("pulse", "hit"), ("riser", "riser"),
        ("chime", "chime"),
    ]
    cues = []
    for scene in plan.get("scenes", []):
        label = str(scene.get("sfx", "")).lower()
        for needle, kind in mapping:
            if needle in label:
                cues.append({"at": scene["start"], "kind": kind,
                             "scene": scene["index"], "label": scene["sfx"]})
                break
    return cues


def build_mix_command(video: str | Path, output: str | Path, *,
                      music: str | Path | None = None,
                      cues: list[dict[str, Any]] | None = None,
                      sfx_dir: str | Path = "assets/sfx",
                      music_volume: float = 0.32,
                      duck_threshold: float = 0.03,
                      duck_ratio: float = 8.0,
                      has_audio: bool = True,
                      duration: float | None = None) -> list[str]:
    """FFmpeg command: voice + ducked music + placed SFX, loudnormed."""
    for name, value, rule in (
            ("music_volume", music_volume, lambda v: v >= 0),
            ("duck_threshold", duck_threshold, lambda v: v >= 0),
            ("duck_ratio", duck_ratio, lambda v: v >= 1)):
        if not math.isfinite(value) or not rule(value):
            raise ValueError(f"{name} must be finite and in range: {value!r}")
    if duration is not None and (not math.isfinite(duration) or duration <= 0):
        raise ValueError(f"duration must be finite and > 0: {duration!r}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    command = [ffmpeg, "-hide_banner", "-y", "-i", _safe(video)]
    inputs = 1
    music_index = None
    if music:
        command += ["-stream_loop", "-1", "-i", _safe(music)]
        music_index = inputs
        inputs += 1
    cue_indexes: list[tuple[int, dict[str, Any]]] = []
    for cue in cues or []:
        path = cue.get("path") or str(Path(sfx_dir) / f"{cue['kind']}.wav")
        command += ["-i", _safe(path)]
        cue_indexes.append((inputs, cue))
        inputs += 1

    if has_audio:
        if music:
            parts = ["[0:a]aresample=48000,asplit=2[voice][key]"]
        else:
            parts = ["[0:a]aresample=48000[voice]"]
        mix_labels = ["[voice]"]
    else:
        # Silent base video (screen recording / B-roll): no voice to duck
        # under, so music/SFX play at full level.
        parts = []
        mix_labels = []
    if music_index is not None:
        parts.append(
            f"[{music_index}:a]aresample=48000,volume={music_volume}[musicraw]")
        if has_audio:
            parts.append(
                f"[musicraw][key]sidechaincompress=threshold={duck_threshold}:"
                f"ratio={duck_ratio}:attack=40:release=420:makeup=1[ducked]")
            mix_labels.append("[ducked]")
        else:
            parts.append("[musicraw]anull[ducked]")
            mix_labels.append("[ducked]")
    for index, cue in cue_indexes:
        at, gain = float(cue["at"]), float(cue.get("gain", 0.8))
        if not math.isfinite(at) or at < 0 or not math.isfinite(gain) or gain < 0:
            raise ValueError(f"invalid SFX cue (at/gain): {cue!r}")
        delay_ms = int(at * 1000)
        parts.append(
            f"[{index}:a]aresample=48000,volume={gain},"
            f"adelay={delay_ms}|{delay_ms}[sfx{index}]")
        mix_labels.append(f"[sfx{index}]")
    if not mix_labels:
        raise ValueError(
            "mix needs audio: the base video is silent and no --music "
            "or studio SFX cues were given")
    if len(mix_labels) == 1:
        parts.append(f"{mix_labels[0]}loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    else:
        parts.append(
            "".join(mix_labels)
            + f"amix=inputs={len(mix_labels)}:"
            + ("duration=first" if has_audio else "duration=longest")
            + ":normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    graph = ";".join(parts)
    if not has_audio:
        # Looping music must never outlive the (silent) base video.
        command += ["-shortest"] if duration is None else ["-t", f"{duration:.3f}"]
    command += ["-filter_complex", graph, "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", _safe(output)]
    return command
