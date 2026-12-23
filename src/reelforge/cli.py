"""ReelForge command line interface.

Designed to be driven by a human in PowerShell (Windows) or Terminal
(Mac), or by Claude Code Desktop / Codex Desktop:
every step reads and writes plain JSON/text files inside the project folder,
so the whole edit is reviewable in Git.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import wave
import platform
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from . import __version__
from .core import (
    CAPTION_STYLES,
    PRESETS,
    analyze_transcript,
    build_edl,
    dump_json,
    load_words,
    remap_words,
    segments_from_edl,
    slugify,
    to_ass,
    to_srt,
    to_title_ass,
    _replace_with_retry,
    atomic_write_text,
    finite_float,
    local_input_args,
    read_bounded_text,
    require_regular_file,
    symlinked_components,
    validate_local_path,
    validate_output_extension,
    validate_windows_directory_path,
    validate_windows_output_path,
)
from .prompts import PROMPTS, get_prompt, list_prompts, search_prompts
from . import broll as broll_mod
from . import motion as motion_mod
from . import studio as studio_mod
from . import three_d as three_mod
from . import voice as voice_mod
from . import audio_mix as mix_mod
from . import benchmark as bench_mod
from . import retakes as retake_mod
from . import scenes as scenes_mod
from . import cinema as cinema_mod
from . import tracking as tracking_mod
from . import distribute as dist_mod
from . import mcp_server as mcp_mod
from . import qa as qa_mod
from . import styles as styles_mod
from .ffmpeg_tools import (
    ToolMissing,
    atomic_media_output,
    require_tool,
    build_render_command,
    clamp_to_last_frame,
    extract_audio,
    preview_command,
    probe,
    run_render,
    safe_tool,
)

PROJECT_TEMPLATE = {
    "version": 1,
    "name": "my-video",
    "source": "input/source.mp4",
    "transcript": "work/transcript.json",
    "preset": "reels",
    "fit": "cover",
    "fps": 30,
    "caption_style": "cinematic-gold",
    "max_gap": 0.45,
    "padding": 0.08,
    "progress_bar": True,
    "loudnorm": True,
    "output": "output/final.mp4",
}

CLAUDE_PROJECT_NOTES = """# Video project instructions for Claude Code

You are editing a real video in this folder, 100% through code.

1. Run `reelforge doctor` and `reelforge probe <source>` before editing.
2. Never cut inside a word. Pause cuts come from word timings
   (`reelforge plan`), and the EDL JSON is the reviewable source of truth.
3. Captions must be remapped onto the edited timeline
   (`reelforge captions work/transcript.json --edl work/edl.json
   -o work/captions.ass`).
4. Keep text out of platform safe zones; preview frames before the
   final render and check that faces are never covered.
5. Render with `reelforge render`, then probe the output and report
   duration, resolution and file size. Never promise virality or views.
6. Do not upload, publish or send the video anywhere without the
   owner's explicit approval in this session.

First interaction (same in Claude Code and Codex Desktop): offer
the companion ecosystem (`reelforge ecosystem catalog`, install
only what the owner approves), then ask for 1 of 3 modes:
1. Reference + narration (reference video(s) + narration text +
   voice sample with consent), 2. Edit with reference (reference
   + raw video), 3. Edit from scratch (raw video + style).
"""

AGENTS_PROJECT_NOTES = """# Video project instructions for Codex Desktop

Same rules as CLAUDE.md in this folder (read it first): doctor +
probe before editing, cuts from word timings, captions remapped
to the edited timeline, safe zones, render + probe + report,
never upload/publish without the owner's explicit approval.

