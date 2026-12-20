"""FFmpeg / FFprobe integration.

ReelForge never hides the render: every command is built as an argument
list, printed with ``--dry-run``, and safe to paste into PowerShell (Windows) or Terminal (Mac).
"""

from __future__ import annotations

import json
import math
import os
import secrets
from contextlib import contextmanager
import shutil
import stat
import sys
import subprocess
from pathlib import Path
from typing import Any

from .core import (MAX_TIMELINE_SECONDS, PRESETS, Segment,
                   check_command_length,
                   cleanup_filter_scripts,
                   filter_complex_args, finite_float, local_input_args,
                   materialize_filter_scripts, require_distinct_output,
                   validate_local_path,
                   validate_output_extension, validate_windows_output_path)

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}
# Generous default render ceiling (6h): a hung FFmpeg must not hang
# the agent session forever, but a legitimate long/high-res render
# is never cut short by a tight cap. Callers may pass a smaller
# timeout, or None to wait indefinitely (explicit opt-out).
DEFAULT_RENDER_TIMEOUT = 6 * 3600.0
MAX_RENDER_TIMEOUT = 7 * 24 * 3600.0
# Practical EDL render cap: every segment becomes split/trim/concat
# branches in one filter graph; beyond this FFmpeg graph build/memory
# explodes long before the 100k EDL parse cap. Split the edit.
MAX_RENDER_SEGMENTS = 4096


class ToolMissing(RuntimeError):
    pass


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        if sys.platform == "darwin":
            hint = ("On Mac run ./install.sh (installs FFmpeg via brew), "
                    "then reopen Claude Code Desktop / Codex Desktop so "
                    "it inherits the updated PATH.")
        elif sys.platform.startswith("win"):
            hint = ("On Windows run "
                    "scripts/windows/Setup-ReelForge.ps1 -Install, then "
                    "reopen Claude Code Desktop / Codex Desktop so it "
                    "inherits the updated PATH.")
        else:
            hint = "Install FFmpeg with your package manager and retry."
        raise ToolMissing(f"{name} was not found on PATH. {hint}")
    return path


