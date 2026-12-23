"""Music/SFX mixing: sidechain ducking, cue placement, synthetic SFX.

The voice is the sidechain key: music automatically ducks under speech
and returns in pauses. SFX cues come from the studio cue sheet and are
placed with sample-accurate delays. Built-in SFX can be synthesized with
FFmpeg so a project needs no sample pack to start.
"""

from __future__ import annotations

import math
import os
import re
import shutil
from pathlib import Path
from typing import Any

from .core import _short_repr


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False

def _cue_path(sfx_dir: str | Path, kind: str) -> str:
    # Backslash is a separator only on Windows: on POSIX a legal
    # directory named a\b must stay a\b (the CLI synthesizes the
    # cue there), not fold to a/b -- a different file, and the
    # distinct-output guard would miss truncating the real cue.
    text = str(Path(sfx_dir) / f"{kind}.wav")
    return text.replace("\\", "/") if os.name == "nt" else text


def _safe(path: str | Path) -> str:
    from .core import validate_local_path
    text = validate_local_path(path)
    return "./" + text if text.startswith("-") else text


def _number(name: str, value: Any, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not _finite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low}-{high}: {_short_repr(value)}")
    return float(value)


SFX_RECIPES = {
    # width_type=o w=2 (2 octaves): the Hz width w=1400 at f=900
    # crushed pink noise to -63dB mean -- the studio opening SFX
    # was inaudible under the voice (measured; now ~-31/-16dB).
    "whoosh": "anoisesrc=d=0.45:c=pink:a=0.5,bandpass=f=900:width_type=o:w=2,afade=t=in:d=0.12,afade=t=out:st=0.25:d=0.2",
    "pop": "sine=frequency=520:d=0.09,afade=t=out:st=0.03:d=0.06",
    "hit": "sine=frequency=64:d=0.5,afade=t=out:st=0.08:d=0.42,volume=1.6",
    "tick": "sine=frequency=1400:d=0.035,afade=t=out:st=0.01:d=0.025",
    "riser": "anoisesrc=d=1.2:c=white:a=0.25,highpass=f=400,afade=t=in:d=1.1,afade=t=out:st=1.1:d=0.1",
    "chime": "sine=frequency=1180:d=0.6,afade=t=out:st=0.1:d=0.5",
}


def synth_sfx_command(kind: str, output: str | Path) -> list[str]:
    if not isinstance(kind, str) or kind not in SFX_RECIPES:
        raise ValueError(f"unknown sfx {_short_repr(kind)}; choose from {sorted(SFX_RECIPES)}")
    from .core import validate_output_extension
    validate_output_extension(output, {".wav", ".mp3", ".m4a", ".ogg", ".flac"},
                              label="sfx output")
    from .core import symlinked_components
    if symlinked_components(output):
        raise ValueError(
            f"sfx output is a symlink (or under one): {output}; "
            "pass a real file path (not the link)")
    from .ffmpeg_tools import _refuse_existing_non_regular
    _refuse_existing_non_regular(output, label="sfx output")
    from .ffmpeg_tools import safe_tool
    ffmpeg = safe_tool("ffmpeg")
    from .core import check_command_length
    return check_command_length(
        [ffmpeg, "-nostdin", "-hide_banner", "-y", "-f", "lavfi", "-i",
         SFX_RECIPES[kind], "-ar", "48000", _safe(output)],
        label="synth-sfx command")


