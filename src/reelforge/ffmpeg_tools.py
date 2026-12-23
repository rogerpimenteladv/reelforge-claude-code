"""FFmpeg / FFprobe integration.

ReelForge never hides the render: every command is built as an argument
list, printed with ``--dry-run``, and safe to paste into PowerShell (Windows) or Terminal (Mac).
"""

from __future__ import annotations

import errno
import json
import math
import os
import re
import secrets
from contextlib import contextmanager
import shutil
import stat
import sys
import subprocess
import threading
from pathlib import Path
from typing import Any

from .core import (MAX_TIMELINE_SECONDS, PRESETS, Segment,
                   _replace_with_retry,
                   check_command_length,
                   cleanup_filter_scripts,
                   filter_complex_args, finite_float, local_input_args,
                   materialize_filter_scripts, require_distinct_output,
                   strip_c0, validate_local_path,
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
# ffprobe JSON is capped: -show_entries below already limits it to
# the fields probe() reads, but a file with a huge stream count must
# not make the agent buffer unbounded stdout/stderr.
MAX_PROBE_OUTPUT_BYTES = 8 * 1024 * 1024
# Only the fields probe() actually consumes. -show_format/-show_streams
# dumped every tag/chapter/disposition (GPS/title metadata included)
# into memory and logs for no reason.
_PROBE_ENTRIES = (
    "format=duration,size,format_name"
    ":stream=codec_type,codec_name,width,height,duration,"
    "sample_aspect_ratio,avg_frame_rate,r_frame_rate"
    ":stream_disposition=attached_pic"
    ":stream_tags=rotate"
    ":stream_side_data=rotation"
)
# SAR normalize: sar is 0 when unknown, and trunc(iw*0/2)*2 == 0 made
# scale=w=0 refuse the whole render. Guard to square pixels and keep
# an even width of at least 2.
_SAR_SCALE = "scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)':h=ih"
# Final audio is always stereo. A mono voice track used to stay mono
# through the render, and the later mix then negotiated the whole
# graph down to mono, collapsing stereo music to one channel.
# aformat forces format negotiation to insert the conversion:
# mono is duplicated to L/R, stereo passes through untouched
# (pan=stereo|c0=c0|c1=c0 would destroy a real stereo image), and
# wider layouts downmix. Mix chains must apply the same filter to
# every input (voice/music/SFX) before amix/sidechain.
STEREO_AUDIO_FILTER = "aformat=channel_layouts=stereo"
# Bottom platform-UI zone (Reels/TikTok/Shorts caption + actions):
# preview_command paints it from 78% of the height down, so burned
# overlays such as the progress bar must end at or above this line.
SAFE_ZONE_BOTTOM_FRACTION = 0.78


class ToolMissing(RuntimeError):
    pass


def sanitized_tool_env() -> dict[str, str]:
    """Environment for ffmpeg/ffprobe subprocesses.

    A planted FFREPORT makes FFmpeg truncate/overwrite an arbitrary
    file with its log (installers already strip it; the Python CLI
    path must too — doctor is pre-approved in allowed-tools).
    FONTCONFIG_FILE/PATH can redirect font cache writes."""
    env = dict(os.environ)
    for key in ("FFREPORT", "FONTCONFIG_FILE", "FONTCONFIG_PATH"):
        env.pop(key, None)
    return env


def _refuse_symlink_output(output: object, label: str) -> None:
    from .core import symlinked_components
    if symlinked_components(output):
        raise ValueError(
            f"{label} is a symlink (or under one): {output}; "
            "pass a real file path (not the link)")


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
    # A relative or cwd result (Windows PATH search) would execute
    # a planted ffmpeg.exe in a shared project folder.
    _resolved = Path(path)
    _cwd = Path.cwd().resolve()
    _parent = _resolved.resolve().parent
    # Refuse a tool planted anywhere under the project tree, except
    # the legitimate case cwd == the tool's own directory listed as
    # an absolute PATH entry (cd /usr/bin; ffmpeg is system-wide).
    _path_dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep)]
    _cwd_is_path_dir = any(
        d and Path(d).is_absolute() and Path(d).resolve() == _cwd
        for d in _path_dirs)
    _under_cwd = _parent == _cwd or _cwd in _parent.parents
    if not (_resolved.is_absolute() or path.startswith("/")) or \
            (_under_cwd and not (_parent == _cwd and _cwd_is_path_dir)):
        raise ToolMissing(
            f"{name} resolved to {path!r} inside the current "
            "folder; refusing to run a tool from the project "
            "directory. Install FFmpeg system-wide and put it on PATH.")
    return path