def probe(path: str | Path) -> dict[str, Any]:
    validate_local_path(path, label="probe input")
    # Existing non-regular inputs (FIFO/device) block ffprobe; a missing
    # path still gets ffprobe's own error (and mocked unit tests).
    _existing = Path(str(path))
    try:
        _is_existing = _existing.exists()
    except OSError:
        _is_existing = False
    if _is_existing and not _existing.is_file():
        from .core import _short_repr
        raise ValueError(
            f"probe input must be a regular file: "
            f"{_short_repr(str(path))}")
    ffprobe = require_tool("ffprobe")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            *local_input_args(),
            _safe_input_path(path),
        ],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=60,
    )
    try:
        data = json.loads(result.stdout)
    except (json.JSONDecodeError, RecursionError) as error:
        raise RuntimeError(f"ffprobe returned invalid JSON for {path}: {error}") from error
    # Cover art in an MP3/M4A is a "video" stream with attached_pic=1:
    # it must never make an audio file pass as a video source.
    if not isinstance(data, dict):
        raise RuntimeError(f"ffprobe returned non-object JSON for {path}")
    streams = data.get("streams") or []
    if not isinstance(streams, list):
        streams = []
    fmt = data.get("format") if isinstance(data.get("format"), dict) else {}
    def _attached_pic(stream: dict) -> bool:
        disposition = stream.get("disposition")
        return bool(disposition.get("attached_pic")) \
            if isinstance(disposition, dict) else False

    video = next(
        (s for s in streams if isinstance(s, dict)
         and s.get("codec_type") == "video"
         and not _attached_pic(s)), {}
    )
    audio = next(
        (s for s in streams if isinstance(s, dict)
         and s.get("codec_type") == "audio"), {}
    )

    def _seconds(value: object, field: str) -> float:
        if isinstance(value, bool):
            return 0.0
        if isinstance(value, int):
            # Giant int (10**400) in forged ffprobe JSON: float()
            # OverflowError must surface as ValueError naming the
            # field, not crash probe with an unnamed overflow.
            number = finite_float(value, field=field)
            return number if number > 0 else 0.0
        try:
            number = float(value or 0)  # type: ignore[arg-type]
        except OverflowError as error:
            raise ValueError(
                f"{field} must be a finite number: {value!r}") from error
        except (TypeError, ValueError):
            return 0.0
        return number if math.isfinite(number) and number > 0 else 0.0

    def _dimension(value: object, field: str) -> int | None:
        # Forged ffprobe JSON: "1920" coerces, "wide"/True/12.5 do not
        # become a width downstream code trusts. A giant int is not a
        # dimension at all: refuse it naming the field.
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            if value > 1_000_000:
                raise ValueError(
                    f"{field} must be a plausible dimension: {value!r}")
            return value if value > 0 else None
        if isinstance(value, str) and value.strip().isascii() \
                and value.strip().isdigit():
            digits = value.strip().lstrip("0") or "0"
            if len(digits) > 7:
                raise ValueError(
                    f"{field} must be a plausible dimension: {value!r}")
            number = int(digits)
            if number > 1_000_000:
                raise ValueError(
                    f"{field} must be a plausible dimension: {value!r}")
            return number if number > 0 else None
        return None

    def _codec(value: object) -> str | None:
        return value if isinstance(value, str) and value else None

    def _sample_aspect_ratio(value: object) -> float:
        # ffprobe reports "4:3" / "N/A". Anamorphic sources must
        # expose SAR: tracking plans crops in display space and
        # the render graph stretches iw*sar, so hiding it cropped
        # against the coded width. Absent/invalid means square
        # pixels; an implausible ratio is refused naming the field
        # (forged probe JSON), like giant dimensions.
        if value is None or isinstance(value, bool):
            return 1.0
        ratio = None
        if isinstance(value, (int, float)):
            ratio = finite_float(value,
                                 field="video.sample_aspect_ratio")
        elif isinstance(value, str):
            text = value.strip()
            if text in ("", "N/A", "0:1", "1:1"):
                return 1.0
            parts = text.replace("/", ":").split(":")
            if len(parts) == 2 and all(
                    part.strip().isascii()
                    and part.strip().isdigit() for part in parts):
                if any(len(part.strip().lstrip("0")) > 7
                       for part in parts):
                    # >4300 digits made int() raise Python's raw
                    # conversion-limit error; name the field.
                    raise ValueError(
                        "video.sample_aspect_ratio components must "
                        f"be plausible: {value!r}")
                numerator, denominator = (int(part) for part in parts)
                if numerator > 0 and denominator > 0:
                    ratio = numerator / denominator
        if ratio is None:
            return 1.0
        if not 1 / 16 <= ratio <= 16:
            # Floor mirrors the ceiling: 1:2000000 rounded to 0.0,
            # which tracking then refused -- probe must not emit a
            # SAR its own pipeline rejects.
            raise ValueError(
                "video.sample_aspect_ratio must be within "
                f"[1/16, 16]: {value!r}")
        return round(ratio, 6)

    format_duration = _seconds(fmt.get("duration"), "format.duration")
    # Segment/EDL checks must use the VIDEO stream duration: a file
    # whose audio track runs longer than the picture would otherwise
    # pass segments that render past the last frame.
    video_duration = _seconds(video.get("duration"), "video.duration") or (
        format_duration if video else 0.0)
    audio_duration = _seconds(audio.get("duration"), "audio.duration") or (
        format_duration if audio else 0.0)
    duration = format_duration or video_duration or audio_duration
    raw_size = fmt.get("size")
    if isinstance(raw_size, bool) or raw_size is None:
        size_bytes = 0
    elif isinstance(raw_size, int):
        if raw_size > 10**18:
            raise ValueError(
                f"format.size must be a plausible byte count: {raw_size!r}")
        size_bytes = raw_size
    else:
        try:
            size_number = float(raw_size)  # type: ignore[arg-type]
        except OverflowError as error:
            raise ValueError(
                f"format.size must be a finite number: {raw_size!r}"
            ) from error
        except (TypeError, ValueError):
            size_number = 0.0
        if not math.isfinite(size_number) or size_number > 10**18:
            raise ValueError(
                f"format.size must be a finite number: {raw_size!r}")
        size_bytes = int(size_number)
    if size_bytes < 0:
        size_bytes = 0
    rotation = 0
    tags = video.get("tags") if isinstance(video.get("tags"), dict) else {}
    side_data = video.get("side_data_list")
    candidates = [tags.get("rotate")]
    if isinstance(side_data, list):
        candidates += [item.get("rotation") for item in side_data
                       if isinstance(item, dict)]
    for candidate in candidates:
        if isinstance(candidate, bool) or candidate is None:
            continue
        if isinstance(candidate, int):
            # int(float(10**400)) OverflowErrors; name the field.
            finite_float(candidate, field="video.rotation")
        try:
            value = int(float(candidate))  # type: ignore[arg-type]
        except OverflowError as error:
            raise ValueError(
                f"video.rotation must be a finite number: {candidate!r}"
            ) from error
        except (TypeError, ValueError):
            continue
        if value % 90 == 0:
            rotation = value % 360
            break
    return {
        "path": str(path),
        "format_name": fmt.get("format_name") if isinstance(
            fmt.get("format_name"), str) else "",
        "rotation": rotation,
        "duration": round(duration, 3),
        "video_duration": round(video_duration, 3),
        "audio_duration": round(audio_duration, 3),
        "width": _dimension(video.get("width"), "video.width"),
        "height": _dimension(video.get("height"), "video.height"),
        "sample_aspect_ratio": _sample_aspect_ratio(
            video.get("sample_aspect_ratio")),
        "video_codec": _codec(video.get("codec_name")),
        "audio_codec": _codec(audio.get("codec_name")),
        "has_audio": bool(audio),
        "has_video": bool(video),
        "size_bytes": size_bytes,
    }