First interaction: offer the companion ecosystem
(`reelforge ecosystem catalog`, install only what the owner
approves), then ask for 1 of 3 modes: 1. Reference + narration,
2. Edit with reference, 3. Edit from scratch. The engine is the
`reelforge` CLI on PATH; register its MCP server globally with
`codex mcp add reelforge -- /absolute/path/reelforge mcp` if the
tools are not already available.
"""


def _print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


# No "," or "@": in PowerShell a bare comma builds an array argument
# and a leading @ starts splatting/array literals.
_PS_SAFE = re.compile(r"^[A-Za-z0-9_%+=:./\\-]+$")


def _quote_cmd(command: list[str]) -> str:
    """Paste-safe command line for the current platform's shell.

    Windows means PowerShell: only inert allowlist tokens (paths, flags,
    numbers) stay raw; anything else ($, `, ;, &, |, (), {}, quotes,
    spaces, newlines) is single-quoted ('' = apostrophe), so "$(...)",
    "$HOME" or "; rm ..." in user text can never execute or expand on
    paste (list2cmdline is cmd.exe quoting, NOT safe in PowerShell).
    """
    if os.name == "nt":
        parts = []
        for arg in command:
            arg = str(arg)
            if arg and _PS_SAFE.match(arg):
                parts.append(arg)
            else:
                parts.append("'" + arg.replace("'", "''") + "'")
        # A quoted/path-like executable is an expression in PowerShell,
        # not an invocation: 'C:\Program Files\ffmpeg.exe' needs &.
        if parts and (parts[0].startswith("'") or "\\" in str(command[0])
                      or "/" in str(command[0])):
            return "& " + " ".join(parts)
        return " ".join(parts)
    return shlex.join(str(arg) for arg in command)


def _finite_float(value: str) -> float:
    try:
        return finite_float(value, field="number")
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            f"not a finite number: {value!r}") from error


def _parse_finite(value: str, *, field: str) -> float:
    """_finite_float for call sites outside argparse: there an
    ArgumentTypeError would escape main() as a raw traceback."""
    try:
        return finite_float(value, field=field)
    except ValueError:
        raise ValueError(f"{field} must be a finite number: {value!r}")


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be >= 1: {value!r}")
    return number


def _fold_name(name: str) -> str:
    """NFC + casefold: the name equality Windows/macOS filesystems
    actually apply (\"Vídeo.mp4\" NFC vs NFD, \"VIDEO\" vs \"video\")."""
    return unicodedata.normalize("NFC", name).casefold()


def _check_distinct(source: object, output: object) -> None:
    if not source or not output:
        return
    src, out = Path(str(source)), Path(str(output))
    # Before resolve()/exists()/samefile(): symlink/junction to
    # UNC touches SMB on Windows during the comparison itself.
    from .core import refuse_network_link
    refuse_network_link(src, label="input")
    refuse_network_link(out, label="output")
    # Windows and default macOS filesystems are case-insensitive (and
    # macOS is normalization-insensitive): "Video.mp4" and "video.mp4"
    # are the SAME file there, so compare normcase+casefold+NFC on
    # every platform, not just where resolve() already folds case.
    def _fold(path: Path) -> str:
        # normcase only folds separators on Windows; fold them here
        # too so "C:\\Video.mp4" vs "c:/video.mp4" collides on Mac.
        folded = os.path.normcase(
            str(path.resolve()).replace("\\", "/"))
        return _fold_name(folded)
    try:
        same = _fold(src) == _fold(out)
    except OSError as error:
        from .core import _short_repr
        raise ValueError(
            f"input/output path cannot be resolved "
            f"({_short_repr(str(source))} / {_short_repr(str(output))}): "
            f"{error.strerror or error}") from error
    _both_exist = False
    if not same:
        try:
            _both_exist = src.exists() and out.exists()
        except OSError:
            _both_exist = False
    if _both_exist:
        try:
            same = os.path.samefile(src, out)  # hardlink: resolve() misses it
        except OSError:
            same = False
    if same:
        raise ValueError(f"output must differ from input: {output}")


def _check_distinct_asset(asset: object, output: object) -> None:
    """Distinct from the asset AND its sidecar (<file>.json): writing a
    catalog/plan/render over a sidecar destroys license metadata."""
    _check_distinct(asset, output)
    if asset:
        path = Path(str(asset))
        _check_distinct(path.with_suffix(path.suffix + ".json"), output)


def _require_video(info: dict, source: object) -> None:
    # probe() always sets has_video; an absent key with a width is a
    # video (older/mocked probe dicts), explicit False is audio-only.
    if info.get("has_video") is False or not info.get("width"):
        raise ValueError(
            f"source has no video stream: {source}; render/preview/"
            "approval need a video file, not audio-only")


def _video_duration(info: dict) -> float:
    """Duration of the picture, not the container/audio track."""
    return finite_float(
        info.get("video_duration") or info.get("duration") or 0,
        field="video_duration")


def _verify_video_output(output: object) -> dict:
    """Post-render truth check: an empty/0s MP4 is a failure, never rc=0."""
    info = probe(output)
    audio_dur = info.get("audio_duration")
    if info.get("has_audio") and audio_dur:
        # Loudnorm padding must not leave audio outliving the
        # picture. Audio SHORTER than video is not a failure: a
        # source whose track ends early (or a silent tail) is a
        # playable render — builders apad+atrim to match durations,
        # and verify must never discard a good output for it.
        if finite_float(audio_dur, field="audio_duration") \
                - _video_duration(info) > 0.25:
            raise ValueError(
                f"render audio ({audio_dur}s) and video "
                f"({_video_duration(info)}s) durations diverge: {output}")
    if (not info.get("has_video") or not info.get("width")
            or _video_duration(info) <= 0):
        raise ValueError(
            f"render produced no playable video (duration="
            f"{info.get('duration')}s, width={info.get('width')}): "
            f"{output}; check that EDL/slots fall inside the source")
    return info


def _verify_audio_output(output: object) -> dict:
    info = probe(output)
    if not info.get("has_audio") or finite_float(
            info.get("audio_duration") or info.get("duration") or 0,
            field="audio_duration") <= 0:
        raise ValueError(f"render produced no playable audio: {output}")
    return info


def _run_media(command: list[str], output: object, kind: str = "video",
               timeout: float | None = None) -> None:
    """Atomic media write: temp sibling + verify + replace, so a failed
    render never destroys a previous good output. ``timeout=None``
    keeps run_render's generous default ceiling (6h); an explicit
    value (CLI --render-timeout) bounds and kills a hung FFmpeg."""
    verify = {"video": _verify_video_output,
              "audio": _verify_audio_output}.get(kind)
    target = Path(str(output))
    with atomic_media_output(target, verify=verify) as tmp:
        cmd = list(command)
        for index in range(len(cmd) - 1, -1, -1):
            # Path compare: sub//out, sub/./out (and sub\out on
            # Windows) are the same file the builder spelled
            # differently; string compare refused valid spellings.
            if Path(cmd[index]) == target:
                cmd[index] = str(tmp)
                break
        else:
            raise ValueError(
                f"FFmpeg command does not write to the declared output {target}")
        if timeout is None:
            run_render(cmd)
        else:
            run_render(cmd, timeout=timeout)


# Shared with core/other modules; core's walk also catches Windows
# junctions on Python 3.11 (no Path.is_junction before 3.12) via
# the reparse-point attribute.
_symlinked_components = symlinked_components


def _refuse_symlink_output(out: object, *, label: str) -> None:
    """Refuse an output that IS a symlink/junction or sits under
    one: the write would land outside the folder the user named
    (and could overwrite the source through the link)."""
    linked = _symlinked_components(out)
    if linked:
        raise ValueError(
            f"refusing to write {label} through symlink(s): "
            + ", ".join(linked)
            + "; remove the link or choose a real folder")


def _refuse_symlink_frames(frame_dir: Path, frames: list[Path]) -> None:
    """Approval/preview frames must never be written through symlinks:
    a linked frame dir/file would redirect frame writes outside the
    chosen output folder (and could overwrite the source)."""
    linked = []
    for _path in [frame_dir, *frames]:
        for _component in _symlinked_components(_path):
            if _component not in linked:
                linked.append(_component)
    if linked:
        raise ValueError(
            "refusing to write frames through symlink(s): "
            + ", ".join(linked) + "; remove the link or choose a real folder")


def _validate_writable_output(out: Path, *, label: str = "output") -> None:
    """Prove the output file can be written BEFORE any non-atomic
    side effect that points at it (approval frame promotion): an
    existing directory/FIFO at the output path, a file where the
    parent folder should be, or a read-only parent must fail here,
    not after the frames were already replaced."""
    validate_windows_output_path(out, label=label)
    _refuse_symlink_output(out, label=label)
    if os.path.lexists(out) and not out.is_file():
        raise ValueError(
            f"{label} exists and is not a regular file: {out}; "
            "choose another output path")
    parent = out.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ValueError(
            f"{label} folder is not writable: {parent} ({error})"
        ) from error
    if not parent.is_dir():
        raise ValueError(f"{label} folder is not a directory: {parent}")
    import tempfile
    try:
        fd, probe_path = tempfile.mkstemp(
            dir=str(parent), prefix=".rf-write-", suffix=".tmp")
    except OSError as error:
        raise ValueError(
            f"{label} is not writable: {out} ({error})") from error
    os.close(fd)
    try:
        os.unlink(probe_path)
    except OSError:
        pass


def _check_output_possible(out: object, *, label: str = "output") -> None:
    """Dry-run output sanity without side effects: an existing
    directory/FIFO at the output, or a file where a parent folder
    must be, fails now instead of rc=0 dry-run / raw Errno real."""
    if out is None:
        return
    validate_windows_output_path(out, label=label)
    _refuse_symlink_output(out, label=label)
    path = Path(str(out))
    if os.path.lexists(path) and not path.is_file():
        raise ValueError(
            f"{label} exists and is not a regular file: {path}; "
            "choose another output path")
    for parent in path.parents:
        if os.path.lexists(parent):
            if not parent.is_dir():
                raise ValueError(
                    f"{label} folder is not a directory: {parent}")
            break


def _check_segments_inside(segments, duration: float, source: object) -> None:
    # duration here is the VIDEO stream duration (see _video_duration).
    if duration and segments and max(seg.end for seg in segments) > duration + 0.05:
        raise ValueError(
            f"EDL segment ends at {max(seg.end for seg in segments):.2f}s, "
            f"beyond the source duration {duration:.2f}s ({source}); "
            "the plan does not match this video")


_GENERIC_TRANSCRIPT_STEMS = {
    "transcript", "transcription", "transcricao", "words", "captions",
    "legenda", "legendas", "t", "audio", "voice", "narration", "narracao",
}


def _basename(path: object) -> str:
    return re.split(r"[/\\]+", str(path))[-1]


def _check_edl_source(edl: dict, source: object, *,
                      transcript: bool = False) -> None:
    """Refuse an EDL built for a different video.

    Render/approval know the video path, so the EDL ``source``
    basename must match it. Transcript-only commands (captions,
    kinetic, studio, seo, retakes, broll plan) compare against the
    transcript stem — except generic names (transcript.json), which
    carry no video identity in the documented workflow. A URL/UNC
    EDL source is always refused.
    """
    raw = edl.get("source") if isinstance(edl, dict) else None
    if raw is None or raw == "":
        return
    if not isinstance(raw, str):
        raise ValueError(f"EDL source must be a string: {raw!r}")
    validate_local_path(raw, label="EDL source")
    if not source:
        return
    # _fold_name (NFC + casefold), not bare .lower(): an EDL built
    # for "Vídeo.mp4" (NFC) must match the NFD spelling macOS hands
    # back, and "STRASSE.mp4" must match "straße.mp4" (ß casefolds
    # to ss; lower() leaves it, refusing the same video).
    if transcript:
        stem = _fold_name(Path(str(source)).stem)
        if stem in _GENERIC_TRANSCRIPT_STEMS:
            return
        if _fold_name(Path(_basename(raw)).stem) != stem:
            raise ValueError(
                f"EDL was built for {_basename(raw)!r} but the transcript "
                f"is {Path(str(source)).name!r}; the plan does not match "
                "this video (rebuild it with `reelforge plan`)")
    elif _fold_name(_basename(raw)) != _fold_name(_basename(source)):
        raise ValueError(
            f"EDL was built for {_basename(raw)!r} but the source is "
            f"{_basename(source)!r}; the plan does not match this video "
            "(rebuild it with `reelforge plan`)")


def _require(args: argparse.Namespace, *names: str, usage: str) -> None:
    missing = [n for n in names if not getattr(args, n, None)]
    if missing:
        flags = ", ".join("--" + n.replace("_", "-") for n in missing)
        raise ValueError(f"missing required option(s): {flags}. Usage: {usage}")


def _load_json(path, label: str, expect: type = dict):
    """Load a JSON input file with an error that names the file/line.

    A bare JSONDecodeError ("Expecting value: line 1 column 1") does not
    tell the user which of their files is malformed.
    """
    text = read_bounded_text(path, label=label)
    try:
        # parse_constant: NaN/Infinity are not JSON; accepting them
        # deferred the failure to dump_json with no file named.
        def _reject_constant(constant):
            raise ValueError(
                f"invalid JSON constant {constant} in {label} "
                f"{path}; fix the file and retry")
        data = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"invalid JSON in {label} {path}: {error.msg} "
            f"(line {error.lineno}, column {error.colno}); fix the file "
            "and retry") from error
    except RecursionError as error:
        raise ValueError(f"{label} JSON is nested too deeply: {path}") from error
    except ValueError as error:
        # e.g. an integer past Python's int<->str digit cap.
        if label in str(error):
            raise
        raise ValueError(
            f"invalid JSON in {label} {path}: {error}; "
            "fix the file and retry") from error
    if not isinstance(data, expect):
        kind = "object" if expect is dict else "array"
        raise ValueError(
            f"{label} must be a JSON {kind}: {path} contains "
            f"{type(data).__name__}")
    return data


def _check_ext(output, allowed: set[str], label: str) -> None:
    if output:
        validate_output_extension(output, allowed, label=label)


VIDEO_EXT = {".mp4", ".mov", ".m4v"}
JSON_EXT = {".json"}
ASS_EXT = {".ass"}
HTML_EXT = {".html", ".htm"}


def _doctor_tool(name: str) -> str | None:
    try:
        return require_tool(name)
    except ToolMissing:
        return None


def cmd_doctor(_args: argparse.Namespace) -> int:
    checks: dict[str, object] = {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
        # require_tool, not shutil.which: doctor is pre-approved in
        # allowed-tools and EXECUTES what it resolves, so a planted
        # ffmpeg/ffprobe in the cwd (PATH containing ".") must be
        # refused here exactly as probe/render refuse it.
        "ffmpeg": _doctor_tool("ffmpeg"),
        "ffprobe": _doctor_tool("ffprobe"),
        "reelforge": __version__,
        "git": _doctor_tool("git"),
        "claude": _doctor_tool("claude"),
    }
    try:
        import faster_whisper  # noqa: F401

        checks["faster_whisper"] = "installed"
    except Exception as error:  # broken DLL raises OSError, not ImportError
        checks["faster_whisper"] = None
        checks["faster_whisper_error"] = f"{type(error).__name__}: {error}"
    missing: list[str] = []
    if sys.version_info < (3, 11):
        missing.append(f"python>=3.11 (running {platform.python_version()})")

    def _run(tool_path: str, *argv: str) -> tuple[int, str]:
        # Cap DURING the read (like _run_ffprobe_capped): a broken
        # or fake ffmpeg/ffprobe emitting gigabytes within the
        # timeout must not be buffered whole by capture_output.
        import threading as _threading
        _cap = 4 * 1024 * 1024
        try:
            from .ffmpeg_tools import sanitized_tool_env
            proc = subprocess.Popen(
                [tool_path, *argv], stdin=subprocess.DEVNULL,
                env=sanitized_tool_env(),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:
            return 1, ""
        _bufs: dict[str, bytearray] = {"o": bytearray(), "e": bytearray()}
        def _drain(key, stream):
            total = 0
            try:
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        return
                    total += len(chunk)
                    if total > _cap:
                        try:
                            proc.kill()
                        except OSError:
                            pass
                        return
                    _bufs[key] += chunk
            except (OSError, ValueError):
                return
        _threads = [_threading.Thread(target=_drain, args=(k, s),
                                      daemon=True)
                    for k, s in (("o", proc.stdout), ("e", proc.stderr))]
        for _t in _threads:
            _t.start()
        try:
            rc = proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
            proc.wait()
            return 1, ""
        for _t in _threads:
            _t.join(timeout=5)
        text = (_bufs["o"] + _bufs["e"]).decode(
            "utf-8", errors="replace")
        return rc, text

    for tool in ("ffmpeg", "ffprobe"):
        if not checks[tool]:
            checks[f"{tool}_version"] = None
            missing.append(tool)
            continue
        rc, text = _run(str(checks[tool]), "-version")
        first = text.splitlines()[0] if text.splitlines() else None
        checks[f"{tool}_version"] = first if rc == 0 else None
        if rc != 0 or not first:
            missing.append(f"{tool} (-version failed)")
    # A binary that merely EXISTS proves nothing: renders need the
    # libx264 encoder, libass subtitles and the gradients/loudnorm/
    # sidechaincompress filters. Report exactly what is missing.
    # Every filter the builders emit, not just the headline ones:
    # grades need eq/colorbalance/hue/unsharp/gblur, framing needs
    # setsar/format/fps/setpts, audio chains need aresample/asetpts/
    # volume/anull/null and the synth SFX need sine/anoisesrc/bandpass/
    # highpass/afade. A build missing one of these passed doctor
    # and then failed mid-render with "No such filter".
    capabilities = {"libx264": False, "aac": False, "png": False,
                    "mjpeg": False, "pcm_s16le": False, "libass": False,
                    "libwebp": False, "libmp3lame": False,
                    "flac": False, "libvorbis": False, "null": False,
                    "gradients": False, "loudnorm": False,
                    "sidechaincompress": False, "drawtext": False,
                    "subtitles": False, "xfade": False, "overlay": False,
                    "amix": False, "adelay": False, "concat": False,
                    "drawbox": False, "boxblur": False, "trim": False,
                    "atrim": False, "apad": False, "scale": False,
                    "crop": False, "pad": False, "split": False,
                    "asplit": False, "afade": False, "anoisesrc": False,
                    "anull": False, "aresample": False,
                    "asetpts": False, "bandpass": False,
                    "colorbalance": False, "eq": False, "format": False,
                    "fps": False, "gblur": False, "highpass": False,
                    "hue": False, "setpts": False, "setsar": False,
                    "sine": False, "unsharp": False, "volume": False,
                    "tpad": False, "color": False,
                    "filter_complex": False}
    ffmpeg_ok = bool(checks["ffmpeg"]) and not any(
        m.startswith("ffmpeg") for m in missing)
    if ffmpeg_ok:
        ffmpeg = str(checks["ffmpeg"])
        rc_enc, encoders = _run(ffmpeg, "-hide_banner", "-encoders")
        rc_fil, filters = _run(ffmpeg, "-hide_banner", "-filters")
        rc_cfg, buildconf = _run(ffmpeg, "-hide_banner", "-buildconf")
        filter_names = set()
        for line in filters.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] not in {"Filters:", "------"}:
                filter_names.add(parts[1])
        capabilities["libx264"] = rc_enc == 0 and bool(
            re.search(r"(?m)^\s*\S+\s+libx264\s", encoders))
        for _enc in ("aac", "png", "mjpeg", "pcm_s16le",
                     "libwebp", "libmp3lame", "flac", "libvorbis"):
            # Preview PNG/WebP, approval JPG, WAV extract/join and
            # the .mp3/.flac/.ogg audio outputs the CLI accepts
            # need these encoders; libx264+aac alone passed doctor
            # and then failed mid-command.
            capabilities[_enc] = rc_enc == 0 and bool(
                re.search(rf"(?m)^\s*\S+\s+{_enc}\s", encoders))
        capabilities["libass"] = (
            (rc_cfg == 0 and "--enable-libass" in buildconf)
            or "subtitles" in filter_names)
        for name in ("gradients", "loudnorm", "sidechaincompress",
                     "drawtext", "subtitles", "xfade", "overlay",
                     "amix", "adelay", "concat", "drawbox", "boxblur",
                     "trim", "atrim", "apad", "scale", "crop", "pad",
                     "split", "asplit", "afade", "anoisesrc", "anull",
                     "aresample", "asetpts", "bandpass",
                     "colorbalance", "eq", "format", "fps", "gblur",
                     "highpass", "hue", "setpts", "setsar", "sine",
                     "unsharp", "volume", "null", "tpad", "color"):
            capabilities[name] = rc_fil == 0 and name in filter_names
    # Long filter graphs go to a file via -/filter_complex (FFmpeg
    # 9.1 removed -filter_complex_script): report the form this
    # build will use so a too-old/broken FFmpeg is named here, not
    # mid-render. -h full lists -filter_complex on every build
    # that supports the -/ file form.
    checks["filter_graph_file_option"] = "-/filter_complex"
    if ffmpeg_ok:
        # Probe the -/ file form for real: "-filter_complex" is a
        # substring of -filter_complex_script/-threads on builds
        # too old for -/ (pre-7.0), which passed doctor and then
        # died mid-render on long graphs.
        import tempfile as _tf
        _probe_graph = None
        try:
            with _tf.NamedTemporaryFile(
                    "w", suffix=".txt", delete=False,
                    encoding="utf-8") as _fh:
                _fh.write("[0:v]null[out]")
                _probe_graph = _fh.name
            rc_h, _out = _run(
                ffmpeg, "-hide_banner", "-f", "lavfi",
                "-i", "color=size=16x16:rate=1:duration=0.1",
                "-/filter_complex", _probe_graph,
                "-map", "[out]", "-frames:v", "1",
                "-f", "null", "-")
            capabilities["filter_complex"] = rc_h == 0
        except OSError:
            capabilities["filter_complex"] = False
        finally:
            if _probe_graph:
                try:
                    os.unlink(_probe_graph)
                except OSError:
                    pass
    checks["capabilities"] = capabilities
    # Only a probed FFmpeg can be missing capabilities: a present but
    # broken binary already reports "ffmpeg (-version failed)" and
    # must not also duplicate every capability name into missing.
    for name, present in capabilities.items():
        if not present and ffmpeg_ok:
            missing.append(name)
    checks["missing"] = missing
    _warnings = []
    if not checks.get("faster_whisper"):
        _warnings.append(
            "local transcription unavailable: install the extra "
            "with pip install \"reelforge-claude-code[transcribe]\" "
            "before `reelforge transcribe`")
    if not checks.get("claude"):
        _warnings.append(
            "claude CLI not on PATH (only needed for the Claude "
            "Code plugin route; Codex Desktop uses AGENTS.md + MCP)")
    if not checks.get("git"):
        _warnings.append(
            "git not on PATH (needed to clone companion repos)")
    checks["warnings"] = _warnings
    if missing and all(
            m.startswith("python") for m in missing):
        checks["install_hint"] = (
            "Install Python 3.11+ (python.org / winget / brew) "
            "and rerun the ReelForge installer; FFmpeg is fine.")
    elif missing:
        # Exact install command per platform (same hint
        # require_tool gives), so the agent never improvises it.
        if sys.platform == "darwin":
            checks["install_hint"] = (
                "On Mac run ./install.sh (installs FFmpeg via brew; "
                "the lean brew ffmpeg lacks libass -- a full build "
                "such as ffmpeg-full provides subtitles/drawtext), "
                "then reopen Claude Code Desktop / Codex Desktop so "
                "it inherits the updated PATH.")
        elif sys.platform.startswith("win"):
            checks["install_hint"] = (
                "On Windows run "
                "scripts/windows/Setup-ReelForge.ps1 -Install, then "
                "reopen Claude Code Desktop / Codex Desktop so it "
                "inherits the updated PATH.")
        else:
            checks["install_hint"] = (
                "Install FFmpeg with your package manager and retry.")
    _print_json(checks)
    return 0 if not missing else 1


def cmd_init(args: argparse.Namespace) -> int:
    if not str(args.directory):
        raise ValueError(
            "init directory must not be empty; pass a real folder, "
            "e.g. `reelforge init my-video`")
    # Validate EVERY path before any side effect: a UNC/reserved/
    # trailing-dot directory must fail here, not after mkdirs.
    validate_windows_directory_path(args.directory,
                                    label="init directory")
    root = Path(args.directory)
    for _name in ("input", "work", "output", "assets", "project.json",
                  "CLAUDE.md", "AGENTS.md", ".gitignore"):
        validate_windows_output_path(root / _name, label="init path")
    # Never write through a symlink: a linked project folder/file would
    # redirect init's writes (even --force) outside the chosen folder.
    linked = []
    for _path in ([root]
                  + [root / name for name in
                     ("input", "work", "output", "assets",
                      "project.json", "CLAUDE.md", "AGENTS.md",
                      ".gitignore")]
                  + [root / folder / ".gitkeep"
                     for folder in ("input", "work", "output", "assets")]):
        for _component in _symlinked_components(_path):
            if _component not in linked:
                linked.append(_component)
    if linked:
        raise ValueError(
            "refusing to init through symlink(s): " + ", ".join(linked)
            + "; remove the link or choose a real folder")
    if root.exists() and not root.is_dir():
        raise ValueError(f"init target is not a directory: {root}")
    # Validate the TYPE of everything that already exists before any
    # mkdir/touch/write: a regular file where input/ should be, or a
    # directory named project.json, must fail here instead of midway
    # through init with half the project already created.
    for folder in ("input", "work", "output", "assets"):
        existing = root / folder
        if existing.exists() and not existing.is_dir():
            raise ValueError(
                f"init path exists and is not a directory: {existing}; "
                "remove or rename it and retry")
        keep = existing / ".gitkeep"
        if keep.exists() and not keep.is_file():
            raise ValueError(
                f"init path exists and is not a regular file: {keep}; "
                "remove or rename it and retry")
    for name in ("project.json", "CLAUDE.md", "AGENTS.md", ".gitignore"):
        existing = root / name
        if existing.exists() and not existing.is_file():
            raise ValueError(
                f"init path exists and is not a regular file: "
                f"{existing}; remove or rename it and retry")
    conflicts = [name for name in ("project.json", "CLAUDE.md", "AGENTS.md", ".gitignore")
                 if (root / name).exists()]
    if conflicts and not args.force:
        raise ValueError(
            "refusing to overwrite existing file(s): "
            + ", ".join(conflicts)
            + f" in {root}. Re-run with --force to replace them.")
    for folder in ("input", "work", "output", "assets"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / ".gitkeep").touch(exist_ok=True)
    project = dict(PROJECT_TEMPLATE, name=slugify(root.resolve().name))
    dump_json(project, root / "project.json")
    atomic_write_text(CLAUDE_PROJECT_NOTES, root / "CLAUDE.md")
    atomic_write_text(AGENTS_PROJECT_NOTES, root / "AGENTS.md")
    atomic_write_text(
        "input/*\noutput/*\nwork/*\n!*/.gitkeep\n"
        "*.mp4\n*.mov\n*.mkv\n*.webm\n"
        "*.wav\n*.mp3\n*.flac\n*.ogg\n*.m4a\n"
        ".env\n.env.*\n!.env.example\n"
        "consent.json\n",
        root / ".gitignore",
    )
    print(f"Project created at {root.resolve()}")
    print(f"Next: {_quote_cmd(['cd', args.directory])} — put your "
          "video in input/, then ask Claude Code / Codex Desktop "
          "to edit it,")
    print("or run: reelforge probe input/source.mp4")
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    _print_json(probe(args.source))
    return 0


def cmd_extract_audio(args: argparse.Namespace) -> int:
    _check_ext(args.output, {".wav"}, "extract-audio output")
    _check_distinct(args.source, args.output)
    require_regular_file(args.source, label="extract-audio source")
    command = extract_audio(args.source, args.output)
    if args.dry_run:
        _check_output_possible(args.output,
                               label="extract-audio output")
        print(_quote_cmd(command))
        return 0
    _run_media(command, args.output, "audio",
               timeout=getattr(args, "render_timeout", None))
    print(args.output)
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "plan output")
    _check_distinct(args.transcript, args.output)
    _check_distinct(args.source, args.output)
    words = load_words(args.transcript)
    duration = args.duration
    if args.source:
        info = probe(args.source)
        _require_video(info, args.source)
        source_duration = _video_duration(info)
        if duration is not None and source_duration \
                and duration > source_duration + 0.05:
            raise ValueError(
                f"--duration {duration}s exceeds the source duration "
                f"{source_duration}s ({args.source}); the plan would "
                "not match this video")
        if duration is None:
            duration = source_duration or None
    edl = build_edl(
        words,
        source=args.source or "",
        max_gap=args.max_gap,
        padding=args.padding,
        duration=duration,
        punch_in=args.punch_in,
    )
    if args.output:
        dump_json(edl, args.output)
        print(
            f"{len(edl['segments'])} segments, "
            f"{edl['source_duration']}s -> {edl['edited_duration']}s "
            f"({edl['removed_duration']}s of pauses removed) -> {args.output}"
        )
    else:
        _print_json(edl)
    return 0


def cmd_captions(args: argparse.Namespace) -> int:
    _check_ext(args.output, {"." + args.format}, "captions output")
    _check_distinct(args.transcript, args.output); _check_distinct(args.edl, args.output)
    words = load_words(args.transcript)
    if args.edl:
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.transcript, transcript=True)
        words = remap_words(words, segments_from_edl(edl))
        if not words:
            raise ValueError("no words survive the EDL; check the plan")
    width, height = PRESETS[args.preset]
    if args.format == "srt":
        content = to_srt(words)
    else:
        content = to_ass(
            words,
            width=width,
            height=height,
            style=args.style,
            font=args.font,
            highlight=not args.no_highlight,
        )
    if args.format == "ass":
        _sizes = [int(m) for m in re.findall(
            r"(?m)^Style:[^,]*,[^,]*,(\d+),", content)]
        _sizes += [int(m) for m in re.findall(r"\\fs(\d+)", content)]
        if _sizes and min(_sizes) < 48:
            print(f"warning: effective caption font size "
                  f"{min(_sizes)}px is below the 48px legibility "
                  "floor (a single very long word cannot wrap); "
                  "shorten it or split the card", file=sys.stderr)
    if args.output:
        target = atomic_write_text(content, args.output)
        print(f"{len(words)} words captioned -> {target}")
    else:
        print(content)
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    _check_ext(args.output, VIDEO_EXT, "render output")
    _check_distinct(args.source, args.output)
    _check_distinct(args.edl, args.output)
    _check_distinct(args.captions, args.output)
    _check_distinct(args.title_file, args.output)
    if len(args.overlay_ass or []) > 32:
        raise ValueError(
            f"too many --overlay-ass files: {len(args.overlay_ass)} (cap 32)")
    for overlay in args.overlay_ass or []:
        _check_distinct(overlay, args.output)
    if args.style and args.grade != "none":
        raise ValueError(
            "--style and --grade cannot be combined (the style already "
            "carries its grade); pass only one")
    for extra, allowed in [(args.captions, {".ass", ".srt"}),
                           (args.title_file, {".ass"})] + [
            (overlay, {".ass"}) for overlay in args.overlay_ass or []]:
        if extra:
            validate_local_path(extra, label="caption/overlay file")
            if _symlinked_components(extra):
                raise ValueError(
                    "caption/overlay file is a symlink/junction, "
                    f"not followed: {extra}; pass the real file")
            if not Path(extra).is_file():
                raise ValueError(
                    f"caption/overlay file not found (or not a regular "
                    f"file): {extra}")
            if Path(extra).suffix.lower() not in allowed:
                raise ValueError(
                    f"caption/overlay file must end in "
                    f"{'/'.join(sorted(allowed))}: {extra}")
    info = probe(args.source)
    _require_video(info, args.source)
    segments = None
    # Unknown duration probes as 0: pass None (builder treats 0 as an
    # invalid edited_duration), never a fake zero-length timeline.
    edited_duration = _video_duration(info) or None
    if args.edl:
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.source)
        segments = segments_from_edl(edl)
        _check_segments_inside(segments, edited_duration or 0, args.source)
        edited_duration = sum(s.duration for s in segments)
    if args.progress_bar and not edited_duration:
        raise ValueError(
            "--progress-bar needs a known video duration, but ffprobe "
            f"reported none for {args.source}; drop --progress-bar or "
            "render with an --edl (whose segments define the duration)")
    command = build_render_command(
        args.source,
        args.output,
        preset=args.preset,
        fit=args.fit,
        fps=args.fps,
        segments=segments,
        captions=args.captions,
        overlay_ass=([args.title_file] if args.title_file else []) + list(args.overlay_ass or []),
        progress_bar=args.progress_bar,
        edited_duration=edited_duration,
        has_audio=bool(info["has_audio"]),
        loudnorm=not args.no_loudnorm,
        crf=args.crf,
        grade_filter=(styles_mod.get_style(args.style)["grade_filter"]
                      if args.style else styles_mod.GRADES[args.grade]),
    )
    if args.dry_run:
        _check_output_possible(args.output, label="render output")
        print(_quote_cmd(command))
        return 0
    _run_media(command, args.output,
               timeout=getattr(args, "render_timeout", None))
    _print_json(_verify_video_output(args.output))
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "analyze output")
    _check_distinct(args.transcript, args.output)
    report = analyze_transcript(load_words(args.transcript), max_gap=args.max_gap)
    if args.output:
        dump_json(report, args.output)
        print(f"analysis ({report['words']} words) -> {args.output}")
    else:
        _print_json(report)
    return 0


def cmd_prompts(args: argparse.Namespace) -> int:
    if args.action in {"show", "search"} and not args.value:
        raise ValueError(f"usage: reelforge prompts {args.action} <{'id' if args.action=='show' else 'term'}>")
    if args.action == "show":
        prompt = get_prompt(args.value)
        print(f"# {prompt['title']}  [{prompt['category']}]")
        print(f"Objetivo: {prompt['goal']}\n")
        print(prompt["prompt"])
        return 0
    if args.action == "search":
        found = search_prompts(args.value)
    else:
        found = list_prompts(args.value)
        if args.value and not found:
            categories = sorted({p["category"] for p in PROMPTS})
            raise ValueError(
                f"unknown prompt category {args.value!r}; choose from "
                + ", ".join(categories))
    for prompt in found:
        print(f"{prompt['id']:24s} [{prompt['category']}] {prompt['title']}")
    print(f"\n{len(found)} prompts. Use: reelforge prompts show <id>")
    return 0


def cmd_title(args: argparse.Namespace) -> int:
    _check_ext(args.output, ASS_EXT, "title output")
    width, height = PRESETS[args.preset]
    content = to_title_ass(
        args.text,
        subtitle=args.subtitle,
        brand=args.brand,
        duration=args.duration,
        width=width,
        height=height,
    )
    if args.output:
        target = atomic_write_text(content, args.output)
        print(f"title card -> {target}")
    else:
        print(content)
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    validate_local_path(args.out_dir, label="preview out-dir")
    out_dir = Path(args.out_dir)
    if os.path.lexists(out_dir) and not out_dir.is_dir():
        raise ValueError(
            f"preview out-dir exists and is not a directory: {out_dir}; "
            "choose another --out-dir")
    info = probe(args.source)
    _require_video(info, args.source)
    duration = _video_duration(info)
    raw_times = args.times.split(",")
    if len(raw_times) > 100:
        raise ValueError(f"too many preview times: {len(raw_times)} (cap 100)")
    times = []
    for raw in raw_times:
        at = _parse_finite(raw, field="preview time")
        if at < 0 or at > 7 * 24 * 3600:
            raise ValueError(
                f"preview time must be within 0-7d: {raw!r}")
        if duration and at >= duration:
            raise ValueError(f"preview time {at}s is beyond the video duration {duration}s")
        times.append(at)
    if len({round(t, 3) for t in times}) != len(times):
        raise ValueError(f"duplicate preview times: {args.times!r}")
    outputs = [out_dir / f"frame-{at:08.3f}s.png" for at in times]
    for output in outputs:  # validate everything before any side effect
        _check_distinct(args.source, output)
    _refuse_symlink_frames(out_dir, outputs)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ValueError(
            f"preview out-dir is not writable: {out_dir} ({error})"
        ) from error
    _refuse_symlink_frames(out_dir, outputs)
    for output in outputs:
        _validate_writable_output(output, label="preview frame")
    for at, output in zip(times, outputs):
        _run_media(preview_command(args.source, output, at_seconds=at,
                                   safe_zones=not args.no_safe_zones,
                                   duration=duration or None,
                                   fps=info.get("fps")),
                   output, "image",
                   timeout=getattr(args, "render_timeout", None))
        print(output)
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "transcribe output")
    _check_distinct(args.source, args.output)
    validate_local_path(args.source, label="transcribe source")
    require_regular_file(args.source, label="transcribe source")
    _check_output_possible(args.output, label="transcribe output")
    _whisper_models = {
        "tiny", "tiny.en", "base", "base.en", "small", "small.en",
        "medium", "medium.en", "large", "large-v1", "large-v2",
        "large-v3", "large-v3-turbo", "turbo",
        "distil-small.en", "distil-medium.en", "distil-large-v2",
        "distil-large-v3",
    }
    if str(args.model) not in _whisper_models:
        raise ValueError(
            f"unknown whisper model {args.model!r}; choose from "
            f"{sorted(_whisper_models)} (arbitrary names would download "
            "an arbitrary Hugging Face repo; transcription is local, "
            "the chosen model downloads once on first use)")
    if not str(args.language).strip() or len(str(args.language)) > 35:
        raise ValueError(f"invalid language code: {args.language!r}")
    _revision = getattr(args, "model_revision", None)
    if _revision is not None and not re.fullmatch(
            r"[0-9a-f]{40}", str(_revision)):
        raise ValueError(
            "--model-revision must be a full 40-hex Hugging Face "
            f"commit hash: {_revision!r}")
    # huggingface_hub reads its env at IMPORT time (faster_whisper
    # imports it at module top), so clearing after the import is
    # too late: clear the whole HF/proxy/CA surface BEFORE importing
    # and fail closed if the hub is already loaded with inherited
    # env. Restored exactly after model construction below.
    if any(isinstance(getattr(sys.modules.get(_m), "__file__", None), str)
           for _m in ("huggingface_hub", "faster_whisper")):
        raise ToolMissing(
            "huggingface_hub was already imported in this process "
            "with inherited environment; run transcribe in a fresh "
            "process so HF endpoint/cache overrides cannot redirect "
            "the model download.")
    _hf_env = ("HF_ENDPOINT", "HUGGINGFACE_HUB_ENDPOINT",
               "HF_HUB_ENDPOINT", "HUGGINGFACE_ENDPOINT",
               "HF_HOME", "HUGGINGFACE_HUB_CACHE",
               "HF_HUB_CACHE", "HF_HUB_OFFLINE",
               "HUGGINGFACE_HUB_OFFLINE",
               "XDG_CACHE_HOME", "HF_TOKEN",
               "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH",
               "HF_XET_CACHE", "HF_ASSETS_CACHE",
               "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
               "NO_PROXY", "http_proxy", "https_proxy",
               "all_proxy", "no_proxy",
               "SSL_CERT_FILE", "SSL_CERT_DIR",
               "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")
    _hf_names = list(_hf_env) + [
        name for name in os.environ
        if name.startswith("HF_HUB_DISABLE_")]
    if os.name == "nt":
        _seen_names = set()
        _hf_names = [n for n in _hf_names
                     if not (n.upper() in _seen_names
                             or _seen_names.add(n.upper()))]
    _saved_hf = {name: os.environ.pop(name, None)
                 for name in _hf_names}
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        if sys.platform.startswith("win"):
            venv_hint = ".venv\\Scripts\\python.exe -m pip install 'faster-whisper>=1.0,<1.2'"
        elif sys.platform == "darwin":
            venv_hint = ".venv/bin/python -m pip install 'faster-whisper>=1.0,<1.2'"
        else:
            venv_hint = ".venv/bin/python -m pip install 'faster-whisper>=1.0,<1.2'"
        for _name, _value in _saved_hf.items():
            if _value is not None:
                os.environ[_name] = _value
        raise ToolMissing(
            "faster-whisper is not installed. Install the optional extra: "
            'pip install "reelforge-claude-code[transcribe]" '
            f"(inside .venv: {venv_hint}). "
            "Transcription then runs 100% locally."
        ) from error
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        _run_media(extract_audio(args.source, wav), wav, "audio",
                   timeout=getattr(args, "render_timeout", None))
        # HF/proxy/CA env was cleared before the faster_whisper
        # import above (hub reads env at import time); restore it
        # exactly after construction.
        try:
            _model_kwargs = ({"revision": _revision}
                             if _revision else {})
            model = WhisperModel(
                args.model, device="cpu", compute_type="int8",
                **_model_kwargs)
        finally:
            for _name, _value in _saved_hf.items():
                if _value is None:
                    os.environ.pop(_name, None)
                else:
                    os.environ[_name] = _value
        segments, info = model.transcribe(
            str(wav), language=args.language, word_timestamps=True
        )
        # Stream with caps DURING iteration: materializing everything
        # first lets a runaway transcription allocate unboundedly.
        out_segments = []
        total_words = 0
        segment_count = 0
        for segment in segments:
            segment_count += 1
            if segment_count > 100_000:
                raise ValueError(
                    "transcription produced too many segments (cap 100000)")
            # Count words WHILE iterating: a list comprehension over
            # segment.words materializes the whole segment before
            # the cap can fire.
            seg_words = []
            for w in (segment.words or []):
                total_words += 1
                if total_words > 200_000:
                    raise ValueError(
                        "transcription produced too many words (cap 200000)")
                seg_words.append(
                    {"word": w.word.strip(), "start": w.start,
                     "end": w.end})
            out_segments.append({
                "start": segment.start, "end": segment.end,
                "text": segment.text.strip(), "words": seg_words})
        data = {"language": info.language, "segments": out_segments}
    # Validate BEFORE writing: a transcript with no usable word timings
    # must never overwrite a previous good transcript.json.
    from .core import words_from_data
    words = words_from_data(data)
    dump_json(data, args.output)
    print(f"{len(words)} words transcribed locally -> {args.output}")
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    validate_windows_directory_path(args.input_dir,
                                    label="batch input directory")
    validate_windows_directory_path(args.output_dir,
                                    label="batch output directory")
    source_dir, output_dir = Path(args.input_dir), Path(args.output_dir)
    if _symlinked_components(source_dir):
        raise ValueError(
            f"batch input is a symlink/junction, not followed: "
            f"{source_dir}; pass the real folder")
    if not source_dir.is_dir():
        raise ValueError(f"batch input is not a directory: {source_dir}")
    # Iterate with counters and cap DURING the scan: materializing
    # (and sorting) a folder with millions of entries before checking
    # the 1000-video cap allocates exactly what the cap exists to stop.
    videos: list[Path] = []
    entries = 0
    for path in source_dir.iterdir():
        entries += 1
        if entries > 100_000:
            raise ValueError(
                "too many entries in batch input directory "
                f"{source_dir} (cap 100000); point batch at a folder "
                "of videos only")
        if path.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"} \
                and not path.is_symlink() and path.is_file():
            videos.append(path)
            if len(videos) > 1000:
                raise ValueError(
                    "too many videos in batch: >1000 (cap 1000)")
    videos.sort()
    if not videos:
        raise ValueError(f"no videos found in {source_dir}")
    _check_output_possible(output_dir / "probe.mp4",
                           label="batch output")
    if not args.dry_run:
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise ValueError(
                f"batch output directory is not usable: "
                f"{output_dir} ({error})") from error
    # Seed with what already lives in the output folder: a batch must
    # never overwrite an existing file (or a source, same-folder case).
    # Same counter discipline: never materialize an unbounded listing.
    # NFC+casefold, the same fold _check_distinct applies: plain
    # lower() misses NFD/NFC twins and ß/ss-style casefolds, which
    # are the SAME file on Windows/macOS and would be overwritten.
    used: set[str] = set()
    if output_dir.is_dir():
        existing = 0
        for entry in output_dir.iterdir():
            existing += 1
            if existing > 100_000:
                raise ValueError(
                    "too many entries in batch output directory "
                    f"{output_dir} (cap 100000)")
            used.add(_fold_name(entry.name))
    source_paths = {p.resolve() for p in videos}
    results, failures, planned = [], [], 0
    for video in videos:
        output = output_dir / f"{video.stem}-final.mp4"
        if _fold_name(output.name) in used:
            output = output_dir / f"{video.stem}-{video.suffix[1:].lower()}-final.mp4"
        counter = 2
        while _fold_name(output.name) in used:
            output = output_dir / f"{video.stem}-final-{counter}.mp4"
            counter += 1
        if output.resolve() in source_paths:
            raise ValueError(
                f"batch output would overwrite a source video: {output}")
        used.add(_fold_name(output.name))
        try:
            info = probe(video)
            _require_video(info, video)
            command = build_render_command(
                video, output, preset=args.preset, fit=args.fit,
                has_audio=bool(info["has_audio"]),
                # Same duration discipline as render: known picture
                # duration pads/trims audio to match; unknown (0)
                # stays None instead of failing the builder.
                edited_duration=_video_duration(info) or None,
            )
            if args.dry_run:
                _check_output_possible(output, label="batch output")
                print(_quote_cmd(command))
                planned += 1
                continue
            _run_media(command, output,
                       timeout=getattr(args, "render_timeout", None))
            results.append(_verify_video_output(output))
        except Exception as error:  # one bad file must not kill the batch
            failures.append({"source": str(video), "error": str(error)})
    if failures:
        # One JSON document on stdout (two broke json.load), and
        # dry-run counts planned, not a fake "0 ok".
        if args.dry_run:
            print(json.dumps({"failures": failures},
                             ensure_ascii=False), file=sys.stderr)
            print(f"batch: {planned} planned, "
                  f"{len(failures)} failed", file=sys.stderr)
        else:
            _print_json({"results": results, "failures": failures})
            print(f"batch: {len(results)} ok, "
                  f"{len(failures)} failed", file=sys.stderr)
        return 1
    if results:
        _print_json(results)
    return 0


def _write_text(content: str, output: str | None, label: str) -> int:
    if output:
        target = atomic_write_text(content, output)
        print(f"{label} -> {target}")
    else:
        print(content)
    return 0


def cmd_studio(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "studio output")
    _check_distinct(args.transcript, args.output); _check_distinct(args.edl, args.output)
    words = load_words(args.transcript)
    if args.edl:
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.transcript, transcript=True)
        words = remap_words(words, segments_from_edl(edl))
    plan = studio_mod.studio_plan(words, title=args.title, preset=args.preset)
    if args.output:
        dump_json(plan, args.output)
        print(f"{len(plan['scenes'])} scenes planned -> {args.output}")
    else:
        _print_json(plan)
    return 0


def cmd_motion(args: argparse.Namespace) -> int:
    _check_ext(args.output, ASS_EXT, "motion output")
    width, height = PRESETS[args.preset]
    if args.kind == "lower-third":
        content = motion_mod.lower_third_ass(args.text, args.subtitle,
                                             start=args.start, duration=args.duration,
                                             width=width, height=height)
    elif args.kind == "counter":
        content = motion_mod.counter_ass(args.text, args.value, start=args.start,
                                         duration=args.duration, prefix=args.prefix,
                                         suffix=args.suffix,
                                         decimals=getattr(args, "decimals", 0),
                                         width=width, height=height)
    elif args.kind == "chart":
        if args.duration + 2 > 3600:
            raise ValueError(
                f"--duration for `reelforge motion chart` must be "
                f"within (0, 3598]: the chart adds a 2s hold and "
                f"the layer cap is 3600s: {args.duration}")
        if not args.items.strip():
            raise ValueError(
                "motion chart needs --items 'label:10,outro:5'")
        items = []
        for raw in args.items.split(","):
            label, sep, value = raw.partition(":")
            if not sep or not label.strip() or not value.strip():
                raise ValueError(
                    f"motion chart item must be 'label:value': {raw!r}")
            items.append((label.strip(),
                          _parse_finite(value, field="chart value")))
        content = motion_mod.bar_chart_ass(args.text, items, start=args.start,
                                           duration=args.duration + 2,
                                           width=width, height=height)
    elif args.kind == "callout":
        content = motion_mod.callout_ass(args.text,
                                         x=getattr(args, "x", 0.72),
                                         y=getattr(args, "y", 0.34),
                                         start=args.start,
                                         duration=args.duration, width=width, height=height)
    else:  # progress
        content = motion_mod.progress_ring_ass(duration=args.duration,
                                               width=width, height=height)
    return _write_text(content, args.output, f"motion {args.kind}")


def cmd_kinetic(args: argparse.Namespace) -> int:
    _check_ext(args.output, ASS_EXT, "kinetic output")
    _check_distinct(args.transcript, args.output); _check_distinct(args.edl, args.output)
    words = load_words(args.transcript)
    if args.edl:
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.transcript, transcript=True)
        words = remap_words(words, segments_from_edl(edl))
    if not words:
        raise ValueError("no words survive the EDL; check the plan")
    width, height = PRESETS[args.preset]
    content = motion_mod.kinetic_typography_ass(words, width=width, height=height,
                                                style=args.style)
    return _write_text(content, args.output, f"kinetic {args.style}")


def cmd_broll(args: argparse.Namespace) -> int:
    _check_distinct(getattr(args, "base", None), args.output)
    _check_distinct(getattr(args, "plan", None), args.output)
    _check_distinct(getattr(args, "transcript", None), args.output)
    _check_distinct(getattr(args, "catalog", None), args.output)
    _check_ext(args.output,
               VIDEO_EXT if args.action == "render" else JSON_EXT,
               "broll output")
    if args.action == "plan" and args.catalog and args.folder:
        raise ValueError(
            "broll plan: --folder and --catalog conflict; pass "
            "--catalog to plan from a catalog file OR --folder to "
            "scan a folder, not both")
    if args.action == "scan":
        if args.output:
            _check_output_possible(args.output, label="broll output")
        catalog = broll_mod.scan_catalog(args.folder or "assets/broll")
        for asset in catalog:
            _check_distinct_asset(asset["path"], args.output)
        if args.dry_run:
            if args.output:
                _check_output_possible(args.output, label="broll output")
            _print_json(catalog)
            return 0
        if args.output:
            dump_json(catalog, args.output)
            print(f"{len(catalog)} assets cataloged -> {args.output}")
        else:
            _print_json(catalog)
        return 0
    if args.action == "plan":
        _require(args, "transcript",
                 usage="reelforge broll plan --transcript work/transcript.json")
        if args.output:
            _check_output_possible(args.output, label="broll output")
        words = load_words(args.transcript)
        if args.edl:
            edl = _load_json(args.edl, "EDL")
            _check_edl_source(edl, args.transcript, transcript=True)
            words = remap_words(words, segments_from_edl(edl))
        catalog = (_load_json(args.catalog, "b-roll catalog", list)
                   if args.catalog
                   else broll_mod.scan_catalog(args.folder or "assets/broll"))
        if not all(isinstance(asset, dict) for asset in catalog):
            raise ValueError("b-roll catalog entries must be JSON objects")
        plan = broll_mod.plan_broll(words, catalog, mode=args.mode or "pip",
                                    every_seconds=args.every)
        _check_distinct(args.transcript, args.output)
        _check_distinct(args.edl, args.output)
        _check_distinct(args.catalog, args.output)
        for asset in catalog:
            _check_distinct_asset(asset.get("path"), args.output)
        if args.dry_run:
            if args.output:
                _check_output_possible(args.output, label="broll output")
            _print_json(plan)
            return 0
        if args.output:
            dump_json(plan, args.output)
            print(f"{len(plan['slots'])} b-roll slots "
                  f"({plan['unmatched']} need assets) -> {args.output}")
        else:
            _print_json(plan)
        return 0
    _require(args, "plan", "base", "output",
             usage="reelforge broll render --plan work/broll.json "
                   "--base output/final.mp4 -o output/final-broll.mp4")
    _check_distinct(args.base, args.output)
    _check_distinct(args.plan, args.output)
    _check_output_possible(args.output, label="broll output")
    plan = _load_json(args.plan, "b-roll plan")
    if not isinstance(plan.get("slots", []), list) or not all(
            isinstance(slot, dict) for slot in plan.get("slots", [])):
        raise ValueError("b-roll plan slots must be a list of objects")
    for slot in plan.get("slots", []):
        _check_distinct_asset(slot.get("asset"), args.output)
        if slot.get("asset") and not args.dry_run:
            # Dry-run previews the command before assets are fetched;
            # a real render still refuses missing/FIFO slot assets.
            require_regular_file(slot["asset"],
                                 label="b-roll slot asset")
            # A forged plan must not compose arbitrary local media
            # (absolute/traversal path) into the output: assets live
            # under the project (cwd) or beside the plan file.
            _asset_resolved = Path(slot["asset"]).resolve()
            _roots = [Path.cwd().resolve(),
                      Path(args.plan).resolve().parent]
            if not any(_asset_resolved == _root
                       or _root in _asset_resolved.parents
                       for _root in _roots):
                raise ValueError(
                    "b-roll slot asset is outside the project and "
                    f"plan folders: {slot['asset']}; copy the asset "
                    "into the project (or beside the plan) first")
    # Dry-run may preview a command before the base exists; a real render
    # (or an existing base) is always probed and slot-checked.
    validate_local_path(args.base, label="b-roll base")
    if _symlinked_components(args.base):
        raise ValueError(
            "b-roll base is a symlink/junction, not followed: "
            f"{args.base}; pass the real file")
    base_info = probe(args.base) if (Path(args.base).exists()
                                     or not args.dry_run) else None
    if base_info is not None:
        _require_video(base_info, args.base)
    for slot in plan.get("slots", []):
        if base_info is not None and slot.get("asset"):
            base_duration = _video_duration(base_info)
            if not base_duration:
                # Probe duration 0 means unknown (cmd_render and
                # the builder call below treat it so): slot checks
                # against 0 refused every slot.
                continue
            if finite_float(slot.get("start", 0),
                            field="b-roll slot start") >= base_duration:
                raise ValueError(
                    f"b-roll slot starts at {slot['start']}s, beyond the base "
                    f"duration {base_duration}s; the plan does not "
                    "match this video")
            if finite_float(slot.get("end", 0),
                            field="b-roll slot end") > base_duration + 0.05:
                raise ValueError(
                    f"b-roll slot ends at {slot['end']}s, beyond the base "
                    f"duration {base_duration}s; the plan does not "
                    "match this video")
    _slots = plan.get("slots", [])
    _unmatched = sum(1 for slot in _slots if not slot.get("asset"))
    if _unmatched and _unmatched == len(_slots):
        print(f"warning: all {len(_slots)} b-roll slots have no asset; "
              "the render will contain no B-roll (base video only) — "
              "add assets to the plan or re-run `broll plan` with a "
              "populated catalog/folder", file=sys.stderr)
    elif _unmatched:
        print(f"warning: {_unmatched} of {len(_slots)} b-roll slots "
              "have no asset and will render without B-roll",
              file=sys.stderr)
    command = broll_mod.build_broll_command(
        args.base, plan, args.output, preset=args.preset, mode=args.mode,
        base_duration=(_video_duration(base_info) or None)
        if base_info is not None else None,
        has_audio=(bool(base_info.get("has_audio"))
                   if base_info is not None else None))
    if args.dry_run:
        _check_output_possible(args.output, label="broll output")
        print(_quote_cmd(command))
        return 0
    _run_media(command, args.output,
               timeout=getattr(args, "render_timeout", None))
    _print_json(_verify_video_output(args.output))
    return 0


def cmd_voice(args: argparse.Namespace) -> int:
    if args.action in {"consent", "plan"}:
        _check_ext(args.output, JSON_EXT, "voice output")
    if args.action == "consent":
        _check_distinct(args.sample, args.output)
        manifest = voice_mod.consent_manifest(
            speaker=args.speaker, owner=args.owner, purpose=args.purpose,
            sample=args.sample or "", commercial=args.commercial,
            providers=[args.provider] if args.provider else [],
            cloud_processing=bool(args.allow_cloud))
        for warning in manifest.get("warnings", []):
            print(f"warning: {warning}", file=sys.stderr)
        if args.output:
            dump_json(manifest, args.output)
            print(f"consent manifest -> {args.output}")
        else:
            _print_json(manifest)
        return 0
    if args.action == "qa":
        _require(args, "sample",
                 usage="reelforge voice qa --sample work/voice-sample.wav")
        _print_json(voice_mod.analyze_wav_sample(args.sample))
        return 0
    if args.action == "providers":
        _print_json(voice_mod.PROVIDERS)
        return 0
    _require(args, "sample",
             usage="reelforge voice plan --sample work/voice-sample.wav "
                   "--consent work/consent.json --text '...'")
    if not getattr(args, "consent", None):
        raise ValueError(
            "voice plan needs --consent <manifest.json>: clone "
            "commands are only generated against a recorded consent "
            "(create it with `reelforge voice consent --speaker ... "
            "--owner ... --purpose ... --sample <sample> "
            "-o work/consent.json`, then pass --consent "
            "work/consent.json)")
    _check_distinct(args.consent, args.output)
    _check_distinct(args.consent, args.voice_output)
    _manifest = _load_json(args.consent, "consent manifest")
    voice_mod.validate_consent_manifest(
        _manifest, sample=args.sample,
        commercial=bool(getattr(args, "commercial", False)),
        provider=args.provider or "xtts",
        purpose=args.purpose)
    _check_distinct(args.sample, args.output)
    _check_distinct(args.script, args.output)
    _check_distinct(args.output, args.voice_output)
    _check_distinct(args.sample, args.voice_output)
    _check_distinct(args.script, args.voice_output)
    if args.script and args.text:
        raise ValueError(
            "voice plan takes --text OR --script, not both "
            "(one would be silently ignored)")
    script = (read_bounded_text(args.script, label="voice script",
                                 cap=8 * 1024 * 1024)
              if args.script else args.text)
    if not script or not script.strip():
        raise ValueError("voice plan needs non-empty --text or --script")
    if args.script:
        _check_distinct(args.script, "work/voice-list.txt")
        _sp = Path(args.script).resolve()
        if _sp.parent == Path("work").resolve() and re.fullmatch(
                r"voice-.*\.(wav|mp3|txt)", _sp.name, re.IGNORECASE):
            raise ValueError(
                f"voice script {args.script!r} lives under work/ "
                "with a chunk/list name; setup would delete or "
                "overwrite it — move the script elsewhere")
    plan = voice_mod.provider_plan(
        args.provider or "xtts", sample=args.sample, script=script,
        output=args.voice_output, language=args.language,
        commercial=bool(getattr(args, "commercial", False)),
        consent_manifest=_manifest, purpose=args.purpose)
    plan["consent_manifest"] = args.consent
    plan["consent_speaker"] = _manifest.get("speaker")
    for warning in plan.get("warnings", []):
        print(f"warning: {warning}", file=sys.stderr)
    if args.output:
        dump_json(plan, args.output)
        print(f"voice plan ({args.provider or 'xtts'}, {len(plan['chunks'])} chunks) -> {args.output}")
    else:
        _print_json(plan)
    return 0