def safe_tool(name: str = "ffmpeg") -> str:
    """Tool path safe to PRINT in a dry-run command.

    Builders emit paste-ready commands; shutil.which() with "."
    on PATH returned ./ffmpeg (a planted binary in the project
    folder) and the dry-run printed it ready to paste. require_tool
    refuses cwd/relative results; on refusal/missing fall back to
    the bare name, which resolves via the user's real PATH.
    """
    try:
        return require_tool(name)
    except ToolMissing:
        return name


def _refuse_existing_non_regular(path: str | Path, *,
                                 label: str) -> None:
    """Refuse an EXISTING FIFO/directory/device/socket by name.

    Builders are also dry-run command printers, so a missing path is
    allowed (FFmpeg/ffprobe reports it at run time); but an existing
    non-regular path would block FFmpeg forever (FIFO), read a device,
    or fail obscurely, so it is refused here instead of reaching the
    command line. Symlinks are followed: a link to a regular file is
    a regular file.
    """
    validate_local_path(path, label=label)
    # Walk the whole symlink/junction chain BEFORE stat() follows
    # it (a -> b -> UNC must refuse, not just a direct link):
    # core.refuse_network_link validates each target as written.
    from .core import refuse_network_link
    refuse_network_link(path, label=label)
    try:
        info = Path(str(path)).stat()
    except (FileNotFoundError, NotADirectoryError):
        return  # absent: dry-run builders may still print the command
    except OSError as error:
        if error.errno == errno.ENAMETOOLONG:  # ENAMETOOLONG: cannot exist here;
            return  # the command-length check names the real problem
        from .core import _short_repr
        raise ValueError(
            f"{label} must be a regular file (cannot stat it: "
            f"{error.strerror or error}): "
            f"{_short_repr(str(path))}") from error
    if stat.S_ISREG(info.st_mode):
        return
    if stat.S_ISDIR(info.st_mode):
        kind = "directory"
    elif stat.S_ISFIFO(info.st_mode):
        kind = "FIFO"
    elif stat.S_ISCHR(info.st_mode) or stat.S_ISBLK(info.st_mode):
        kind = "device"
    elif stat.S_ISSOCK(info.st_mode):
        kind = "socket"
    else:
        kind = "non-regular file"
    from .core import _short_repr
    raise ValueError(
        f"{label} must be a regular file ({kind}): "
        f"{_short_repr(str(path))}")


def _stderr_tail(value: object, *, limit: int = 2000) -> str:
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
    elif isinstance(value, str):
        text = value
    else:
        text = ""
    # FFmpeg stderr echoes file metadata/paths: strip C0/ESC so a
    # crafted file cannot smuggle terminal escapes into logs via
    # the RuntimeError this tail is interpolated into. (core does
    # not import this module, so the top-level import is acyclic.)
    text = strip_c0(text).strip()
    return text[-limit:] if len(text) > limit else text