def _safe_output_path(path: str | Path) -> str:
    return _safe_input_path(path)


def _safe_input_path(path: str | Path) -> str:
    text = validate_local_path(path)
    if text.startswith("-"):
        return "./" + text
    return text


def _escape_filter_path(path: str | Path) -> str:
    validate_local_path(path, label="captions/overlay file")
    # subtitles= value passes two FFmpeg parsing levels (filtergraph, then
    # filter options): specials need backslashes at both levels and no
    # surrounding quotes. Verified with apostrophe/colon/brackets/;/,/=.
    text = str(Path(path).resolve())
    if sys.platform.startswith("win"):
        text = text.replace("\\", "/")
    out = []
    for char in text:
        if char == "\\":
            out.append("\\\\\\\\")
        elif char in "'[];,= ":
            # Space included: verified with real FFmpeg that a path
            # with spaces works escaped and unescaped; escaping is
            # the safe side across filtergraph parse levels.
            out.append("\\\\\\" + char)
        elif char == ":":
            out.append("\\\\:")
        else:
            out.append(char)
    return "".join(out)


def _overlay_list(overlay_ass) -> list:
    """Normalize overlay_ass to a list, refusing empty entries.

    overlay_ass="" (or ["", "title.ass"]) used to be silently
    dropped — the render lost its title/motion layer with no
    error, while captions="" already refused. None and [] mean
    "no overlay"; an empty string is a caller bug, named here.
    """
    if overlay_ass is None:
        return []
    items = overlay_ass if isinstance(overlay_ass, list) \
        else [overlay_ass]
    for index, item in enumerate(items):
        if isinstance(item, str) and not item.strip():
            raise ValueError(
                f"overlay_ass[{index}] must be a path (empty string "
                "would silently omit the overlay); pass None or [] "
                "to omit overlays")
    return list(items)