def cmd_3d(args: argparse.Namespace) -> int:
    if not isinstance(args.title, str) or not args.title.strip():
        raise ValueError("3d title must be non-empty")
    _check_ext(args.output,
               {"three": HTML_EXT, "blender": {".py"},
                "shotlist": JSON_EXT}[args.kind], "3d output")
    _check_distinct(args.model, args.output)
    _check_distinct(args.hdri, args.output)
    if args.kind == "three":
        return _write_text(
            three_mod.three_scene_html(args.title, args.subtitle,
                                       duration=args.duration),
            args.output, "three.js scene")
    if args.kind == "blender":
        for label, value in (("model", args.model), ("hdri", args.hdri)):
            if value:
                validate_local_path(value, label=f"3d {label}")
            from .core import symlinked_components as _linked3d
            if value and not _linked3d(value) \
                    and not Path(value).is_file():
                print(f"warning: 3d {label} not found yet: {value}; "
                      "the Blender script will fail until it exists",
                      file=sys.stderr)
        width, height = PRESETS[args.preset]
        return _write_text(
            three_mod.blender_script(args.title, model_path=args.model,
                                     hdri_path=args.hdri, width=width, height=height,
                                     frames=max(1, int(args.duration * 30))),
            args.output, "blender script")
    plan = three_mod.shot_list(args.title, duration=args.duration,
                               model_path=args.model, hdri_path=args.hdri)
    for warning in plan.get("warnings", []):
        print(f"warning: {warning}", file=sys.stderr)
    if args.output:
        dump_json(plan, args.output)
        print(f"shot list -> {args.output}")
    else:
        _print_json(plan)
    return 0