def _run_ffprobe_capped(argv: list[str], *, path: object,
                        cap: int = MAX_PROBE_OUTPUT_BYTES,
                        timeout: float = 60) -> str:
    """Run ffprobe buffering at most ``cap`` bytes per stream.

    subprocess.run(capture_output=True) buffered the WHOLE output
    and only then compared against the cap: a forged file making
    ffprobe emit gigabytes was already in memory before the check
    fired. Popen + reader threads enforce the cap DURING the read
    and kill ffprobe the moment either stream crosses it (stderr
    included: it is drained concurrently so a chatty ffprobe
    cannot deadlock on a full pipe either).
    """
    # A crafted filename must not smuggle terminal escapes into
    # the RuntimeErrors below either (see _stderr_tail).
    safe_path = strip_c0(str(path))
    try:
        proc = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, env=sanitized_tool_env(),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as error:
        raise RuntimeError(
            f"ffprobe could not run for {safe_path}: {error}") from error
    buffers: dict[str, bytearray] = {"stdout": bytearray(),
                                     "stderr": bytearray()}
    overflow: list[str] = []

    def _drain(name: str, stream) -> None:
        total = 0
        try:
            while True:
                chunk = stream.read(65536)
                if not chunk:
                    return
                total += len(chunk)
                if total > cap:
                    if name not in overflow:
                        overflow.append(name)
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    return
                buffers[name] += chunk
        except (OSError, ValueError):
            return

    readers = [
        threading.Thread(target=_drain, args=("stdout", proc.stdout),
                         daemon=True),
        threading.Thread(target=_drain, args=("stderr", proc.stderr),
                         daemon=True),
    ]
    for reader in readers:
        reader.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            proc.kill()
        except OSError:
            pass
        proc.wait()
    for reader in readers:
        reader.join(timeout=5)
    for stream in (proc.stdout, proc.stderr):
        try:
            stream.close()
        except (OSError, ValueError):
            pass
    if overflow:
        raise RuntimeError(
            f"ffprobe {overflow[0]} for {safe_path} exceeds the "
            f"{cap}-byte cap; refusing to buffer it")
    if timed_out:
        tail = _stderr_tail(bytes(buffers["stderr"]))
        raise RuntimeError(
            f"ffprobe timed out after {timeout:g}s for {safe_path}"
            + (f": {tail}" if tail else ""))
    if proc.returncode != 0:
        tail = _stderr_tail(bytes(buffers["stderr"]))
        raise RuntimeError(
            f"ffprobe failed for {safe_path} (exit {proc.returncode})"
            + (f": {tail}" if tail else ""))
    return bytes(buffers["stdout"]).decode("utf-8", errors="replace")