def build_filter_graph(
    *,
    preset: str = "reels",
    fit: str = "cover",
    fps: int = 30,
    segments: list[Segment] | None = None,
    captions: str | Path | None = None,
    overlay_ass: str | Path | list[str | Path] | None = None,
    progress_bar: bool = False,
    edited_duration: float | None = None,
    has_audio: bool = True,
    loudnorm: bool = True,
    grade_filter: str = "",
) -> str:
    """Build the complete filter_complex graph for one render."""
    for _flag, _value in (("progress_bar", progress_bar),
                          ("has_audio", has_audio),
                          ("loudnorm", loudnorm)):
        if not isinstance(_value, bool):
            raise ValueError(f"{_flag} must be a boolean: {_value!r}")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    if not isinstance(fit, str) or fit not in {"cover", "contain", "blur"}:
        raise ValueError("fit must be cover, contain or blur")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {fps!r}")
    if edited_duration is not None:
        if isinstance(edited_duration, bool) \
                or not isinstance(edited_duration, (int, float)):
            raise ValueError(
                f"edited_duration must be finite and > 0: {edited_duration!r}")
        edited_duration = finite_float(
            edited_duration, field="edited_duration")
        if edited_duration <= 0:
            raise ValueError(
                f"edited_duration must be finite and > 0: {edited_duration!r}")
        if round(edited_duration, 3) <= 0:
            raise ValueError(
                f"edited_duration {edited_duration}s is below the "
                "1ms timeline resolution; it would format as 0.000 "
                "in the FFmpeg graph")
    if not isinstance(grade_filter, str):
        raise ValueError(f"grade_filter must be a string: {grade_filter!r}")
    # Allowlist, not free text: grade_filter is interpolated raw into
    # the filtergraph, so an API caller passing
    # "eq=...,movie=/etc/passwd" would inject extra filters. Only
    # the exact GRADES values styles.py ships are accepted.
    from .styles import GRADES
    if grade_filter not in GRADES.values():
        raise ValueError(
            f"grade_filter must be one of the GRADES values "
            f"({sorted(GRADES)}): {grade_filter!r}")
    # Captions/overlay paths are validated BEFORE any graph is built:
    # a UNC/protocol subtitle path must never reach FFmpeg.
    overlays = _overlay_list(overlay_ass)
    if len(overlays) > 32:
        raise ValueError(f"too many ASS overlays: {len(overlays)} (cap 32)")
    for _overlay in overlays:
        validate_local_path(_overlay, label="overlay file")
    if captions is not None:
        # False/0/[]/b"" are not None: they silently omitted the
        # captions instead of naming the type error.
        if not isinstance(captions, (str, Path)) \
                or not str(captions).strip() or str(captions) == ".":
            raise ValueError(
                "captions must be a path or None (an empty/falsy "
                "value would silently omit captions); pass None "
                f"to omit: {captions!r}")
        validate_local_path(captions, label="captions file")
    width, height = PRESETS[preset]
    if segments is not None:
        if not isinstance(segments, (list, tuple)):
            # set/dict have __len__ but no slicing: segments[1:]
            # leaked a raw TypeError/KeyError downstream.
            from .core import _short_repr
            raise ValueError(
                f"segments must be a list of Segment: "
                f"{_short_repr(segments)}")
        for _i, _seg in enumerate(segments):
            if not isinstance(_seg, Segment):
                raise ValueError(
                    f"segments[{_i}] must be a Segment: {_seg!r}")
            for _f in ("start", "end", "zoom"):
                _v = getattr(_seg, _f)
                if isinstance(_v, bool) \
                        or not isinstance(_v, (int, float)):
                    raise ValueError(
                        f"segments[{_i}].{_f} must be a number: {_v!r}")
                # Forged/mutated segments (object.__setattr__) skip
                # __post_init__: re-check finitude and ranges here,
                # or zoom=inf crashed raw and start=nan reached
                # the filter graph.
                finite_float(_v, field=f"segments[{_i}].{_f}")
            if _seg.start < 0 or _seg.end > MAX_TIMELINE_SECONDS \
                    or not 1.0 <= _seg.zoom <= 4.0:
                raise ValueError(
                    f"segments[{_i}] out of range (0 <= start < end "
                    f"<= 7d, zoom 1-4): {_seg!r}")
            if round(float(_seg.end), 3) <= round(float(_seg.start), 3):
                raise ValueError(
                    f"segments[{_i}] {_seg.start}-{_seg.end}s is "
                    "below the 1ms timeline resolution; it would "
                    "render an empty trim")
    if segments:
        for _prev, _cur in zip(segments, segments[1:]):
            if _cur.start < _prev.end:
                raise ValueError(
                    f"segments overlap or are out of order "
                    f"({_prev.start}-{_prev.end}s then "
                    f"{_cur.start}-{_cur.end}s); the concat graph "
                    "would duplicate source time")
        if edited_duration is not None and abs(
                edited_duration
                - sum(s.end - s.start for s in segments)) > 0.05:
            raise ValueError(
                f"edited_duration {edited_duration}s disagrees with "
                f"the segments' total "
                f"{sum(s.end - s.start for s in segments):.3f}s; "
                "progress/audio trim would use the wrong timeline")
    if segments is not None and len(segments) == 0:
        raise ValueError("EDL has no segments; refusing to render the whole video")
    if segments is not None and len(segments) > MAX_RENDER_SEGMENTS:
        raise ValueError(
            f"EDL has too many segments to render in one filter graph: "
            f"{len(segments)} (cap {MAX_RENDER_SEGMENTS}); split the "
            "edit into parts and render each part")
    parts: list[str] = []

    if segments:
        count = len(segments)
        split_v = "".join(f"[v{i}]" for i in range(count))
        parts.append(f"[0:v]split={count}{split_v}")
        if has_audio:
            split_a = "".join(f"[a{i}]" for i in range(count))
            parts.append(f"[0:a]asplit={count}{split_a}")
        concat_inputs = []
        for index, segment in enumerate(segments):
            zoom = segment.zoom if segment.zoom and segment.zoom > 1.0 else 1.0
            zw, zh = int(width * zoom), int(height * zoom)
            if fit == "blur":
                seg_framing = None  # handled with split labels below
            elif fit == "contain" and zoom == 1.0:
                seg_framing = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
                )
            elif fit == "contain":
                # Punch-in zoom inside contain: scale the whole frame
                # up, crop whatever now overflows, pad whatever still
                # falls short — never silently degrade to cover-crop.
                seg_framing = (
                    f"scale={zw}:{zh}:force_original_aspect_ratio=decrease,"
                    f"crop=w='min(iw,{width})':h='min(ih,{height})',"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
                )
            else:
                seg_framing = (
                    f"scale={zw}:{zh}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height}"
                )
            if seg_framing is None:
                parts.append(
                    f"[v{index}]scale=trunc(iw*sar/2)*2:ih,setsar=1,trim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"setpts=PTS-STARTPTS,split[fg{index}][bg{index}];"
                    f"[bg{index}]scale={width}:{height}:"
                    f"force_original_aspect_ratio=increase,crop={width}:{height},"
                    f"boxblur=20:5[bgb{index}];"
                    f"[fg{index}]scale={zw}:{zh}:"
                    f"force_original_aspect_ratio=decrease,"
                    f"crop=w='min(iw,{width})':h='min(ih,{height})'[fgs{index}];"
                    f"[bgb{index}][fgs{index}]overlay=(W-w)/2:(H-h)/2,"
                    f"fps={fps},setsar=1,format=yuv420p[vt{index}]"
                )
            else:
                parts.append(
                    f"[v{index}]scale=trunc(iw*sar/2)*2:ih,setsar=1,trim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"setpts=PTS-STARTPTS,{seg_framing},fps={fps},setsar=1,"
                    f"format=yuv420p[vt{index}]"
                )
            concat_inputs.append(f"[vt{index}]")
            if has_audio:
                parts.append(
                    f"[a{index}]atrim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"asetpts=PTS-STARTPTS[at{index}]"
                )
                concat_inputs.append(f"[at{index}]")
        audio_flag = 1 if has_audio else 0
        parts.append(
            "".join(concat_inputs)
            + f"concat=n={count}:v=1:a={audio_flag}[vcut]"
            + ("[acut]" if has_audio else "")
        )
        video_in, audio_in = "[vcut]", "[acut]"
    else:
        video_in, audio_in = "[0:v]", "[0:a]"

    if fit == "cover":
        framing = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}"
        )
    elif fit == "contain":
        framing = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
    else:  # blur-fill background, the classic vertical-video look
        framing = (
            f"split[fg][bg];[bg]scale={width}:{height}:"
            f"force_original_aspect_ratio=increase,crop={width}:{height},"
            f"boxblur=20:5[bgb];[fg]scale={width}:{height}:"
            f"force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2"
        )

    if segments:
        # Segments were already framed (with punch-in zoom) before concat.
        video_chain = f"{video_in}null"
    else:
        video_chain = f"{video_in}scale=trunc(iw*sar/2)*2:ih,setsar=1,{framing},fps={fps},setsar=1,format=yuv420p"
    if grade_filter:
        video_chain += f",{grade_filter}"
    for overlay in overlays:
        video_chain += f",subtitles={_escape_filter_path(overlay)}"
    if captions:
        video_chain += f",subtitles={_escape_filter_path(captions)}"
    if progress_bar and not edited_duration:
        raise ValueError(
            "progress_bar needs edited_duration (the bar is a "
            "fraction of it); refusing to silently omit the bar")
    if edited_duration is not None and (
            isinstance(edited_duration, bool)
            or not isinstance(edited_duration, (int, float))
            or edited_duration != edited_duration
            or edited_duration in (float("inf"), float("-inf"))
            or not 0 < edited_duration <= 7 * 24 * 3600):
        raise ValueError(
            f"edited_duration must be finite within (0, 7d]: "
            f"{edited_duration!r}")
    if progress_bar and edited_duration:
        video_chain += (
            f",drawbox=x=0:y=ih-10:w='iw*min(t/{edited_duration:.3f},1)':"
            "h=10:color=0xFFD700@0.95:t=fill"
        )
    video_chain += "[vout]"
    parts.append(video_chain)

    if has_audio:
        audio_chain = f"{audio_in}aresample=48000"
        if loudnorm:
            # loudnorm upsamples to 192 kHz and pads: resample back.
            audio_chain += ",loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
        if edited_duration:
            # Match durations exactly: apad fills a source whose
            # audio track ends before the picture (short-audio
            # renders used to fail post-render verify and discard
            # the output), atrim cuts loudnorm/overlong audio.
            audio_chain += (f",apad,atrim=0:{edited_duration:.3f},"
                            "asetpts=PTS-STARTPTS")
        audio_chain += "[aout]"
        parts.append(audio_chain)
    return ";".join(parts)