def cmd_prompts_export(args: argparse.Namespace) -> int:
    _check_ext(args.output,
               JSON_EXT if args.format == "json" else {".md", ".markdown"},
               "prompts-export output")
    if args.format == "json":
        content = json.dumps(PROMPTS, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    else:
        lines = ["# ReelForge prompt bank", "",
                 f"{len(PROMPTS)} copy-paste briefs for Claude Code Desktop and Codex Desktop (Windows and Mac).", ""]
        current = None
        for prompt in PROMPTS:
            if prompt["category"] != current:
                current = prompt["category"]
                lines += [f"## {current}", ""]
            lines += [f"### {prompt['title']} (`{prompt['id']}`)", "",
                      f"_{prompt['goal']}_", "", "```text", prompt["prompt"],
                      "```", ""]
        content = "\n".join(lines)
    return _write_text(content, args.output, f"prompt bank ({len(PROMPTS)})")



def cmd_tracking(args: argparse.Namespace) -> int:
    _check_ext(args.output,
               VIDEO_EXT if args.action == "render" else JSON_EXT,
               "tracking output")
    if args.action == "detect":
        _require(args, "source",
                 usage="reelforge tracking detect --source input/source.mp4 "
                       "-o work/detections.json")
        _check_distinct(args.source, args.output)
        if args.dry_run:
            # Dry-run is not a false-success: a URL/protocol source
            # or a missing/non-regular file must fail here, before
            # the reassuring print (same checks detect_faces_opencv
            # runs first on the real path).
            require_regular_file(args.source, label="tracking source")
            if args.output:
                _check_output_possible(args.output,
                                       label="tracking output")
            print(f"dry-run: would detect faces in {args.source} "
                  f"(local OpenCV Haar, boxes only) -> "
                  f"{args.output or 'stdout'}")
            return 0
        require_regular_file(args.source, label="tracking source")
        if args.output:
            _check_output_possible(args.output, label="tracking output")
        result = tracking_mod.detect_faces_opencv(args.source)
        if args.output:
            dump_json(result, args.output)
            print(f"{len(result['detections'])} detections -> {args.output}")
        else:
            _print_json(result)
        return 0
    _require(args, "detections",
             usage="reelforge tracking plan --detections work/detections.json "
                   "--source input/source.mp4")
    if args.action == "render":
        _require(args, "source", "output",
                 usage="reelforge tracking render --source input/source.mp4 "
                       "--detections work/detections.json -o output/tracked.mp4")
        _check_distinct(args.source, args.output)
    _check_distinct(args.detections, args.output)
    _check_distinct(args.source, args.output)
    if args.output:
        _check_output_possible(args.output, label="tracking output")
    detections = tracking_mod.load_detections(args.detections)
    info = probe(args.source) if args.source else {}
    if args.source:
        _require_video(info, args.source)
    if args.source and (args.width or args.height):
        # Explicit dimensions must AGREE with the probed source;
        # mixing them silently crops against the wrong frame.
        for flag, given, probed in (("--width", args.width, info.get("width")),
                                    ("--height", args.height, info.get("height"))):
            if given and probed and int(given) != int(probed):
                raise ValueError(
                    f"tracking {flag} {given} does not match the source "
                    f"dimension {probed} ({args.source}); pass only "
                    "--source or the correct dimensions")
    width = args.width or info.get("width")
    height = args.height or info.get("height")
    if args.source and _video_duration(info):
        limit = _video_duration(info)
        future = [d for d in detections if d["t"] > limit + 0.05]
        if future:
            raise ValueError(
                f"tracking detection at t={future[0]['t']}s is beyond "
                f"the source duration {limit}s ({args.source}); the "
                "detections do not match this video")
    if not width or not height:
        raise ValueError("tracking plan needs --source or --width/--height")
    # Phone portrait video: coded dimensions are landscape while
    # FFmpeg autorotates on render; rotation= swaps inside crop_path.
    path = tracking_mod.crop_path(
        detections, source_width=int(width), source_height=int(height),
        preset=args.preset,
        # Rotation comes from the source whenever --source is given,
        # even with explicit --width/--height (which must already
        # agree with the coded dimensions above): dropping it there
        # cropped rotated phone video against the wrong axes.
        rotation=(info.get("rotation") if args.source else None),
        # Anamorphic source: crop in display space (coded width
        # stretched by SAR), like rotation swaps the axes.
        sample_aspect_ratio=(info.get("sample_aspect_ratio")
                             if args.source else None),
        duration=(_video_duration(info) or None) if args.source else None)
    if args.action == "plan":
        if args.dry_run:
            if args.output:
                _check_output_possible(args.output,
                                       label="tracking output")
            _print_json(path)
            return 0
        if args.output:
            dump_json(path, args.output)
            print(f"{len(path['keyframes'])} crop keyframes -> {args.output}")
        else:
            _print_json(path)
        return 0
    command = tracking_mod.build_tracked_render_command(
        args.source, args.output, path, preset=args.preset,
        has_audio=bool(info.get("has_audio", True)),
        duration=_video_duration(info) or None)
    if args.dry_run:
        _check_output_possible(args.output, label="tracking output")
        print(_quote_cmd(command))
        return 0
    _run_media(command, args.output,
               timeout=getattr(args, "render_timeout", None))
    _print_json(_verify_video_output(args.output))
    return 0


def cmd_retakes(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "retakes output")
    _check_distinct(args.transcript, args.output)
    _check_distinct(args.edl, args.output)
    words = load_words(args.transcript)
    report = retake_mod.detect_retakes(words, threshold=args.threshold)
    if args.edl:
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.transcript, transcript=True)
        cleaned = retake_mod.apply_retakes_to_edl(edl, report)
        if args.output:
            dump_json(cleaned, args.output)
            print(f"{report['retakes_found']} retakes removed "
                  f"({report['removed_seconds']}s) -> {args.output}")
            return 0
        _print_json({"report": report, "edl": cleaned})
        return 0
    if args.output:
        dump_json(report, args.output)
        print(f"{report['retakes_found']} retakes -> {args.output}")
    else:
        _print_json(report)
    return 0