def probe(path: str | Path) -> dict[str, Any]:
    validate_local_path(path, label="probe input")
    # Existing non-regular inputs (FIFO/device) block ffprobe; a missing
    # path still gets ffprobe's own error (and mocked unit tests).
    _refuse_existing_non_regular(path, label="probe input")
    ffprobe = require_tool("ffprobe")
    stdout_text = _run_ffprobe_capped(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            _PROBE_ENTRIES,
            "-of",
            "json",
            *local_input_args(),
            _safe_input_path(path),
        ], path=path)
    try:
        data = json.loads(stdout_text)
    except (json.JSONDecodeError, RecursionError) as error:
        raise RuntimeError(f"ffprobe returned invalid JSON for {strip_c0(str(path))}: {error}") from error
    # Cover art in an MP3/M4A is a "video" stream with attached_pic=1:
    # it must never make an audio file pass as a video source.
    if not isinstance(data, dict):
        raise RuntimeError(f"ffprobe returned non-object JSON for {strip_c0(str(path))}")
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
        # Cap forged-probe strings: a megabyte codec_name would
        # ride into logs/JSON reports verbatim. Real codec names
        # are a few chars; 64 is generous.
        return value[:64] if isinstance(value, str) and value else None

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
    # Display-matrix side_data is authoritative; the legacy rotate
    # tag is the fallback. Tag-first let a stale rotate=0 mask a
    # real side_data rotation of -90 (portrait phone video probed
    # as landscape). Only EXACT multiples of 90 count: int(float())
    # truncated "90.9" to a fake quarter-turn.
    candidates: list[object] = []
    if isinstance(side_data, list):
        candidates += [item.get("rotation") for item in side_data
                       if isinstance(item, dict)]
    candidates.append(tags.get("rotate"))
    for candidate in candidates:
        if isinstance(candidate, bool) or candidate is None:
            continue
        if isinstance(candidate, int):
            # int(float(10**400)) OverflowErrors; name the field.
            finite_float(candidate, field="video.rotation")
        try:
            number = float(candidate)  # type: ignore[arg-type]
        except OverflowError as error:
            raise ValueError(
                f"video.rotation must be a finite number: {candidate!r}"
            ) from error
        except (TypeError, ValueError):
            continue
        if not math.isfinite(number):
            continue
        if number == int(number) and int(number) % 90 == 0:
            rotation = int(number) % 360
            break
    def _fps() -> float | None:
        # avg_frame_rate is the real rate (VFR included);
        # r_frame_rate is the container's nominal/max rate and is
        # only the fallback. ffprobe reports rationals ("30000/1001",
        # "0/0" when unknown). Preview/approval need the rate to
        # clamp a seek to the last frame's start: a seek after it
        # (but before the duration) extracts nothing.
        for field in ("avg_frame_rate", "r_frame_rate"):
            value = video.get(field)
            ratio = None
            if isinstance(value, (int, float)) \
                    and not isinstance(value, bool):
                ratio = finite_float(value, field=f"video.{field}")
            elif isinstance(value, str):
                parts = value.strip().split("/")
                if len(parts) == 2 and all(
                        part.strip().isascii()
                        and part.strip().isdigit() for part in parts) \
                        and all(len(part.strip().lstrip("0")) <= 7
                                for part in parts):
                    numerator, denominator = (int(part) for part in parts)
                    if numerator > 0 and denominator > 0:
                        ratio = numerator / denominator
                elif value.strip().replace(".", "", 1).isascii() \
                        and value.strip().replace(".", "", 1).isdigit():
                    ratio = float(value.strip())
            if ratio is not None and math.isfinite(ratio) \
                    and 0 < ratio <= 10_000:
                return round(ratio, 6)
        return None

    return {
        "path": str(path),
        # Same cap discipline as codec names (a real format list
        # like "mov,mp4,m4a,3gp,3g2,mj2" is well under 256).
        "format_name": fmt.get("format_name")[:256] if isinstance(
            fmt.get("format_name"), str) else "",
        "rotation": rotation,
        "duration": round(duration, 3),
        "video_duration": round(video_duration, 3),
        "audio_duration": round(audio_duration, 3),
        "width": _dimension(video.get("width"), "video.width"),
        "height": _dimension(video.get("height"), "video.height"),
        "sample_aspect_ratio": _sample_aspect_ratio(
            video.get("sample_aspect_ratio")),
        "fps": _fps(),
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
    _refuse_existing_non_regular(path, label="captions/overlay file")
    # subtitles= value passes two FFmpeg parsing levels (filtergraph, then
    # filter options): specials need backslashes at both levels and no
    # surrounding quotes. Verified with apostrophe/colon/brackets/;/,/=.
    text = str(Path(path).resolve())
    # Revalidate the RESOLVED path: the caller's string can be a
    # innocent local name whose symlink/junction target is a UNC/SMB
    # share (\\server\share, //server/share) or a Windows device.
    # validate_local_path on the unresolved string never saw it.
    if text.startswith("\\\\?\\"):
        # Extended-length prefix: \\?\C:\... is a local drive path,
        # \\?\UNC\server\share is network and stays refused below.
        rest = text[4:]
        if not rest.lower().startswith("unc\\"):
            text = rest
    validate_local_path(text, label="captions/overlay file")
    if sys.platform.startswith("win"):
        for component in re.split(r"[/\\]+", text):
            if component in ("", ".", "..") \
                    or re.fullmatch(r"[A-Za-z]:", component):
                continue
            stem = component.split(".")[0].strip().lower()
            if stem in {"con", "prn", "aux", "nul", "conin$",
                        "conout$"} \
                    or re.fullmatch(r"(?:com|lpt)[0-9¹²³]", stem) \
                    or ":" in component:
                from .core import _short_repr
                raise ValueError(
                    "captions/overlay file resolves to a Windows "
                    f"device/ADS component {_short_repr(component)}: "
                    f"{_short_repr(str(path))}")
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
    # Tuple accepted like segments (list|tuple): a tuple used to be
    # wrapped as ONE item and refused as a non-path downstream.
    items = overlay_ass if isinstance(overlay_ass, (list, tuple)) \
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
    overlay_ass: str | Path | list[str | Path] | tuple[str | Path, ...] | None = None,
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
        _refuse_existing_non_regular(_overlay, label="overlay file")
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
        _refuse_existing_non_regular(captions, label="captions file")
    width, height = PRESETS[preset]
    if segments is not None:
        if not isinstance(segments, (list, tuple)):
            # set/dict have __len__ but no slicing: segments[1:]
            # leaked a raw TypeError/KeyError downstream.
            from .core import _short_repr
            raise ValueError(
                f"segments must be a list of Segment: "
                f"{_short_repr(segments)}")
        # Cap BEFORE validating every segment: a 100k-entry forged
        # EDL must be refused by count, not after 100k validations
        # (and a cap breach must not be masked by a type error deep
        # in the list).
        if len(segments) == 0:
            raise ValueError(
                "EDL has no segments; refusing to render the whole video")
        if len(segments) > MAX_RENDER_SEGMENTS:
            raise ValueError(
                f"EDL has too many segments to render in one filter "
                f"graph: {len(segments)} (cap {MAX_RENDER_SEGMENTS}); "
                "split the edit into parts and render each part")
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
    parts: list[str] = []

    if segments:
        count = len(segments)
        split_v = "".join(f"[v{i}]" for i in range(count))
        parts.append(f"[0:v]split={count}{split_v}")
        if has_audio:
            split_a = "".join(f"[a{i}]" for i in range(count))
            parts.append(f"[0:a]asplit={count}{split_a}")
        concat_inputs = []
        # Common quantized duration per segment: video frames land on
        # the fps grid, audio on the sample grid, so an un-normalized
        # trim/atrim pair disagrees by up to a frame per segment and
        # concat accumulates that as A/V drift. Both sides are forced
        # to exactly frames/fps seconds before concat.
        segment_durations = [
            max(1, round((float(s.end) - float(s.start)) * fps)) / fps
            for s in segments]
        for index, segment in enumerate(segments):
            seg_dur = segment_durations[index]
            video_norm = (
                f"trim=end={seg_dur:.6f},"
                f"tpad=stop_mode=clone:stop_duration={seg_dur:.6f},"
                f"trim=end={seg_dur:.6f},setpts=PTS-STARTPTS")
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
                    f"[v{index}]{_SAR_SCALE},setsar=1,trim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"setpts=PTS-STARTPTS,split[fg{index}][bg{index}];"
                    f"[bg{index}]scale={width}:{height}:"
                    f"force_original_aspect_ratio=increase,crop={width}:{height},"
                    f"boxblur=20:5[bgb{index}];"
                    f"[fg{index}]scale={zw}:{zh}:"
                    f"force_original_aspect_ratio=decrease,"
                    f"crop=w='min(iw,{width})':h='min(ih,{height})'[fgs{index}];"
                    f"[bgb{index}][fgs{index}]overlay=(W-w)/2:(H-h)/2,"
                    f"fps={fps},setsar=1,{video_norm},"
                    f"format=yuv420p[vt{index}]"
                )
            else:
                parts.append(
                    f"[v{index}]{_SAR_SCALE},setsar=1,trim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"setpts=PTS-STARTPTS,{seg_framing},fps={fps},setsar=1,"
                    f"{video_norm},format=yuv420p[vt{index}]"
                )
            concat_inputs.append(f"[vt{index}]")
            if has_audio:
                parts.append(
                    f"[a{index}]atrim=start={segment.start:.3f}:end={segment.end:.3f},"
                    f"asetpts=PTS-STARTPTS,aresample=48000,"
                    f"apad=whole_dur={seg_dur:.6f},"
                    f"atrim=end={seg_dur:.6f},"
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
        video_chain = f"{video_in}{_SAR_SCALE},setsar=1,{framing},fps={fps},setsar=1,format=yuv420p"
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
        # Growing gold bar: a full-width color strip slid in from
        # the left by overlay (x re-evaluates every frame), over a
        # dim drawbox track. The old drawbox w='iw*min(t/ED,1)'
        # never grew on builds that evaluate drawbox geometry
        # once (its t= option is thickness, not time).
        # The bar sits at the bottom edge of the safe zone, not at
        # ih-10: the last 22% of a vertical canvas is covered by
        # the platform UI, so a bar there was invisible in-app.
        progress_y = int(height * SAFE_ZONE_BOTTOM_FRACTION) - 10
        video_chain += (
            f",drawbox=x=0:y={progress_y}:w=iw:h=10:"
            "color=0xFFD700@0.25:t=fill[vbase]"
        )
        parts.append(video_chain)
        parts.append(
            f"color=c=0xFFD700@0.95:s={width}x10:r={fps}"
            f":d={edited_duration:.3f},format=yuva420p[pbar]")
        parts.append(
            "[vbase][pbar]overlay="
            f"x='-W+W*min(t/{edited_duration:.3f},1)':y={progress_y}[vout]")
    else:
        video_chain += "[vout]"
        parts.append(video_chain)

    # With segments the edited duration is known even when the
    # caller omitted it: derive the quantized segment sum so the
    # final audio still gets its apad/atrim match instead of
    # drifting past (or ending before) the concatenated picture.
    final_duration = edited_duration
    if final_duration is None and segments:
        final_duration = sum(segment_durations)
    if has_audio:
        audio_chain = f"{audio_in}aresample=48000"
        if loudnorm:
            # loudnorm upsamples to 192 kHz and pads: resample back.
            audio_chain += ",loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
        if final_duration:
            # Match durations exactly: apad fills a source whose
            # audio track ends before the picture (short-audio
            # renders used to fail post-render verify and discard
            # the output), atrim cuts loudnorm/overlong audio.
            audio_chain += (f",apad,atrim=0:{final_duration:.6f},"
                            "asetpts=PTS-STARTPTS")
        # Stereo out, always (see STEREO_AUDIO_FILTER): a mono
        # source must not produce a mono render that later forces
        # the music mix down to mono with it.
        audio_chain += f",{STEREO_AUDIO_FILTER}[aout]"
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
    overlay_ass: str | Path | list[str | Path] | tuple[str | Path, ...] | None = None,
    progress_bar: bool = False,
    edited_duration: float | None = None,
    has_audio: bool = True,
    loudnorm: bool = True,
    crf: int = 18,
    grade_filter: str = "",
) -> list[str]:
    validate_local_path(source, label="render source")
    _refuse_existing_non_regular(source, label="render source")
    if captions is not None and isinstance(captions, (str, Path)) \
            and str(captions).strip():
        _refuse_existing_non_regular(captions, label="captions file")
    for _overlay in _overlay_list(overlay_ass):
        if isinstance(_overlay, (str, Path)) and str(_overlay).strip():
            _refuse_existing_non_regular(_overlay, label="overlay file")
    validate_output_extension(output, VIDEO_EXTENSIONS, label="render output")
    # -y would truncate the source/captions/overlay before FFmpeg
    # reads them; the CLI guards its paths, the builder must too.
    require_distinct_output(
        [("render source", source), ("captions file", captions)]
        + [("overlay file", overlay)
           for overlay in _overlay_list(overlay_ass)],
        output, output_label="render output")
    _refuse_symlink_output(output, "render output")
    _refuse_existing_non_regular(output, label="render output")
    if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError(f"crf must be an integer 0-51: {crf!r}")
    ffmpeg = safe_tool("ffmpeg")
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
        # -ac 2 is the encoder-side guard for the graph's stereo
        # aformat: the published file is 2-channel even if a future
        # graph change drops the filter.
        command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k",
                    "-ac", "2"]
    command += [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
        # Source metadata/chapters (GPS, title, device) must not
        # leak into the published render.
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        safe_output,
    ]
    command = check_command_length(command, label="render command")
    if not has_audio:
        # Same warning the cinema render prints: a source with no
        # audio track renders a silent file, and that must never
        # be discovered only after publishing. Stderr, so dry-run
        # command output on stdout stays paste-clean.
        print("warning: render source has no audio track (silent "
              "output); add voice/music with `reelforge mix render`",
              file=sys.stderr)
    return command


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
    # Absolute at entry (not resolve: a symlinked parent stays the
    # caller's chosen location): a chdir during the render must not
    # retarget the private dir, the verify, or the final replace.
    target = Path(output).absolute()
    validate_windows_output_path(target, label="media output")
    # Same rule as atomic_write_text, enforced here (not only by
    # CLI callers): never render through a symlinked/junction
    # ancestor -- the file would land outside the named folder,
    # and a junction swapped in mid-render could point at UNC.
    # refuse_network_link first (no stat through a UNC link).
    from .core import refuse_network_link, symlinked_components

    def _refuse_linked_ancestors() -> None:
        refuse_network_link(target, label="media output")
        linked = symlinked_components(target)
        # The target itself being a link is refused by
        # _refuse_non_regular with its own message; ancestors
        # are the escape this check exists for.
        ancestors = [c for c in linked if Path(c) != target]
        if ancestors:
            raise ValueError(
                f"media output is under a symlink/junction: "
                f"{ancestors[0]}; pass a real folder path "
                "(not the link)")

    _refuse_linked_ancestors()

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

    def _remove_private_tree() -> None:
        # FFmpeg/verify can leave siblings beside tmp (faststart
        # second pass, sidecars); a bare rmdir then failed silently
        # and leaked the whole .rf-media-* tree. Remove recursively,
        # but only after confirming the private dir itself was not
        # swapped for a symlink during the render: a planted link is
        # unlinked, never followed into its target.
        try:
            info = private.lstat()
        except OSError:
            return
        try:
            if stat.S_ISLNK(info.st_mode) \
                    or not stat.S_ISDIR(info.st_mode):
                private.unlink()
            else:
                shutil.rmtree(private, ignore_errors=True)
        except OSError:
            pass

    def _private_intact() -> bool:
        try:
            info = private.lstat()
        except OSError:
            return False
        return stat.S_ISDIR(info.st_mode) \
            and not stat.S_ISLNK(info.st_mode)

    tmp = private / _temp_sibling(target).name
    try:
        try:
            os.chmod(private, 0o700)
        except OSError:
            pass  # Windows ACLs: best-effort
        tmp.touch(exist_ok=False)
        yield tmp
        if not _private_intact():
            # Swapped for a symlink mid-render: verify/replace/unlink
            # through it would read/move/delete the link target's
            # files. Refuse; cleanup unlinks only the link itself.
            raise ValueError(
                f"media output staging dir {private} was replaced "
                "during the render; refusing to follow it")
        if verify is not None:
            verify(tmp)
        elif not tmp.exists() or tmp.stat().st_size == 0:
            raise ValueError(f"FFmpeg produced no output for {target}")
        # Preserve an existing target's mode AFTER rendering:
        # copying a 0444 target mode onto the temp first made the
        # render itself unwritable, and setuid/setgid bits must
        # never carry over to a fresh render.
        # A symlink/FIFO planted during the render must not be
        # silently replaced either (checked again at replace time),
        # and neither may an ancestor swapped for a link/junction.
        _refuse_linked_ancestors()
        _refuse_non_regular()
        try:
            if target.is_file():
                os.chmod(tmp, target.stat().st_mode & 0o777)
        except OSError:
            pass  # Windows ACLs: best-effort
        _replace_with_retry(tmp, target)
    except BaseException:
        if _private_intact():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise
    finally:
        _remove_private_tree()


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
    # Execute the validated absolute path, never the bare name:
    # on Windows CreateProcess searches the app/cwd directory
    # before PATH, so a planted ffmpeg.exe in a downloaded
    # project folder would run instead of the real FFmpeg.
    _ffmpeg_abs = require_tool("ffmpeg")
    if not (Path(_ffmpeg_abs).is_absolute()
            or _ffmpeg_abs.startswith("/")):
        _ffmpeg_abs = str(Path(_ffmpeg_abs).resolve())
    command = [_ffmpeg_abs, *command[1:]]
    check_command_length(command, label="ffmpeg command")
    if output is None:
        cmd = materialize_filter_scripts(_with_nostdin(command))
        try:
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL,
                           env=sanitized_tool_env(),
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
                           env=sanitized_tool_env(),
                           timeout=timeout)
        finally:
            cleanup_filter_scripts(cmd)