def build_render_command(
    source: str | Path,
    output: str | Path,
    *,
    preset: str = "reels",
    fit: str = "cover",
    fps: int = 30,
    segments: list[Segment] | None = None,
    captions: str | Path | None = None,
    overlay_ass: str | Path | list[str | Path] | None = None,
    progress_bar: bool = False,
    edited_duration: float | None = None,
    has_audio: bool = True,
    loudnorm: bool = True,
    crf: int = 18,
    grade_filter: str = "",
) -> list[str]:
    validate_local_path(source, label="render source")
    validate_output_extension(output, VIDEO_EXTENSIONS, label="render output")
    # -y would truncate the source/captions/overlay before FFmpeg
    # reads them; the CLI guards its paths, the builder must too.
    require_distinct_output(
        [("render source", source), ("captions file", captions)]
        + [("overlay file", overlay)
           for overlay in _overlay_list(overlay_ass)],
        output, output_label="render output")
    if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError(f"crf must be an integer 0-51: {crf!r}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    graph = build_filter_graph(
        preset=preset,
        fit=fit,
        fps=fps,
        segments=segments,
        captions=captions,
        overlay_ass=overlay_ass,
        progress_bar=progress_bar,
        edited_duration=edited_duration,
        has_audio=has_audio,
        loudnorm=loudnorm,
        grade_filter=grade_filter,
    )
    # Validate paths BEFORE registering a filter script: a refusal
    # after registration would leak the registry entry/graph.
    safe_source = _safe_input_path(source)
    safe_output = _safe_output_path(output)
    command = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-y",
        *local_input_args(),
        "-i",
        safe_source,
        *filter_complex_args(graph),
        "-map",
        "[vout]",
    ]
    if has_audio:
        command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    command += [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
        safe_output,
    ]
    return check_command_length(command, label="render command")