def cue_sheet_from_studio(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Map studio scene SFX cues to concrete synth kinds + timestamps."""
    mapping = [
        ("whoosh", "whoosh"), ("sub hit", "hit"), ("hit", "hit"),
        ("pop", "pop"), ("tick", "tick"), ("pulse", "hit"),
        ("riser", "riser"), ("chime", "chime"),
    ]
    if not isinstance(plan, dict) or not isinstance(plan.get("scenes", []), list):
        raise ValueError("studio plan must be an object with a scenes list")
    if len(plan.get("scenes", [])) > 10_000:
        raise ValueError(
            f"studio plan has too many scenes: {len(plan['scenes'])} (cap 10000)")
    cues = []
    for scene in plan.get("scenes", []):
        if not isinstance(scene, dict) or "start" not in scene or "index" not in scene:
            raise ValueError(f"studio scene lacks start/index: {_short_repr(scene)}")
        _number("scene start", scene["start"], 0, 7 * 24 * 3600)
        if isinstance(scene["index"], bool) \
                or not isinstance(scene["index"], int) \
                or not 0 <= scene["index"] < 10_000:
            raise ValueError(
                "studio scene index must be an integer in "
                f"[0, 10000): {_short_repr(scene['index'])}")
        if "sfx" in scene and scene["sfx"] is not None \
                and not isinstance(scene["sfx"], str):
            raise ValueError(
                f"studio scene sfx must be a string: {_short_repr(scene['sfx'])}")
        if isinstance(scene.get("sfx"), str) and len(scene["sfx"]) > 200:
            # Copied verbatim into the cue label: a forged 1 MiB
            # sfx rode into the cue sheet unbounded.
            raise ValueError(
                "studio scene sfx too long "
                f"({len(scene['sfx'])} chars, cap 200)")
        from .core import strip_c0
        # A lone surrogate (JSON "\ud800") is not UTF-8 encodable:
        # it rode into the cue label and only failed at dump time,
        # far from the scene that carried it. Drop surrogates here.
        _sfx = "".join(c for c in str(scene.get("sfx") or "")
                       if not 0xD800 <= ord(c) <= 0xDFFF)
        label = strip_c0(_sfx).lower()
        _seen_kinds = set()
        for needle, kind in mapping:
            # Whole-token match: "popular" is not a pop and
            # "sticky" is not a tick. One cue per kind: "whoosh +
            # sub hit" is two cues, not just the first match.
            if kind in _seen_kinds:
                continue
            if re.search(r"(?<![a-z0-9])" + re.escape(needle)
                         + r"(?![a-z0-9])", label):
                _seen_kinds.add(kind)
                cues.append({"at": scene["start"], "kind": kind,
                             "scene": scene["index"],
                             "label": strip_c0(_sfx)})
    if len(cues) > 512:
        # build_mix_command caps at 512; generating more here broke
        # the chain with no warning at generation time.
        raise ValueError(
            f"studio cue sheet has too many SFX cues: {len(cues)} "
            "(cap 512, the mix render limit); trim scene SFX")
    return cues


def build_mix_command(video: str | Path, output: str | Path, *,
                      music: str | Path | None = None,
                      cues: list[dict[str, Any]] | None = None,
                      sfx_dir: str | Path = "assets/sfx",
                      music_volume: float = 0.32,
                      duck_threshold: float = 0.06,
                      duck_ratio: float = 4.0,
                      has_audio: bool = True,
                      duration: float | None = None) -> list[str]:
    """FFmpeg command: voice + ducked music + placed SFX, loudnormed."""
    if not isinstance(has_audio, bool):
        raise ValueError(f"has_audio must be a boolean: {_short_repr(has_audio)}")
    if music is not None and (not isinstance(music, (str, Path))
                              or not str(music).strip()
                              or str(music) == "."):
        # False/0/[] silently omitted music; Path("") became "."
        # and entered the command as a directory input.
        raise ValueError(
            "music must be a path or None (an empty/falsy value "
            f"would silently omit music); pass None to omit: {_short_repr(music)}")
    from .core import validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="mix output")
    # Caps mirror the FFmpeg filters (sidechaincompress threshold
    # 0.000976563-1, ratio 1-20) and sane gain: 1e9 volume is a typo,
    # not a mix decision.
    music_volume = _number("music_volume", music_volume, 0, 4)
    duck_threshold = _number("duck_threshold", duck_threshold,
                             0.000976563, 1)
    duck_ratio = _number("duck_ratio", duck_ratio, 1, 20)
    if duration is not None:
        duration = _number("duration", duration, 0.001, 7 * 24 * 3600)
    if cues is not None and not isinstance(cues, list):
        raise ValueError(f"cues must be a list: {_short_repr(cues)}")
    if cues is not None and len(cues) > 512:
        raise ValueError(f"too many SFX cues: {len(cues)} (cap 512)")
    for cue in cues or []:
        if not isinstance(cue, dict):
            raise ValueError(f"SFX cue is not an object: {_short_repr(cue)}")
        if "kind" in cue and cue.get("kind") is not None and (
                not isinstance(cue.get("kind"), str)
                or cue.get("kind") not in SFX_RECIPES):
            raise ValueError(
                f"SFX cue kind must be a known kind even with a path: "
                f"{_short_repr(cue)}; choose from {sorted(SFX_RECIPES)}")
        if "path" in cue and cue["path"] is not None and (
                not isinstance(cue["path"], (str, Path))
                or not str(cue["path"]).strip()
                or str(cue["path"]) == "."):
            # A forged falsy path (False/0/[]/"") silently fell back
            # to <sfx_dir>/<kind>.wav -- a different sound than the
            # cue named. Only an absent/None path means "use kind".
            raise ValueError(
                "SFX cue path must be a path or None (an empty/falsy "
                "value would silently fall back to the kind file); "
                f"omit it to use the kind: {_short_repr(cue)}")
        if not cue.get("path") and (not isinstance(cue.get("kind"), str)
                or cue.get("kind") not in SFX_RECIPES):
            raise ValueError(
                f"SFX cue needs a known kind or a path: {_short_repr(cue)}; "
                f"choose from {sorted(SFX_RECIPES)}")
        if cue.get("path"):
            _safe(cue["path"])  # reject URL/protocol/UNC cue paths early
        at = _number("cue at", cue.get("at"), 0, 7 * 24 * 3600)
        _number("cue gain", cue.get("gain", 0.8), 0, 4)
        if duration is not None and (
                at >= duration
                or round(at * 1000) >= round(duration * 1000)):
            # at=9.9999/duration=10 passed, then adelay rounded to
            # exactly the end: an inaudible cue reported as placed.
            raise ValueError(
                f"SFX cue at {at}s is beyond the video duration {duration}s")
    # Cues placed after the voice ends: amix=duration=first (the
    # voice) silently cut them when duration was unknown. Without
    # looped music every input is finite, so duration=longest lets
    # the cue play; WITH looped music longest never ends, so the
    # picture duration is required instead of a silent cut.
    if has_audio and cues and duration is None and music:
        raise ValueError(
            "mix with SFX cues and looped music needs the video "
            "duration: without it cues after the voice ends "
            "would be silently cut (pass duration=...)")
    from .core import validate_local_path
    validate_local_path(sfx_dir, label="sfx directory")
    # -y would truncate the video/music/cue before FFmpeg reads it
    # (the CLI guards its paths; the public builder must too). Cue
    # inputs include the derived <sfx_dir>/<kind>.wav path.
    from .core import require_distinct_output
    _inputs = [("mix video", video), ("music file", music)]
    for cue in cues or []:
        if cue.get("path"):
            _inputs.append(("SFX cue file", cue["path"]))
        elif cue.get("kind") in SFX_RECIPES:
            _inputs.append(
                ("SFX cue file",
                 _cue_path(sfx_dir, cue["kind"])))
    require_distinct_output(_inputs, output, output_label="mix output")
    from .ffmpeg_tools import safe_tool
    ffmpeg = safe_tool("ffmpeg")
    from .core import local_input_args
    command = [ffmpeg, "-nostdin", "-hide_banner", "-y",
               *local_input_args(), "-i", _safe(video)]
    inputs = 1
    music_index = None
    if music:
        command += [*local_input_args(), "-stream_loop", "-1",
                    "-i", _safe(music)]
        music_index = inputs
        inputs += 1
    cue_indexes: list[tuple[int, dict[str, Any]]] = []
    for cue in cues or []:
        path = cue.get("path") or _cue_path(sfx_dir, cue["kind"])
        command += [*local_input_args(), "-i", _safe(path)]
        cue_indexes.append((inputs, cue))
        inputs += 1

    if has_audio:
        # Pad/trim the voice to the known picture duration BEFORE the
        # split/amix: amix=duration=first (and the sidechain key)
        # otherwise end the whole mix when the voice track ends,
        # cutting music/SFX that should play over the remaining
        # picture (the post-amix apad only added silence).
        voice_chain = "[0:a:0]aresample=48000,aformat=channel_layouts=stereo"
        if duration is not None:
            voice_chain += (f",apad,atrim=0:{duration:.3f},"
                            "asetpts=PTS-STARTPTS")
        if music:
            parts = [voice_chain + ",asplit=2[voice][key]"]
        else:
            parts = [voice_chain + "[voice]"]
        mix_labels = ["[voice]"]
    else:
        # Silent base video (screen recording / B-roll): no voice to duck
        # under, so music/SFX play at full level.
        parts = []
        mix_labels = []
    if music_index is not None:
        parts.append(
            f"[{music_index}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_volume}[musicraw]")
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
        delay_ms = int(round(at * 1000))
        parts.append(
            f"[{index}:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain},"
            f"adelay=delays={delay_ms}:all=1[sfx{index}]")
        mix_labels.append(f"[sfx{index}]")
    if not mix_labels:
        raise ValueError(
            "mix needs audio: the base video is silent and no --music "
            "or studio SFX cues were given")
    # loudnorm pads/upsamples to 192 kHz: resample back and trim to the
    # video duration so the mix never outlives the picture.
    loud = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo"
    if duration is not None:
        # apad first: voice/music ending before the picture must
        # still produce audio matched to the video duration.
        loud += f",apad,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS"
    _cue_longest = bool(has_audio and cues and duration is None)
    if len(mix_labels) == 1:
        parts.append(f"{mix_labels[0]}{loud}[aout]")
    else:
        parts.append(
            "".join(mix_labels)
            + f"amix=inputs={len(mix_labels)}:"
            + ("duration=longest"
               if _cue_longest or not has_audio else "duration=first")
            + f":normalize=0,{loud}[aout]")
    graph = ";".join(parts)
    if not has_audio:
        if duration is not None:
            command += ["-t", f"{duration:.3f}"]
        elif music:
            # Music is stream_loop=-1 (infinite), so the finite
            # picture is the shortest stream and -shortest bounds
            # the mix to the video — the one case where it cannot
            # truncate the picture.
            command += ["-shortest"]
        # Silent base + finite cues only, unknown duration: no
        # -shortest (it truncated the video to the last cue) and
        # no apad/atrim without a known duration; the picture
        # simply outlasts the cue audio.
    from .core import check_command_length, filter_complex_args
    # Validate the output BEFORE registering a filter script, and
    # unregister it if the length check refuses the command: a
    # refused build must not leak registry entries/graphs.
    from .core import symlinked_components
    if symlinked_components(output):
        raise ValueError(
            f"mix output is a symlink (or under one): {output}; "
            "pass a real file path (not the link)")
    from .ffmpeg_tools import _refuse_existing_non_regular
    _refuse_existing_non_regular(output, label="mix output")
    _refuse_existing_non_regular(video, label="mix video")
    if music:
        _refuse_existing_non_regular(music, label="mix music")
    for _cue in cues or []:
        if isinstance(_cue, dict):
            # NOT _cue_path: assigning that name here made Python
            # treat the module helper as a local throughout
            # build_mix_command (UnboundLocalError on every cue).
            _cue_file = _cue.get("path") or (
                _cue_path(sfx_dir, _cue["kind"])
                if _cue.get("kind") in SFX_RECIPES else None)
            if _cue_file:
                _refuse_existing_non_regular(_cue_file,
                                             label="mix sfx cue")
    safe_output = _safe(output)
    command += [*filter_complex_args(graph), "-map", "0:v:0", "-map", "[aout]",
                "-map_metadata", "-1", "-map_chapters", "-1",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ac", "2",
                "-movflags", "+faststart", safe_output]
    return check_command_length(command, label="mix command")