def extract_audio(source: str | Path, output: str | Path) -> list[str]:
    """16 kHz mono WAV: the shape speech recognizers expect."""
    validate_local_path(source, label="extract-audio source")
    _refuse_existing_non_regular(source, label="extract-audio source")
    validate_output_extension(output, {".wav"}, label="extract-audio output")
    require_distinct_output(
        [("extract-audio source", source)], output,
        output_label="extract-audio output")
    _refuse_symlink_output(output, "extract-audio output")
    _refuse_existing_non_regular(output, label="extract-audio output")
    ffmpeg = safe_tool("ffmpeg")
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
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        _safe_output_path(output),
    ]
    return check_command_length(command, label="extract-audio command")


def clamp_to_last_frame(at_seconds: float, duration: float | None,
                        fps: float | None) -> float:
    """Clamp a frame-extraction seek to the last frame's start.

    Frames start at k/fps; the last one starts before ``duration``
    but a seek after that start (e.g. 0.999s in a 1s/5fps clip,
    whose last frame starts at 0.8s) makes FFmpeg discard it and
    extract nothing, on both input and output seek. Unknown
    duration/fps leaves the seek unchanged.
    """
    if any(isinstance(v, bool) for v in (at_seconds, duration, fps)):
        raise ValueError(
            f"clamp_to_last_frame values must be numbers (not bool): "
            f"{at_seconds!r}, {duration!r}, {fps!r}")
    try:
        at = finite_float(at_seconds, field="preview time")
        total = finite_float(duration, field="duration") \
            if duration is not None else 0.0
        rate = finite_float(fps, field="fps") if fps is not None else 0.0
    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            f"clamp_to_last_frame values must be finite numbers: "
            f"{at_seconds!r}, {duration!r}, {fps!r}") from None
    if not (math.isfinite(at) and math.isfinite(total)
            and math.isfinite(rate)) or total <= 0 or rate <= 0:
        return at
    # Frame count: duration is the end of the last frame, so an
    # exact multiple N/fps holds N frames (last start (N-1)/fps);
    # the epsilon keeps float noise (5.0000000001) from inventing
    # a frame at the duration itself.
    frames = max(1, math.ceil(total * rate - 1e-6))
    last_start = (frames - 1) / rate
    return min(at, last_start)