def _with_nostdin(command: list[str]) -> list[str]:
    """Every FFmpeg invocation gets -nostdin: without it FFmpeg reads
    interactive commands (q, c...) from the terminal/agent stdin and a
    stray keystroke or piped input can abort or alter the render."""
    cmd = [str(arg) for arg in command]
    if not cmd:
        raise ValueError("empty FFmpeg command")
    exe = Path(cmd[0]).name.lower()
    # Only argv[1] counts: a file literally named "-nostdin" later
    # in the command suppressed the global flag.
    if exe in {"ffmpeg", "ffmpeg.exe"} and cmd[1:2] != ["-nostdin"]:
        cmd.insert(1, "-nostdin")
    return cmd


def _temp_sibling(output: Path) -> Path:
    """Temp output beside the target, SAME extension (FFmpeg picks the
    muxer by extension) and short stem (255-byte filename limit)."""
    stem = output.stem[:40] or "out"
    return output.with_name(
        f".{stem}.rf-{os.getpid()}-{secrets.token_hex(8)}{output.suffix}")


@contextmanager
def atomic_media_output(output: str | Path, verify=None):
    """Yield a temp sibling path (same extension) to render into.

    On clean exit the temp is verified (probe for video/audio, non-empty
    otherwise) and os.replace()d over the target; on any failure the
    temp is removed and a previous good output is left untouched.
    """
    target = Path(output)
    validate_windows_output_path(target, label="media output")

    def _refuse_non_regular() -> None:
        # lstat, not exists/is_file: a symlink to a regular file
        # passed is_file() and os.replace silently destroyed the
        # link itself. Refuse any non-regular existing output by
        # name, like atomic_write_text.
        try:
            existing = target.lstat()
        except OSError:
            return
        if not stat.S_ISREG(existing.st_mode):
            raise ValueError(
                f"media output {target} exists and is not a "
                "regular file (symlink/FIFO/device/directory); "
                "remove it first instead of replacing it silently")

    # Fail before the render, not after it (os.replace onto a
    # directory only fails once the whole encode is done).
    _refuse_non_regular()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        from .core import _short_repr
        raise ValueError(
            f"media output {_short_repr(str(target))} parent "
            f"directory cannot be created ({error.strerror or error}); "
            "a path component is probably an existing file") from error
    # Render inside a private 0700 subdir of the target's parent: a
    # predictable temp sibling in a shared directory could be swapped
    # for a symlink between touch and FFmpeg -y, redirecting the write.
    import tempfile
    private = Path(tempfile.mkdtemp(prefix=".rf-media-",
                                     dir=str(target.parent)))
    try:
        os.chmod(private, 0o700)
    except OSError:
        pass  # Windows ACLs: best-effort
    tmp = private / _temp_sibling(target).name
    tmp.touch(exist_ok=False)
    try:
        yield tmp
        if verify is not None:
            verify(tmp)
        elif not tmp.exists() or tmp.stat().st_size == 0:
            raise ValueError(f"FFmpeg produced no output for {target}")
        # Preserve an existing target's mode AFTER rendering:
        # copying a 0444 target mode onto the temp first made the
        # render itself unwritable, and setuid/setgid bits must
        # never carry over to a fresh render.
        # A symlink/FIFO planted during the render must not be
        # silently replaced either (checked again at replace time).
        _refuse_non_regular()
        try:
            if target.is_file():
                os.chmod(tmp, target.stat().st_mode & 0o777)
        except OSError:
            pass  # Windows ACLs: best-effort
        os.replace(tmp, target)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    finally:
        try:
            private.rmdir()
        except OSError:
            pass