def cmd_mix(args: argparse.Namespace) -> int:
    _check_distinct(getattr(args, "video", None), args.output)
    _check_distinct(getattr(args, "music", None), args.output)
    _check_distinct(getattr(args, "studio", None), args.output)
    if args.action == "sfx":
        _check_ext(args.output, {".wav", ".mp3", ".m4a", ".ogg", ".flac"},
                   "mix output")
        _check_output_possible(args.output, label="mix sfx output")
        command = mix_mod.synth_sfx_command(args.kind, args.output)
        if getattr(args, "dry_run", False):
            _check_output_possible(args.output, label="mix sfx output")
            print(_quote_cmd(command))
            return 0
        _run_media(command, args.output, "audio",
                   timeout=getattr(args, "render_timeout", None))
        print(args.output)
        return 0
    _require(args, "video",
             usage="reelforge mix render --video output/final.mp4 "
                   "--music assets/music.mp3 -o output/final-mix.mp4")
    _check_distinct(args.video, args.output)
    _check_distinct(args.music, args.output)
    _check_distinct(args.studio, args.output)
    # Validate EVERYTHING (output ext, music, studio cues, probe, mix
    # command) before synthesizing any SFX file: a bad cue/music/output
    # must not leave half-synthesized assets behind.
    cues = []
    if args.studio:
        plan = _load_json(args.studio, "studio plan")
        cues = mix_mod.cue_sheet_from_studio(plan)
        for cue in cues:
            target = Path(args.sfx_dir) / f"{cue['kind']}.wav"
            _check_distinct(target, args.output)
            # Synthesizing over the video/music/studio input itself
            # would destroy it before the mix reads it.
            _check_distinct(target, args.video)
            _check_distinct(target, args.music)
            _check_distinct(target, args.studio)
            _linked_target = _symlinked_components(target)
            if _linked_target:
                raise ValueError(
                    "refusing to synthesize SFX through symlink(s): "
                    + ", ".join(_linked_target))
            _check_distinct(cue.get("path"), args.output)
    _check_ext(args.output, VIDEO_EXT, "mix output")
    _check_output_possible(args.output, label="mix output")
    if cues or str(args.sfx_dir) != "assets/sfx":
        # Only a mix that synthesizes SFX (or an explicitly passed
        # --sfx-dir) cares about the folder; a music-only mix must
        # not fail on an ambient assets/sfx. Checked BEFORE probing
        # the video so a symlinked dir is refused by name, not masked
        # by an ffprobe failure on an unrelated input.
        validate_local_path(args.sfx_dir, label="sfx directory")
        _linked_sfx = _symlinked_components(args.sfx_dir)
        if _linked_sfx:
            raise ValueError(
                f"refusing to synthesize SFX through symlinked "
                f"--sfx-dir: {args.sfx_dir} "
                f"({', '.join(_linked_sfx)}); remove the link or "
                "choose a real folder")
        if Path(args.sfx_dir).exists() \
                and not Path(args.sfx_dir).is_dir():
            raise ValueError(
                f"sfx directory is not a directory: {args.sfx_dir}")
    if args.music:
        validate_local_path(args.music, label="music file")
        if _symlinked_components(args.music):
            raise ValueError(
                "music file is a symlink/junction, not followed: "
                f"{args.music}; pass the real file")
        if not Path(args.music).exists():
            raise ValueError(f"music file not found: {args.music}")
        if not Path(args.music).is_file():
            # A directory fails inside FFmpeg; a FIFO blocks on open.
            raise ValueError(
                f"music must be a regular file: {args.music}")
    _info = probe(args.video)
    _require_video(_info, args.video)
    command = mix_mod.build_mix_command(
        args.video, args.output, music=args.music, cues=cues,
        sfx_dir=args.sfx_dir, music_volume=args.music_volume,
        has_audio=bool(_info["has_audio"]),
        duration=_video_duration(_info) or None)
    def _sfx_usable(target: Path) -> bool:
        # A pre-existing empty/corrupt SFX must be regenerated, never
        # fed to FFmpeg as if it were a valid sample.
        if not target.is_file() or target.stat().st_size == 0:
            return False
        try:
            _verify_audio_output(target)
        except Exception:
            return False
        return True

    if args.dry_run:
        _check_output_possible(args.output, label="mix output")
        for cue in cues:
            target = Path(args.sfx_dir) / f"{cue['kind']}.wav"
            if not target.exists():
                print(f"# dry-run note: {target} will be synthesized "
                      "before this command runs", file=sys.stderr)
        print(_quote_cmd(command))
        return 0
    for cue in cues:
        target = Path(args.sfx_dir) / f"{cue['kind']}.wav"
        if not _sfx_usable(target):
            _run_media(mix_mod.synth_sfx_command(cue["kind"], target),
                       target, "audio",
                       timeout=getattr(args, "render_timeout", None))
    _run_media(command, args.output,
               timeout=getattr(args, "render_timeout", None))
    _print_json(_verify_video_output(args.output))
    return 0


