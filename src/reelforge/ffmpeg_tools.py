"""FFmpeg / FFprobe integration.

ReelForge never hides the render: every command is built as an argument
list, printed with ``--dry-run``, and safe to paste into PowerShell (Windows) or Terminal (Mac).
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import subprocess
from pathlib import Path
from typing import Any

from .core import PRESETS, Segment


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
            _safe_input_path(path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=60,
    )
    data = json.loads(result.stdout)
    video = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    audio = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {}
    )
    duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
    return {
        "path": str(path),
        "duration": round(duration, 3),
        "width": video.get("width"),
        "height": video.get("height"),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "has_audio": bool(audio),
        "has_video": bool(video),
        "size_bytes": int(data.get("format", {}).get("size") or 0),
    }


def _safe_output_path(path: str | Path) -> str:
    return _safe_input_path(path)


def _safe_input_path(path: str | Path) -> str:
    text = str(path)
    if text.startswith("-"):
        return "./" + text
    return text


def _escape_filter_path(path: str | Path) -> str:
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
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    if fit not in {"cover", "contain", "blur"}:
        raise ValueError("fit must be cover, contain or blur")
    if edited_duration is not None and (
            not math.isfinite(edited_duration) or edited_duration <= 0):
        raise ValueError(
            f"edited_duration must be finite and > 0: {edited_duration!r}")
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
            if fit == "blur" and zoom == 1.0:
                seg_framing = None  # handled with split labels below
            elif fit == "contain" and zoom == 1.0:
                seg_framing = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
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
                    f"[fg{index}]scale={width}:{height}:"
                    f"force_original_aspect_ratio=decrease[fgs{index}];"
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
            audio_chain += ",loudnorm=I=-14:TP=-1.5:LRA=11"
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
        "-hide_banner",
        "-y",
        "-i",
        _safe_input_path(source),
        "-filter_complex",
        graph,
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


def run_render(command: list[str]) -> None:
    require_tool("ffmpeg")
    subprocess.run(command, check=True)


def extract_audio(source: str | Path, output: str | Path) -> list[str]:
    """16 kHz mono WAV: the shape speech recognizers expect."""
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    return [
        ffmpeg,
        "-hide_banner",
        "-y",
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
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{at_seconds:.3f}", "-i", _safe_input_path(source), "-frames:v", "1",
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