def _retarget_output(command: list[str], output: Path, tmp: Path) -> list[str]:
    cmd = _with_nostdin(command)
    def _norm(value: str) -> str:
        # Backslash is a separator only on Windows; on POSIX
        # "a\\b.mp4" is one file whose name contains a backslash,
        # and folding it retargeted a different file's write.
        if os.name == "nt":
            value = value.replace("\\", "/")
        return os.path.normpath(value)
    wanted = _norm(str(output))
    for index in range(len(cmd) - 1, -1, -1):
        # dir//out.mp4 and dir/./out.mp4 are the same output the
        # builder declared; string equality refused valid renders.
        if cmd[index] in {str(output), "./" + str(output)} \
                or _norm(cmd[index]) == wanted:
            cmd[index] = str(tmp)
            return cmd
    raise ValueError(
        f"FFmpeg command does not write to the declared output {output}")


def _check_render_timeout(timeout: float | None) -> float | None:
    if timeout is None:
        return None
    try:
        finite = math.isfinite(timeout)  # type: ignore[arg-type]
    except (TypeError, OverflowError):
        finite = False
    if isinstance(timeout, bool) \
            or not isinstance(timeout, (int, float)) \
            or not finite \
            or not 0 < timeout <= MAX_RENDER_TIMEOUT:
        raise ValueError(
            f"render timeout must be finite within "
            f"(0, {MAX_RENDER_TIMEOUT:.0f}] seconds or None: "
            f"{timeout!r}")
    return float(timeout)