def cmd_scenes(args: argparse.Namespace) -> int:
    if args.action == "preview":
        _check_ext(args.output, HTML_EXT, "scene preview output")
    elif args.action == "export":
        _check_ext(args.output, JSON_EXT, "scenes export output")
    if args.action == "stats":
        _print_json(scenes_mod.library_stats())
        return 0
    if args.action in {"show", "preview", "search"} and not args.value:
        raise ValueError(f"usage: reelforge scenes {args.action} <id-or-term>")
    if args.action == "show":
        _print_json(scenes_mod.get_scene(args.value))
        return 0
    if args.action == "preview":
        scene = scenes_mod.get_scene(args.value)
        return _write_text(scenes_mod.scene_preview_html(scene), args.output,
                           f"scene preview {scene['id']}")
    if args.action == "export":
        _require(args, "output",
                 usage="reelforge scenes export -o work/scenes.json")
        count = scenes_mod.export_library(args.output)
        print(f"{count} scenes -> {args.output}")
        return 0
    found = (scenes_mod.search_scenes(args.value) if args.action == "search"
             else scenes_mod.scene_library())
    for scene in found[: args.limit]:
        print(f"{scene['id']:52s} {scene['title']}")
    print(f"\n{len(found)} scenes (showing {min(len(found), args.limit)}). "
          "Use: reelforge scenes show <id>")
    return 0


def cmd_benchmark(args: argparse.Namespace) -> int:
    _check_ext(args.output,
               JSON_EXT if args.format == "json" else {".md", ".markdown"},
               "benchmark output")
    if args.format == "json":
        report = bench_mod.benchmark_report()
        if args.output:
            dump_json(report, args.output)
            print(f"benchmark -> {args.output}")
        else:
            _print_json(report)
        return 0
    return _write_text(bench_mod.benchmark_markdown(), args.output, "benchmark")



def cmd_styles(args: argparse.Namespace) -> int:
    if args.action == "show":
        if not args.value:
            raise ValueError("usage: reelforge styles show <style-id>")
        _print_json(styles_mod.get_style(args.value))
        return 0
    for style in styles_mod.STYLES.values():
        print(f"{style['id']:22s} {style['name']:22s} captions={style['caption_style']:15s} "
              f"grade={style['grade']:15s} punch/{style['punch_in_every']}s sfx={style['sfx_density']}")
    print(f"\n{len(styles_mod.STYLES)} styles. Apply: reelforge render ... --style <id>")
    return 0


def _load_optional(path, label: str = "JSON input"):
    return _load_json(path, label) if path else None


def cmd_qa(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "qa output")
    _check_distinct(args.edl, args.output); _check_distinct(args.analysis, args.output); _check_distinct(args.studio, args.output); _check_distinct(args.captions, args.output)
    _captions_ass = None
    if args.captions:
        _check_ext(args.captions, ASS_EXT, "qa captions")
        from .core import read_bounded_text
        _captions_ass = read_bounded_text(
            args.captions, label="qa captions",
            cap=16_000_000)
    report = qa_mod.self_check(
        edl=_load_optional(args.edl, "EDL"),
        analysis=_load_optional(args.analysis, "analysis"),
        studio=_load_optional(args.studio, "studio plan"),
        caption_font_size=args.caption_size,
        captions_ass=_captions_ass, target_lufs=args.lufs)
    if args.output:
        dump_json(report, args.output)
        print(f"self-check {report['passed']}/{report['total']} -> {args.output}")
    else:
        _print_json(report)
    return 0 if report["verdict"] == "ready" else 1


def cmd_approval(args: argparse.Namespace) -> int:
    _check_ext(args.output, HTML_EXT, "approval output")
    _check_distinct(getattr(args,'source',None), args.output); _check_distinct(getattr(args,'edl',None), args.output)
    _check_output_possible(args.output, label="approval output")
    edl = _load_optional(args.edl, "EDL")
    _check_edl_source(edl, args.source)
    segments = segments_from_edl(edl)  # normalized/validated first
    if len(segments) > 512:
        raise ValueError(
            f"approval sheet would extract {len(segments)} frames "
            "(cap 512); approve a shorter EDL or split the edit")
    info = probe(args.source)
    _require_video(info, args.source)
    _check_segments_inside(segments, _video_duration(info), args.source)
    frames = []
    out = Path(args.output)
    frame_dir = out.parent / (out.stem + "-frames")
    frame_paths = [frame_dir / f"cut-{position:03d}.jpg"
                   for position in range(len(segments))]
    # Distinct from every canonical frame name, not just this
    # round's: the stale-frame cleanup unlinks cut-{len..511}.jpg,
    # so a source/EDL/output living at e.g. cut-100.jpg in the
    # frame dir would be deleted by a successful approval run.
    for index in range(512):
        frame_path = frame_dir / f"cut-{index:03d}.jpg"
        _check_distinct(args.source, frame_path)
        _check_distinct(args.edl, frame_path)
        _check_distinct(out, frame_path)
    _refuse_symlink_frames(frame_dir, frame_paths)
    for frame_path in frame_paths:
        if frame_path.exists() and not frame_path.is_file():
            # A directory at cut-NNN.jpg would break the sequential
            # promotion halfway, mixing old sheet with new frames.
            raise ValueError(
                "approval frame path exists and is not a regular "
                f"file: {frame_path}; remove it or choose another output")
    if frame_dir.exists() and not frame_dir.is_dir():
        raise ValueError(
            f"approval frame path exists and is not a directory: "
            f"{frame_dir}")
    # The sheet write is atomic, frame promotion is not: prove the
    # output is writable (and build the HTML) BEFORE extracting or
    # promoting anything, so a bad output path cannot leave the old
    # sheet pointing at new frames.
    _validate_writable_output(out, label="approval output")
    sheet_html = qa_mod.approval_sheet_html(
        edl, [f"{frame_dir.name}/cut-{position:03d}.jpg"
              for position in range(len(segments))])
    # Extract into a staging dir first: a failure mid-way must not
    # leave the previous sheet pointing at half-new frames, and stale
    # frames from a larger earlier approval are removed on success.
    frame_dir.parent.mkdir(parents=True, exist_ok=True)
    import tempfile as _tempfile
    staging = Path(_tempfile.mkdtemp(
        prefix=frame_dir.name + ".staging-",
        dir=str(frame_dir.parent)))
    _refuse_symlink_frames(staging, [])
    def safe(p):
        text = validate_local_path(p, label="approval input")
        return "./" + text if text.startswith("-") else text
    try:
        for position, segment in enumerate(segments):
            # Midpoint of a final short segment can sit after the
            # last frame's start (0.9 in a 1s/5fps clip, last frame
            # at 0.8): input seek then extracts nothing. Clamp to
            # the last frame start, like preview.
            at = clamp_to_last_frame(
                (segment.start + segment.end) / 2,
                _video_duration(info) or None, info.get("fps"))
            frame = staging / f"cut-{position:03d}.jpg"
            _run_media([safe_tool("ffmpeg"),
                        "-nostdin", "-hide_banner", "-y",
                        "-ss", f"{at:.6f}", *local_input_args(),
                        "-i", safe(args.source), "-frames:v", "1",
                        "-q:v", "4", safe(frame)], frame, "image",
                       timeout=getattr(args, "render_timeout", None))
            frames.append(f"{frame_dir.name}/{frame.name}")
        # Re-validate right before the non-atomic promotion: the
        # output may have become unwritable during extraction.
        _validate_writable_output(out, label="approval output")
        frame_dir.mkdir(parents=True, exist_ok=True)
        _refuse_symlink_frames(frame_dir, frame_paths)
        for frame_path in frame_paths:
            if frame_path.exists() and not frame_path.is_file():
                raise ValueError(
                    "approval frame path exists and is not a regular "
                    f"file: {frame_path}")
        for position in range(len(segments)):
            _replace_with_retry(staging / f"cut-{position:03d}.jpg",
                       frame_dir / f"cut-{position:03d}.jpg")
        # Only names a previous approval run could have generated
        # (canonical cut-NNN.jpg, NNN < the 512-frame cap): an open
        # cut-*.jpg glob deleted the user's own cut-999.jpg /
        # cut-0012.jpg / cut-holiday.jpg sitting in the frame dir.
        for index in range(len(segments), 512):
            stale = frame_dir / f"cut-{index:03d}.jpg"
            if stale.is_file() and not stale.is_symlink():
                stale.unlink()
    finally:
        # Re-validate: if staging was swapped for a symlink during
        # extraction, cleanup must not delete the target's files.
        _staging_safe = staging.is_dir() and not staging.is_symlink()
        for leftover in staging.glob("*") if _staging_safe else []:
            try:
                leftover.unlink()
            except OSError:
                pass
        try:
            staging.rmdir()
        except OSError:
            pass
    atomic_write_text(sheet_html, out)
    print(f"approval sheet ({len(frames)} cuts) -> {out}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    _check_ext(args.output,
               {".edl", ".txt"} if args.format == "cmx3600"
               else {".fcpxml", ".xml"}, "export output")
    _check_distinct(args.edl, args.output)
    edl = _load_optional(args.edl, "EDL")
    text = (qa_mod.export_cmx3600(edl) if args.format == "cmx3600"
            else qa_mod.export_fcpxml(edl))
    return _write_text(text, args.output, f"{args.format} timeline")


def cmd_cover(args: argparse.Namespace) -> int:
    _check_ext(args.output, ASS_EXT, "cover output")
    return _write_text(dist_mod.cover_ass(args.title, args.subtitle),
                       args.output, "cover ASS")


def cmd_seo(args: argparse.Namespace) -> int:
    _check_ext(args.output, JSON_EXT, "seo output")
    _check_distinct(args.transcript, args.output)
    _check_distinct(args.edl, args.output)
    words = load_words(args.transcript)
    timeline = "source"
    if args.edl:
        # Chapters/hook must land on the EDITED timeline the viewer
        # sees, not the raw source timeline with pauses still in it.
        edl = _load_json(args.edl, "EDL")
        _check_edl_source(edl, args.transcript, transcript=True)
        words = remap_words(words, segments_from_edl(edl))
        if not words:
            raise ValueError("no words survive the EDL; check the plan")
        timeline = "edited (EDL)"
    pack = dist_mod.seo_pack(words, niche=args.niche)
    pack["timeline"] = timeline
    if args.output:
        dump_json(pack, args.output)
        print(f"SEO pack -> {args.output}")
    else:
        _print_json(pack)
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    return mcp_mod.serve()


