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
import sys
import subprocess
from pathlib import Path
from typing import Any

from .core import (PRESETS, Segment, cleanup_filter_scripts,
                   filter_complex_args, local_input_args,
                   materialize_filter_scripts, validate_local_path,
                   validate_output_extension, validate_windows_output_path)

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}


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
    if _existing.exists() and not _existing.is_file():
        raise ValueError(f"probe input must be a regular file: {path}")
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

    def _seconds(value: object) -> float:
        if isinstance(value, bool):
            return 0.0
        try:
            number = float(value or 0)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 0.0
        return number if math.isfinite(number) and number > 0 else 0.0

    def _dimension(value: object) -> int | None:
        # Forged ffprobe JSON: "1920" coerces, "wide"/True/12.5 do not
        # become a width downstream code trusts.
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value if value > 0 else None
        if isinstance(value, str) and value.strip().isdigit():
            number = int(value.strip())
            return number if number > 0 else None
        return None

    def _codec(value: object) -> str | None:
        return value if isinstance(value, str) and value else None

    format_duration = _seconds(fmt.get("duration"))
    # Segment/EDL checks must use the VIDEO stream duration: a file
    # whose audio track runs longer than the picture would otherwise
    # pass segments that render past the last frame.
    video_duration = _seconds(video.get("duration")) or (
        format_duration if video else 0.0)
    audio_duration = _seconds(audio.get("duration")) or (
        format_duration if audio else 0.0)
    duration = format_duration or video_duration or audio_duration
    try:
        size_bytes = int(fmt.get("size") or 0) \
            if not isinstance(fmt.get("size"), bool) else 0
    except (TypeError, ValueError):
        size_bytes = 0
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
        try:
            value = int(float(candidate))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        if value % 90 == 0:
            rotation = value % 360
            break
    return {
        "path": str(path),
        "rotation": rotation,
        "duration": round(duration, 3),
        "video_duration": round(video_duration, 3),
        "audio_duration": round(audio_duration, 3),
        "width": _dimension(video.get("width")),
        "height": _dimension(video.get("height")),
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
        elif char in "'[];,=":
            out.append("\\\\\\" + char)
        elif char == ":":
            out.append("\\\\:")
        else:
            out.append(char)
    return "".join(out)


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
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    if not isinstance(fit, str) or fit not in {"cover", "contain", "blur"}:
        raise ValueError("fit must be cover, contain or blur")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {fps!r}")
    if edited_duration is not None and (
            isinstance(edited_duration, bool)
            or not isinstance(edited_duration, (int, float))
            or not math.isfinite(edited_duration) or edited_duration <= 0):
        raise ValueError(
            f"edited_duration must be finite and > 0: {edited_duration!r}")
    if not isinstance(grade_filter, str):
        raise ValueError(f"grade_filter must be a string: {grade_filter!r}")
    # Captions/overlay paths are validated BEFORE any graph is built:
    # a UNC/protocol subtitle path must never reach FFmpeg.
    _overlays = overlay_ass if isinstance(overlay_ass, list) else \
        ([overlay_ass] if overlay_ass else [])
    for _overlay in _overlays:
        validate_local_path(_overlay, label="overlay file")
    if captions:
        validate_local_path(captions, label="captions file")
    width, height = PRESETS[preset]
    if segments is not None and len(segments) == 0:
        raise ValueError("EDL has no segments; refusing to render the whole video")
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
                    f"[v{index}]trim=start={segment.start:.3f}:end={segment.end:.3f},"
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
                    f"[v{index}]trim=start={segment.start:.3f}:end={segment.end:.3f},"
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
        video_chain = f"{video_in}{framing},fps={fps},setsar=1,format=yuv420p"
    if grade_filter:
        video_chain += f",{grade_filter}"
    overlays = overlay_ass if isinstance(overlay_ass, list) else ([overlay_ass] if overlay_ass else [])
    for overlay in overlays:
        video_chain += f",subtitles={_escape_filter_path(overlay)}"
    if captions:
        video_chain += f",subtitles={_escape_filter_path(captions)}"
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
            # loudnorm upsamples to 192 kHz and pads: resample back and
            # trim to the edited duration or the audio outlives the video.
            audio_chain += ",loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
            if edited_duration:
                audio_chain += (f",atrim=0:{edited_duration:.3f},"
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
    command = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-y",
        *local_input_args(),
        "-i",
        _safe_input_path(source),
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
        _safe_output_path(output),
    ]
    return command


def _with_nostdin(command: list[str]) -> list[str]:
    """Every FFmpeg invocation gets -nostdin: without it FFmpeg reads
    interactive commands (q, c...) from the terminal/agent stdin and a
    stray keystroke or piped input can abort or alter the render."""
    cmd = [str(arg) for arg in command]
    if not cmd:
        raise ValueError("empty FFmpeg command")
    exe = Path(cmd[0]).name.lower()
    if exe in {"ffmpeg", "ffmpeg.exe"} and "-nostdin" not in cmd:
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
    target.parent.mkdir(parents=True, exist_ok=True)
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
    for index in range(len(cmd) - 1, -1, -1):
        if cmd[index] in {str(output), "./" + str(output)}:
            cmd[index] = str(tmp)
            return cmd
    raise ValueError(
        f"FFmpeg command does not write to the declared output {output}")


def run_render(command: list[str], output: str | Path | None = None,
               verify=None) -> None:
    """Run FFmpeg with stdin closed; when ``output`` is given the media
    is written atomically (temp sibling + verify + replace), so a
    failed render never destroys a previous good output."""
    require_tool("ffmpeg")
    if output is None:
        cmd = materialize_filter_scripts(_with_nostdin(command))
        try:
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
        finally:
            cleanup_filter_scripts(cmd)
        return
    target = Path(output)
    with atomic_media_output(target, verify=verify) as tmp:
        cmd = materialize_filter_scripts(
            _retarget_output(command, target, tmp))
        try:
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
        finally:
            cleanup_filter_scripts(cmd)


def extract_audio(source: str | Path, output: str | Path) -> list[str]:
    """16 kHz mono WAV: the shape speech recognizers expect."""
    validate_local_path(source, label="extract-audio source")
    validate_output_extension(output, {".wav"}, label="extract-audio output")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    return [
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
    if isinstance(at_seconds, bool) \
            or not isinstance(at_seconds, (int, float)) \
            or not math.isfinite(at_seconds) or at_seconds < 0:
        raise ValueError(f"preview time must be finite and >= 0: {at_seconds!r}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    command = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{at_seconds:.3f}", *local_input_args(),
        "-i", _safe_input_path(source), "-frames:v", "1",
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
    return command