def run_render(command: list[str], output: str | Path | None = None,
               verify=None,
               timeout: float | None = DEFAULT_RENDER_TIMEOUT) -> None:
    """Run FFmpeg with stdin closed; when ``output`` is given the media
    is written atomically (temp sibling + verify + replace), so a
    failed render never destroys a previous good output.

    ``timeout`` bounds the FFmpeg process: on expiry subprocess.run
    kills the process and raises TimeoutExpired (the atomic wrapper
    then discards the temp output). The default is generous (6h,
    see DEFAULT_RENDER_TIMEOUT); pass None to wait indefinitely."""
    timeout = _check_render_timeout(timeout)
    if verify is not None and output is None:
        raise ValueError(
            "run_render verify= needs output= (the atomic path it "
            "verifies); without output the callback never ran")
    if not command or Path(str(command[0])).name.lower() \
            not in {"ffmpeg", "ffmpeg.exe"}:
        raise ValueError(
            "run_render only runs FFmpeg commands; refusing "
            f"{command[0] if command else command!r}")
    require_tool("ffmpeg")
    check_command_length(command, label="ffmpeg command")
    if output is None:
        cmd = materialize_filter_scripts(_with_nostdin(command))
        try:
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL,
                           timeout=timeout)
        finally:
            cleanup_filter_scripts(cmd)
        return
    target = Path(output)
    with atomic_media_output(target, verify=verify) as tmp:
        cmd = materialize_filter_scripts(
            _retarget_output(command, target, tmp))
        try:
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL,
                           timeout=timeout)
        finally:
            cleanup_filter_scripts(cmd)


def extract_audio(source: str | Path, output: str | Path) -> list[str]:
    """16 kHz mono WAV: the shape speech recognizers expect."""
    validate_local_path(source, label="extract-audio source")
    validate_output_extension(output, {".wav"}, label="extract-audio output")
    require_distinct_output(
        [("extract-audio source", source)], output,
        output_label="extract-audio output")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    command = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-y",
        *local_input_args(),
        "-i",
        _safe_input_path(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        _safe_output_path(output),
    ]
    return check_command_length(command, label="extract-audio command")


def preview_command(
    source: str | Path,
    output: str | Path,
    *,
    at_seconds: float,
    safe_zones: bool = True,
) -> list[str]:
    """Extract one frame, optionally painting platform safe zones.

    Top ~12% and bottom ~22% are where Reels/TikTok/Shorts interfaces
    cover the video; captions and titles must live between them.
    """
    validate_local_path(source, label="preview source")
    validate_output_extension(output, {".png", ".jpg", ".jpeg", ".webp"},
                              label="preview output")
    require_distinct_output(
        [("preview source", source)], output,
        output_label="preview output")
    if isinstance(at_seconds, bool) \
            or not isinstance(at_seconds, (int, float)):
        raise ValueError(f"preview time must be finite and >= 0: {at_seconds!r}")
    if not isinstance(safe_zones, bool):
        raise ValueError(f"safe_zones must be a boolean: {safe_zones!r}")
    at_seconds = finite_float(at_seconds, field="preview time")
    if at_seconds < 0 or at_seconds > 7 * 24 * 3600:
        raise ValueError(
            f"preview time must be finite within 0-7d: {at_seconds!r}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    command = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        *local_input_args(),
        "-i", _safe_input_path(source),
        # Output seek: input seek at 0.999s of a 1s/5fps clip lands
        # past the last frame start and extracts nothing.
        "-ss", f"{at_seconds:.3f}", "-frames:v", "1",
    ]
    if safe_zones:
        command += [
            "-vf",
            "drawbox=x=0:y=0:w=iw:h=ih*0.12:color=red@0.35:t=fill,"
            "drawbox=x=0:y=ih*0.78:w=iw:h=ih*0.22:color=red@0.35:t=fill,"
            "drawbox=x=0:y=ih*0.12:w=iw:h=4:color=yellow@0.9:t=fill,"
            "drawbox=x=0:y=ih*0.78:w=iw:h=4:color=yellow@0.9:t=fill",
        ]
    command.append(_safe_output_path(output))
    return check_command_length(command, label="preview command")