def cmd_ecosystem(args: argparse.Namespace) -> int:
    from . import ecosystem as eco
    if args.action == "onboard":
        if args.mode not in (1, 2, 3):
            raise ValueError(
                "usage: reelforge ecosystem onboard --mode 1|2|3 "
                "(1 reference+narration, 2 edit with reference, "
                "3 from scratch)")
        print(json.dumps(eco.onboard_plan(args.mode), indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(json.dumps(eco.catalog(args.mode or None), indent=2, ensure_ascii=False, allow_nan=False))
    return 0


def cmd_cinema(args: argparse.Namespace) -> int:
    if args.action == "templates":
        for name, (desc, easing, camera, palette) in cinema_mod.TEMPLATES.items():
            print(f"{name:22} {camera:10} {easing:18} {desc}")
        return 0
    _check_ext(args.output,
               {"plan": JSON_EXT, "player": HTML_EXT,
                "render": VIDEO_EXT}.get(args.action, set()),
               "cinema output") if args.action != "templates" else None
    templates = ([t.strip() for t in args.templates.split(",") if t.strip()]
                 if args.templates else None)
    plan = cinema_mod.build_plan(args.title, templates, args.seconds)
    if args.action == "plan":
        if args.dry_run:
            if args.output:
                _check_output_possible(args.output, label="cinema output")
            print(json.dumps(plan, indent=2, ensure_ascii=False,
                             allow_nan=False))
            return 0
        if args.output:
            dump_json(plan, args.output)
            print(f"cinema plan ({len(plan['scenes'])} scenes) -> {args.output}")
        else:
            print(json.dumps(plan, indent=2, ensure_ascii=False,
                             allow_nan=False))
        return 0
    if args.action == "player":
        args.output = args.output or "cinema.html"
        if args.dry_run:
            _check_output_possible(args.output,
                                   label="cinema player output")
            print(f"dry-run: would write cinema player -> {args.output}")
            return 0
        target = atomic_write_text(cinema_mod.html_player(plan), args.output)
        print(args.output); return 0
    args.output = args.output or "cinema.mp4"
    cmd = cinema_mod.render_command(plan, args.output)
    if args.dry_run:
        _check_output_possible(args.output, label="cinema output")
        print(_quote_cmd(cmd)); return 0
    require_tool("ffmpeg")
    # plan["duration"] already discounts the 0.5s crossfade overlap
    # between scenes; summing scene durations overstates the film.
    _total = float(plan.get("duration", 0))
    print(f"cinema render: {len(plan.get('scenes', []))} scenes, "
          f"{_total:.1f}s total -> {args.output}", file=sys.stderr)
    _run_media(cmd, args.output,
               timeout=getattr(args, "render_timeout", None))
    _verify_video_output(args.output)
    print("warning: cinema render has no audio track (silent "
          "MP4); add voice/music with `reelforge mix render`",
          file=sys.stderr)
    print(args.output); return 0


def _add_render_timeout(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--render-timeout", type=_finite_float, default=None,
        help="Kill FFmpeg after this many seconds "
             "(default: generous 6h ceiling)")


def build_parser() -> argparse.ArgumentParser:
    # allow_abbrev=False everywhere: "--out" silently meaning
    # --output (or "--dur" --duration) makes scripts depend on
    # which flags exist today; an abbreviation that is unique now
    # breaks or changes meaning when a flag is added.
    parser = argparse.ArgumentParser(
        prog="reelforge",
        description="Code-only video editing for Claude Code Desktop and Codex Desktop (Windows and Mac).",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(
        dest="command", required=True,
        parser_class=lambda **kwargs: argparse.ArgumentParser(
            allow_abbrev=False, **kwargs))

    sub.add_parser("doctor", help="Check Python, FFmpeg and FFprobe").set_defaults(
        func=cmd_doctor
    )

    init = sub.add_parser("init", help="Create a video project folder")
    init.add_argument("directory")
    init.add_argument("--force", action="store_true",
                      help="Overwrite existing project.json/CLAUDE.md/.gitignore")
    init.set_defaults(func=cmd_init)

    probe_cmd = sub.add_parser("probe", help="Inspect a media file as JSON")
    probe_cmd.add_argument("source")
    probe_cmd.set_defaults(func=cmd_probe)

    audio = sub.add_parser("extract-audio", help="Extract 16 kHz mono WAV for transcription")
    audio.add_argument("source")
    audio.add_argument("output")
    audio.add_argument("--dry-run", action="store_true")
    _add_render_timeout(audio)
    audio.set_defaults(func=cmd_extract_audio)

    plan = sub.add_parser("plan", help="Build an EDL that removes long pauses")
    plan.add_argument("transcript", help="Word-timing JSON (faster-whisper style)")
    plan.add_argument("--source", help="Source video, used for exact duration")
    plan.add_argument("--duration", type=_finite_float)
    plan.add_argument("--max-gap", type=_finite_float, default=0.45)
    plan.add_argument("--padding", type=_finite_float, default=0.08)
    plan.add_argument("--punch-in", action="store_true",
                      help="Alternate a light zoom per segment")
    plan.add_argument("-o", "--output")
    plan.set_defaults(func=cmd_plan)

    captions = sub.add_parser("captions", help="Generate ASS or SRT captions")
    captions.add_argument("transcript")
    captions.add_argument("--edl", help="Remap captions onto the edited timeline")
    captions.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    captions.add_argument(
        "--style",
        choices=CAPTION_STYLES,
        default="cinematic-gold",
    )
    captions.add_argument("--font", default="Arial")
    captions.add_argument("--format", choices=["ass", "srt"], default="ass")
    captions.add_argument("--no-highlight", action="store_true")
    captions.add_argument("-o", "--output")
    captions.set_defaults(func=cmd_captions)

    render = sub.add_parser("render", help="Render the final video with FFmpeg")
    render.add_argument("source")
    render.add_argument("output")
    render.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    render.add_argument("--fit", choices=["cover", "contain", "blur"], default="cover")
    render.add_argument("--fps", type=_positive_int, default=30)
    render.add_argument("--edl")
    render.add_argument("--captions", help="ASS caption file to burn in")
    render.add_argument("--title-file", help="Title/lower-third ASS from `reelforge title`")
    render.add_argument("--overlay-ass", action="append", default=[],
                        help="Extra ASS layer (motion/kinetic); repeatable")
    render.add_argument("--progress-bar", action="store_true")
    render.add_argument("--no-loudnorm", action="store_true")
    render.add_argument("--crf", type=int, default=18)
    render.add_argument("--dry-run", action="store_true")
    render.add_argument("--style", choices=sorted(styles_mod.STYLES),
                        help="Style grade recipe (caption style/cadence shown by `reelforge styles`)")
    render.add_argument("--grade", choices=sorted(styles_mod.GRADES), default="none")
    _add_render_timeout(render)
    render.set_defaults(func=cmd_render)

    analyze = sub.add_parser("analyze", help="Editorial analytics for a transcript")
    analyze.add_argument("transcript")
    analyze.add_argument("--max-gap", type=_finite_float, default=0.45)
    analyze.add_argument("-o", "--output", help="Write the analysis JSON here")
    analyze.set_defaults(func=cmd_analyze)

    prompts = sub.add_parser("prompts", help="Prompt bank for Claude Code + Codex Desktop")
    prompts.add_argument("action", nargs="?", default="list", choices=["list", "show", "search"])
    prompts.add_argument("value", nargs="?", default=None,
                         help="Category (list), prompt id (show) or term (search)")
    prompts.set_defaults(func=cmd_prompts)

    title = sub.add_parser("title", help="Generate a title/lower-third ASS card")
    title.add_argument("text")
    title.add_argument("--subtitle", default="")
    title.add_argument("--brand", default="")
    title.add_argument("--duration", type=_finite_float, default=3.0)
    title.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    title.add_argument("-o", "--output")
    title.set_defaults(func=cmd_title)

    preview = sub.add_parser("preview", help="Extract frames with safe-zone overlay")
    preview.add_argument("source")
    preview.add_argument("--times", required=True, help="Comma-separated seconds, e.g. 1,5,9")
    preview.add_argument("--out-dir", default="work/preview")
    preview.add_argument("--no-safe-zones", action="store_true")
    _add_render_timeout(preview)
    preview.set_defaults(func=cmd_preview)

    transcribe = sub.add_parser("transcribe", help="Local transcription (faster-whisper)")
    transcribe.add_argument("source")
    transcribe.add_argument("-o", "--output", default="work/transcript.json")
    transcribe.add_argument("--model", default="small")
    transcribe.add_argument(
        "--model-revision", default=None,
        help="pin the Hugging Face model download to this full "
             "40-hex commit hash (default: the Systran repo HEAD)")
    transcribe.add_argument("--language", default="pt")
    _add_render_timeout(transcribe)
    transcribe.set_defaults(func=cmd_transcribe)

    batch = sub.add_parser("batch", help="Render every video in a folder")
    batch.add_argument("input_dir")
    batch.add_argument("output_dir")
    batch.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    batch.add_argument("--fit", choices=["cover", "contain", "blur"], default="cover")
    batch.add_argument("--dry-run", action="store_true")
    _add_render_timeout(batch)
    batch.set_defaults(func=cmd_batch)
    studio = sub.add_parser("studio", help="Storyboard + cue sheet from a transcript")
    studio.add_argument("transcript")
    studio.add_argument("--edl")
    studio.add_argument("--title", default="")
    studio.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    studio.add_argument("-o", "--output")
    studio.set_defaults(func=cmd_studio)

    motion = sub.add_parser("motion", help="Motion graphics ASS layers")
    motion.add_argument("kind", choices=["lower-third", "counter", "chart", "callout", "progress"])
    motion.add_argument("text", nargs="?", default="")
    motion.add_argument("--subtitle", default="")
    motion.add_argument("--value", type=_finite_float, default=0.0)
    motion.add_argument("--prefix", default="")
    motion.add_argument("--suffix", default="")
    motion.add_argument("--decimals", type=int, default=0,
                        help="counter: decimal places (integer 0-4)")
    motion.add_argument("--x", type=_finite_float, default=0.72,
                        help="callout: anchor x within 0-1")
    motion.add_argument("--y", type=_finite_float, default=0.34,
                        help="callout: anchor y within 0-1")
    motion.add_argument("--items", default="", help="chart: 'label:10,outro:5'")
    motion.add_argument("--start", type=_finite_float, default=0.0)
    motion.add_argument("--duration", type=_finite_float, default=3.0)
    motion.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    motion.add_argument("-o", "--output")
    motion.set_defaults(func=cmd_motion)

    kinetic = sub.add_parser("kinetic", help="Kinetic typography ASS from word timings")
    kinetic.add_argument("transcript")
    kinetic.add_argument("--edl")
    kinetic.add_argument("--style", choices=["impact", "cascade", "orbit", "minimal"],
                         default="impact")
    kinetic.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    kinetic.add_argument("-o", "--output")
    kinetic.set_defaults(func=cmd_kinetic)

    broll = sub.add_parser("broll", help="B-roll catalog, plan and composite")
    broll.add_argument("action", choices=["scan", "plan", "render"])
    broll.add_argument("--folder", default=None,
                       help="asset folder to scan (default assets/broll; "
                            "plan: conflicts with --catalog)")
    broll.add_argument("--catalog")
    broll.add_argument("--transcript")
    broll.add_argument("--edl")
    broll.add_argument("--mode", choices=["pip", "fullscreen", "split"], default=None,
                       help="plan: slot mode (default pip); render: override the plan mode")
    broll.add_argument("--every", type=_finite_float, default=7.0)
    broll.add_argument("--base")
    broll.add_argument("--plan")
    broll.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    broll.add_argument("--dry-run", action="store_true")
    broll.add_argument("-o", "--output")
    _add_render_timeout(broll)
    broll.set_defaults(func=cmd_broll)

    voice = sub.add_parser("voice", help="Voice-clone consent, QA and provider plans")
    voice.add_argument("action", choices=["consent", "qa", "plan", "providers"])
    voice.add_argument("--speaker", default="")
    voice.add_argument("--owner", default="")
    voice.add_argument("--purpose", default="")
    voice.add_argument("--sample", default=None)
    voice.add_argument("--commercial", action="store_true")
    voice.add_argument("--consent", default=None,
                       help="consent manifest JSON (required for plan; "
                            "create with `voice consent`)")
    voice.add_argument("--provider", choices=sorted(voice_mod.PROVIDERS), default=None,
                       help="plan provider (default xtts); on consent, "
                            "records the consented provider")
    voice.add_argument("--allow-cloud", action="store_true",
                       help="consent only: record consent for cloud "
                            "processing (script text leaves this machine)")
    voice.add_argument("--text", default="")
    voice.add_argument("--script")
    voice.add_argument("--language", default="pt")
    voice.add_argument("--voice-output", default="output/voice.wav")
    voice.add_argument("-o", "--output")
    voice.set_defaults(func=cmd_voice)

    three = sub.add_parser("3d", help="3D scenes: Three.js, Blender, shot list")
    three.add_argument("kind", choices=["three", "blender", "shotlist"])
    three.add_argument("title", nargs="?", default="ReelForge")
    three.add_argument("--subtitle", default="")
    three.add_argument("--model", default=None)
    three.add_argument("--hdri", default=None)
    three.add_argument("--duration", type=_finite_float, default=6.0)
    three.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    three.add_argument("-o", "--output")
    three.set_defaults(func=cmd_3d)

    export = sub.add_parser("prompts-export", help="Export the full prompt bank")
    export.add_argument("--format", choices=["markdown", "json"], default="markdown")
    export.add_argument("-o", "--output")
    export.set_defaults(func=cmd_prompts_export)

    tracking = sub.add_parser("tracking", help="Face tracking / auto-reframe")
    tracking.add_argument("action", choices=["detect", "plan", "render"])
    tracking.add_argument("--source")
    tracking.add_argument("--detections")
    tracking.add_argument("--width", type=_positive_int)
    tracking.add_argument("--height", type=_positive_int)
    tracking.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    tracking.add_argument("--dry-run", action="store_true")
    tracking.add_argument("-o", "--output")
    _add_render_timeout(tracking)
    tracking.set_defaults(func=cmd_tracking)

    retakes = sub.add_parser("retakes", help="Detect repeated takes")
    retakes.add_argument("transcript")
    retakes.add_argument("--edl", help="Apply removals to this EDL")
    retakes.add_argument("--threshold", type=_finite_float, default=0.72)
    retakes.add_argument("-o", "--output")
    retakes.set_defaults(func=cmd_retakes)

    mix = sub.add_parser("mix", help="Music ducking + SFX cue mix")
    mix.add_argument("action", choices=["render", "sfx"])
    mix.add_argument("--video")
    mix.add_argument("--music")
    mix.add_argument("--studio", help="Studio plan JSON for SFX cues")
    mix.add_argument("--sfx-dir", default="assets/sfx")
    mix.add_argument("--kind", choices=sorted(mix_mod.SFX_RECIPES), default="whoosh")
    mix.add_argument("--music-volume", type=_finite_float, default=0.32)
    mix.add_argument("--dry-run", action="store_true")
    mix.add_argument("-o", "--output", required=True)
    _add_render_timeout(mix)
    mix.set_defaults(func=cmd_mix)

    scenes = sub.add_parser("scenes", help="768-scene original prompt library")
    scenes.add_argument("action", nargs="?", default="list", choices=["list", "show", "search", "stats", "export", "preview"])
    scenes.add_argument("value", nargs="?", default="")
    scenes.add_argument("--limit", type=_positive_int, default=40)
    scenes.add_argument("-o", "--output")
    scenes.set_defaults(func=cmd_scenes)

    bench = sub.add_parser("benchmark", help="Feature checklist vs adoption")
    bench.add_argument("--format", choices=["markdown", "json"], default="markdown")
    bench.add_argument("-o", "--output")
    bench.set_defaults(func=cmd_benchmark)

    styles = sub.add_parser("styles", help="24 one-command editing styles")
    styles.add_argument("action", choices=["list", "show"], nargs="?", default="list")
    styles.add_argument("value", nargs="?", default="")
    styles.set_defaults(func=cmd_styles)

    qa = sub.add_parser("qa", help="Self-check before delivery")
    qa.add_argument("--edl"); qa.add_argument("--analysis"); qa.add_argument("--studio")
    qa.add_argument("--caption-size", type=_positive_int, default=64)
    qa.add_argument("--captions",
                    help="generated .ass to measure real font size")
    qa.add_argument("--lufs", type=_finite_float, default=-14.0)
    qa.add_argument("-o", "--output")
    qa.set_defaults(func=cmd_qa)

    approval = sub.add_parser("approval", help="Frame-at-every-cut approval sheet")
    approval.add_argument("--source", required=True)
    approval.add_argument("--edl", required=True)
    approval.add_argument("-o", "--output", required=True)
    _add_render_timeout(approval)
    approval.set_defaults(func=cmd_approval)

    export = sub.add_parser("export", help="Timeline for Premiere/DaVinci")
    export.add_argument("--edl", required=True)
    export.add_argument("--format", choices=["cmx3600", "fcpxml"], default="fcpxml")
    export.add_argument("-o", "--output")
    export.set_defaults(func=cmd_export)

    cover = sub.add_parser("cover", help="Cover typography ASS")
    cover.add_argument("title"); cover.add_argument("--subtitle", default="")
    cover.add_argument("-o", "--output")
    cover.set_defaults(func=cmd_cover)

    seo = sub.add_parser("seo", help="Caption/keyword/hashtag/chapter pack")
    seo.add_argument("transcript"); seo.add_argument("--niche", default="")
    seo.add_argument("--edl", help="Remap chapters onto the edited timeline")
    seo.add_argument("-o", "--output")
    seo.set_defaults(func=cmd_seo)

    mcp = sub.add_parser("mcp", help="MCP server over stdio for any agent")
    mcp.set_defaults(func=cmd_mcp)

    cinema = sub.add_parser("cinema", help="Cinematic product-film scenes (52 templates)")
    cinema.add_argument("action", choices=["templates", "plan", "player", "render"])
    cinema.add_argument("--title", default="REELFORGE")
    cinema.add_argument("--templates", default="", help="comma-separated template names")
    cinema.add_argument("--seconds", type=_finite_float, default=3.0,
                        help="Seconds PER SCENE (default render = all 52 templates)")
    cinema.add_argument("-o", "--output")
    cinema.add_argument("--dry-run", action="store_true")
    _add_render_timeout(cinema)
    cinema.set_defaults(func=cmd_cinema)
    eco = sub.add_parser(
        "ecosystem",
        help="Companion repos + 3-mode onboarding",
        description="catalog lists the 13 companion repos "
        "(--mode 1|2|3 filters to that mode; mode 1 uses all 13). "
        "onboard --mode is required: 1 reference+narration, "
        "2 edit with reference, 3 edit from scratch.")
    eco.add_argument("action", choices=["catalog", "onboard"])
    eco.add_argument("--mode", type=int, default=0, choices=[0, 1, 2, 3],
                     help="1 reference+narration, 2 edit with "
                     "reference, 3 from scratch (onboard requires "
                     "1|2|3; catalog filters, 0 = all)")
    eco.set_defaults(func=cmd_ecosystem)

    return parser



# Flags that are meaningless for a given action must be rejected, not
# silently ignored: `voice providers -o x.json` writing nothing (or
# `mix sfx --music ...` ignoring the music) reads as success.
# Maps (command, action/kind) -> {flag dest: parser default}; a value
# different from the default means the user passed it for this action.
_IRRELEVANT_FLAGS: dict[tuple[str, str], dict[str, object]] = {
    ("voice", "consent"): {"text": "", "script": None,
                           "language": "pt", "consent": None,
                           "voice_output": "output/voice.wav"},
    ("voice", "qa"): {"speaker": "", "owner": "", "purpose": "",
                      "commercial": False, "provider": None,
                      "allow_cloud": False, "text": "",
                      "script": None, "language": "pt", "consent": None,
                      "voice_output": "output/voice.wav", "output": None},
    ("voice", "plan"): {"speaker": "", "owner": "",
                        "allow_cloud": False},
    ("voice", "providers"): {"speaker": "", "owner": "", "purpose": "",
                             "sample": None, "commercial": False,
                             "consent": None,
                             "provider": None, "allow_cloud": False,
                             "text": "", "script": None,
                             "language": "pt",
                             "voice_output": "output/voice.wav",
                             "output": None},
    ("broll", "scan"): {"catalog": None, "transcript": None, "edl": None,
                        "mode": None, "every": 7.0, "base": None,
                        "plan": None, "preset": "reels",
                        "render_timeout": None},
    ("broll", "plan"): {"base": None, "plan": None, "preset": "reels",
                        "render_timeout": None},
    ("broll", "render"): {"folder": None, "catalog": None,
                          "transcript": None, "edl": None, "every": 7.0},
    ("tracking", "detect"): {"detections": None, "width": None,
                             "height": None, "preset": "reels",
                             "render_timeout": None},
    ("tracking", "plan"): {"render_timeout": None},
    ("mix", "sfx"): {"video": None, "music": None, "studio": None,
                     "sfx_dir": "assets/sfx", "music_volume": 0.32},
    ("mix", "render"): {"kind": "whoosh"},
    ("scenes", "list"): {"value": "", "output": None},
    ("scenes", "show"): {"limit": 40, "output": None},
    ("scenes", "search"): {"output": None},
    ("scenes", "stats"): {"value": "", "limit": 40, "output": None},
    ("scenes", "export"): {"value": "", "limit": 40},
    ("scenes", "preview"): {"limit": 40},
    ("styles", "list"): {"value": ""},
    ("cinema", "templates"): {"title": "REELFORGE", "templates": "",
                              "seconds": 3.0, "output": None,
                              "dry_run": False, "render_timeout": None},
    ("cinema", "plan"): {"render_timeout": None},
    ("cinema", "player"): {"render_timeout": None},
    ("motion", "lower-third"): {"value": 0.0, "prefix": "", "suffix": "",
                                "decimals": 0, "x": 0.72, "y": 0.34,
                                "items": ""},
    ("motion", "counter"): {"subtitle": "", "x": 0.72, "y": 0.34,
                            "items": ""},
    ("motion", "chart"): {"subtitle": "", "value": 0.0, "prefix": "",
                          "suffix": "", "decimals": 0,
                          "x": 0.72, "y": 0.34},
    ("motion", "callout"): {"subtitle": "", "value": 0.0, "prefix": "",
                            "suffix": "", "decimals": 0, "items": ""},
    ("motion", "progress"): {"text": "", "subtitle": "", "value": 0.0,
                             "prefix": "", "suffix": "", "decimals": 0,
                             "x": 0.72, "y": 0.34, "items": "",
                             "start": 0.0},
    ("3d", "three"): {"model": None, "hdri": None, "preset": "reels"},
    ("3d", "blender"): {"subtitle": ""},
    ("3d", "shotlist"): {"subtitle": "", "preset": "reels"},
}


def _reject_irrelevant_flags(args: argparse.Namespace) -> None:
    # --dry-run only prints the command: a --render-timeout beside it
    # bounds nothing and would be silently ignored.
    if getattr(args, "dry_run", False) \
            and getattr(args, "render_timeout", None) is not None:
        raise ValueError(
            "--render-timeout does not apply with --dry-run (nothing "
            "runs to time out) and would be silently ignored; remove "
            "one of them")
    # SRT carries no style/font/highlight/canvas: those flags with
    # --format srt would be silently ignored.
    if args.command == "captions" and getattr(args, "format", "ass") == "srt":
        bad = []
        if getattr(args, "style", "cinematic-gold") != "cinematic-gold":
            bad.append("--style")
        if getattr(args, "font", "Arial") != "Arial":
            bad.append("--font")
        if getattr(args, "no_highlight", False):
            bad.append("--no-highlight")
        if getattr(args, "preset", "reels") != "reels":
            bad.append("--preset")
        if bad:
            raise ValueError(
                f"flag(s) {', '.join(sorted(bad))} do not apply to "
                "`reelforge captions --format srt` and would be silently "
                "ignored; remove them or use --format ass")
    action = (getattr(args, "action", None) or getattr(args, "kind", None)
              or "")
    table = _IRRELEVANT_FLAGS.get((args.command, action), {})
    bad = ["--" + name.replace("_", "-")
           for name, default in table.items()
           if getattr(args, name, default) != default]
    if bad:
        raise ValueError(
            f"flag(s) {', '.join(sorted(bad))} do not apply to "
            f"`reelforge {args.command} {action}` and would be silently "
            "ignored; remove them")


def _validate_args(args: argparse.Namespace) -> None:
    _reject_irrelevant_flags(args)
    # Empty-string path flags (-o "$OUT" with OUT unset) were
    # silently ignored/substituted by defaults with rc=0.
    for _name in ("output", "edl", "source", "captions",
                  "title_file", "folder", "catalog", "transcript",
                  "base", "plan", "script", "music", "studio",
                  "detections", "analysis", "sample", "voice_output",
                  "input_dir", "output_dir", "out_dir", "sfx_dir", "directory",
                  "model", "hdri"):
        if getattr(args, _name, None) == "":
            raise ValueError(
                f"--{_name.replace('_', '-')} must not be empty "
                "(empty path would be silently ignored); pass a "
                "real path or drop the flag")
    # Every numeric flag has a ceiling, not just a floor: a typo'd
    # 1e12 duration/padding must fail here, not inside FFmpeg hours later.
    rules = [
        # Core timeline ceiling is 7 days (MAX_TIMELINE_SECONDS);
        # plan --duration used to stop at 86400 while core accepted
        # a week. Motion/title/3d keep their 3600 caps below.
        ("duration", lambda v: 0 < v <= 7 * 24 * 3600,
         "within (0, 604800]"),
        ("max_gap", lambda v: 0 <= v <= 3600, "between 0 and 3600"),
        ("padding", lambda v: 0 <= v <= 60, "between 0 and 60"),
        ("start", lambda v: 0 <= v <= 86400, "between 0 and 86400"),
        ("every", lambda v: 0 < v <= 3600, "within (0, 3600]"),
        ("threshold", lambda v: 0.3 < v <= 1, "within (0.3, 1]"),
        ("music_volume", lambda v: 0 <= v <= 4, "between 0 and 4"),
        ("fps", lambda v: 1 <= v <= 240, "between 1 and 240"),
        ("crf", lambda v: 0 <= v <= 51, "between 0 and 51"),
        ("seconds", lambda v: 0.5 < v <= 120, "within (0.5, 120]"),
        ("value", lambda v: abs(v) <= 1e15, "within +-1e15"),
        ("lufs", lambda v: -70 <= v <= 0, "between -70 and 0"),
        ("caption_size", lambda v: 1 <= v <= 512, "between 1 and 512"),
        ("width", lambda v: 2 <= v <= 16384, "between 2 and 16384"),
        ("height", lambda v: 2 <= v <= 16384, "between 2 and 16384"),
        ("limit", lambda v: 1 <= v <= 10000, "between 1 and 10000"),
        ("render_timeout", lambda v: 0 < v <= 7 * 24 * 3600,
         "within (0, 604800]"),
    ]
    for name, ok, rule in rules:
        value = getattr(args, name, None)
        # Some dests are shared with string args (scenes/styles "value"):
        # only numeric values are range-checked here.
        if isinstance(value, (int, float)) and not isinstance(value, bool) \
                and not ok(value):
            raise ValueError(
                f"--{name.replace('_', '-')} must be {rule}: {value}")
    # Motion counter/callout flags: range errors must name the flag,
    # not die inside motion.py naming a bare parameter. (Irrelevant
    # kinds already refused above.)
    if getattr(args, "command", "") == "motion":
        decimals = getattr(args, "decimals", 0)
        if isinstance(decimals, bool) or not isinstance(decimals, int) \
                or not 0 <= decimals <= 4:
            raise ValueError(
                f"--decimals must be an integer 0-4: {decimals!r}")
        for _axis in ("x", "y"):
            _pos = getattr(args, _axis, 0.72 if _axis == "x" else 0.34)
            if isinstance(_pos, bool) \
                    or not isinstance(_pos, (int, float)) \
                    or not 0 <= _pos <= 1:
                raise ValueError(
                    f"--{_axis} must be within 0-1: {_pos!r}")
    # Per-command duration caps: the global 7d ceiling is the
    # plan/source duration, but motion/title/3d layers cap at 3600
    # internally — and motion chart adds a 2s hold, so --duration
    # 3599 used to die inside bar_chart_ass with a bare "duration
    # must be within (0, 3600]: 3601" naming neither flag nor hold.
    duration = getattr(args, "duration", None)
    if isinstance(duration, (int, float)) \
            and not isinstance(duration, bool):
        command = getattr(args, "command", "")
        kind = getattr(args, "kind", "")
        if command == "motion" and kind == "chart" \
                and duration > 3600 - 2:
            raise ValueError(
                f"--duration for `reelforge motion chart` must be "
                f"within (0, 3598]: the chart adds a 2s hold and "
                f"the layer cap is 3600s: {duration}")
        if command in {"motion", "title"} and duration > 3600:
            raise ValueError(
                f"--duration for `reelforge {command}` must be "
                f"within (0, 3600]: {duration}")
        if command == "3d" and kind in {"three", "shotlist"} \
                and duration > 3600:
            raise ValueError(
                f"--duration for `reelforge 3d {kind}` must be "
                f"within (0, 3600]: {duration}")
        if command == "3d" and kind == "blender" \
                and int(duration * 30) < 2:
            # frames=max(1, ...) used to hand blender_script 1 frame
            # and die naming "frames", a flag the user never passed.
            raise ValueError(
                f"--duration for `reelforge 3d blender` must cover at "
                f"least 2 frames at 30fps (minimum {2 / 30:.4f}s): "
                f"{duration}")
        if command == "3d" and kind == "blender" \
                and duration * 30 > 1_000_000:
            raise ValueError(
                f"--duration for `reelforge 3d blender` must be "
                f"within (0, {1_000_000 // 30}] at 30fps "
                f"(frame cap 1000000): {duration}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            # errors="replace": a lone surrogate / undecodable byte
            # on stdin or in a printed path must degrade, not crash
            # the CLI with UnicodeEncodeError on Windows consoles.
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        _validate_args(args)
        return int(args.func(args))
    except BrokenPipeError:
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return 141
    except subprocess.CalledProcessError as error:
        detail = ""
        lines = str(error.stderr).strip().splitlines() \
            if error.stderr else []
        if lines:
            from .core import strip_c0 as _strip_c0
            detail = ": " + _strip_c0(lines[-1])
        print(f"error: command failed (exit {error.returncode}){detail}. "
              "Check the input file and run `reelforge doctor`.",
              file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired as error:
        print(f"error: external tool timed out after "
              f"{error.timeout}s and was killed; check the input "
              "file or raise --render-timeout",
              file=sys.stderr)
        return 2
    except wave.Error as error:
        print(f"error: not a valid WAV file: {error}", file=sys.stderr)
        return 2
    except (ToolMissing, ValueError, FileNotFoundError, OSError,
            RuntimeError, KeyError, TypeError, AttributeError,
            OverflowError, ZeroDivisionError, RecursionError,
            UnicodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