def preview_command(
    source: str | Path,
    output: str | Path,
    *,
    at_seconds: float,
    safe_zones: bool = True,
    duration: float | None = None,
    fps: float | None = None,
) -> list[str]:
    """Extract one frame, optionally painting platform safe zones.

    Top ~12% and bottom ~22% are where Reels/TikTok/Shorts interfaces
    cover the video; captions and titles must live between them.
    """
    validate_local_path(source, label="preview source")
    _refuse_existing_non_regular(source, label="preview source")
    validate_output_extension(output, {".png", ".jpg", ".jpeg", ".webp"},
                              label="preview output")
    require_distinct_output(
        [("preview source", source)], output,
        output_label="preview output")
    _refuse_symlink_output(output, "preview output")
    _refuse_existing_non_regular(output, label="preview output")
    if isinstance(at_seconds, bool) \
            or not isinstance(at_seconds, (int, float)):
        raise ValueError(f"preview time must be finite and >= 0: {at_seconds!r}")
    if not isinstance(safe_zones, bool):
        raise ValueError(f"safe_zones must be a boolean: {safe_zones!r}")
    at_seconds = finite_float(at_seconds, field="preview time")
    if at_seconds < 0 or at_seconds > 7 * 24 * 3600:
        raise ValueError(
            f"preview time must be finite within 0-7d: {at_seconds!r}")
    for _label, _value in (("duration", duration), ("fps", fps)):
        if _value is not None and (isinstance(_value, bool)
                                   or not isinstance(_value,
                                                     (int, float))):
            raise ValueError(
                f"preview {_label} must be a number or None: "
                f"{_value!r}")
    # A seek after the last frame's start extracts nothing even
    # with output seek (FFmpeg discards that frame as too early):
    # clamp to the last frame start when duration/fps are known.
    # Callers that did not probe (direct library use) get the
    # clamp too when the source exists; a missing source stays a
    # dry-run command and a failed probe leaves FFmpeg to report
    # the real error at run time.
    try:
        _source_is_file = Path(str(source)).is_file()
    except OSError:
        _source_is_file = False  # e.g. ENAMETOOLONG: dry-run path
    if (duration is None or fps is None) and _source_is_file:
        try:
            _info = probe(source)
        except (OSError, RuntimeError, ValueError):
            _info = {}
        if duration is None:
            duration = _info.get("video_duration") \
                or _info.get("duration") or None
        if fps is None:
            fps = _info.get("fps")
    at_seconds = clamp_to_last_frame(at_seconds, duration, fps)
    ffmpeg = safe_tool("ffmpeg")
    command = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        *local_input_args(),
        "-i", _safe_input_path(source),
        # Output seek, clamped above to the last frame start;
        # microsecond precision so a high-fps last frame start
        # (e.g. 0.995833 at 240fps) is not rounded past itself.
        "-ss", f"{at_seconds:.6f}", "-frames:v", "1",
    ]
    if safe_zones:
        command += [
            "-vf",
            "drawbox=x=0:y=0:w=iw:h=ih*0.12:color=red@0.35:t=fill,"
            f"drawbox=x=0:y=ih*{SAFE_ZONE_BOTTOM_FRACTION:.2f}:w=iw:"
            f"h=ih*{1 - SAFE_ZONE_BOTTOM_FRACTION:.2f}:color=red@0.35:t=fill,"
            "drawbox=x=0:y=ih*0.12:w=iw:h=4:color=yellow@0.9:t=fill,"
            f"drawbox=x=0:y=ih*{SAFE_ZONE_BOTTOM_FRACTION:.2f}:w=iw:h=4:"
            "color=yellow@0.9:t=fill",
        ]
    # A preview frame must not carry the source's EXIF/GPS/title.
    command += ["-map_metadata", "-1", "-map_chapters", "-1",
                _safe_output_path(output)]
    return check_command_length(command, label="preview command")
