"""Face tracking: detection smoothing, auto-reframe crop paths, anchors.

Detections are JSON (``[{t, x, y, w, h}]`` in source pixels) from any
engine. ReelForge smooths them into a stable crop path, emits an FFmpeg
crop expression, and can run OpenCV Haar detection locally when the
optional ``opencv-python`` package is installed. No face data leaves the
machine and no identity recognition is performed — boxes only.
"""

from __future__ import annotations

import errno
import json
import math
import os
import shutil
import stat
from pathlib import Path
from typing import Any

from .core import PRESETS, _short_repr


def _safe(path: str | Path) -> str:
    from .core import validate_local_path
    text = validate_local_path(path)
    return "./" + text if text.startswith("-") else text


MAX_DETECTION_T = 7 * 24 * 3600  # 7 days, matching other timeline caps
MAX_FRAME_DIM = 16384
MAX_FRAME_PIXELS = 64_000_000
# Quoted w='...' (like ffmpeg_tools._SAR_SCALE): the comma inside
# max() would otherwise split the filtergraph. sar is 0 when
# unknown, so guard it to square pixels instead of scale=w=0.
SAR_NORMALIZE = ("scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)'"
                 ":h=ih,setsar=1")


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False


def _check_duration(duration: Any) -> float | None:
    if duration is None:
        return None
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
            or not _finite(duration) \
            or not 0 < duration <= MAX_DETECTION_T:
        raise ValueError(
            f"source duration must be finite within (0, 7d]: {_short_repr(duration)}")
    return float(duration)


def _check_sar(sample_aspect_ratio: Any) -> float:
    """Validate a sample aspect ratio (None means square pixels)."""
    if sample_aspect_ratio is None:
        return 1.0
    if isinstance(sample_aspect_ratio, bool) \
            or not isinstance(sample_aspect_ratio, (int, float)) \
            or not _finite(sample_aspect_ratio) \
            or not 1 / 16 <= sample_aspect_ratio <= 16:
        # Floor matches the probe parser: a tiny SAR made
        # scale=trunc(iw*sar/2)*2 collapse to scale=0 (FFmpeg
        # reads 0 as "keep"), cropping the wrong region silently.
        raise ValueError(
            "sample_aspect_ratio must be finite within [1/16, 16]: "
            f"{_short_repr(sample_aspect_ratio)}")
    return float(sample_aspect_ratio)


def _display_dimensions(source_width: int, source_height: int,
                        rotation: Any = None,
                        sample_aspect_ratio: Any = None) -> tuple[int, int]:
    """Display-space dimensions from coded size + rotation + SAR.

    Probe output may carry ``rotation`` (display matrix) and
    ``sample_aspect_ratio`` (anamorphic stretch); detections and
    crops live in display space, so a portrait phone video stored
    as 1920x1080+rot90 must crop against 1080x1920, and a 720x480
    SAR 4:3 source against 960x480 — the size the render graph's
    ``scale=trunc(iw*sar/2)*2:ih`` actually produces. SAR applies
    to the coded width first, then 90/270 rotation swaps the
    display axes (720x480 SAR 4:3 rot90 displays as 480x960).
    Absent rotation/SAR keeps the stored dimensions; a supplied
    non-numeric value raises naming the field.
    """
    sar = _check_sar(sample_aspect_ratio)
    if sar != 1.0:
        # trunc(iw*sar/2)*2, exactly the graph's SAR normalize.
        source_width = max(2, int(source_width * sar / 2) * 2)
        if source_width > MAX_FRAME_DIM:
            raise ValueError(
                f"display width {source_width} from SAR {sar:g} "
                f"exceeds {MAX_FRAME_DIM}; refusing to plan a crop "
                "against an implausible anamorphic frame")
    if rotation is None:
        return source_width, source_height
    if isinstance(rotation, bool) \
            or not isinstance(rotation, (int, float)) \
            or not _finite(rotation):
        raise ValueError(f"rotation must be a finite number: {_short_repr(rotation)}")
    if int(round(rotation)) % 360 in (90, 270):
        return source_height, source_width
    return source_width, source_height


def _validate_detection(row: Any, index: int = 0, *,
                        duration: float | None = None) -> dict[str, float]:
    if not isinstance(row, dict):
        raise ValueError(f"detection #{index} is not an object: {_short_repr(row)}")
    det = {}
    for key in ("t", "x", "y", "w", "h"):
        value = row.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"detection #{index} {key} must be a number: {_short_repr(value)}")
        if isinstance(value, int) and abs(value) > 10**15:
            raise ValueError(f"detection #{index} {key} out of range: {_short_repr(value)}")
        if not _finite(value):
            raise ValueError(f"detection #{index} {key} must be finite: {_short_repr(value)}")
        det[key] = float(value)
    # Absolute caps: a forged t=1e12 or w=1e9 must not reach crop math
    # or FFmpeg expressions even when no source duration is known.
    if not 0 <= det["t"] <= MAX_DETECTION_T \
            or not -MAX_FRAME_DIM <= det["x"] <= 2 * MAX_FRAME_DIM \
            or not -MAX_FRAME_DIM <= det["y"] <= 2 * MAX_FRAME_DIM \
            or not 0 < det["w"] <= MAX_FRAME_DIM \
            or not 0 < det["h"] <= MAX_FRAME_DIM:
        raise ValueError(
            f"detection #{index} out of range (t 0-7d, x/y within "
            f"frame bounds, w/h 1-{MAX_FRAME_DIM}): {_short_repr(row)}")
    duration = _check_duration(duration)
    if duration is not None and det["t"] > duration:
        raise ValueError(
            f"detection #{index} at {det['t']}s is beyond the source "
            f"duration {duration}s")
    return det


MAX_DETECTIONS = 200_000
# One detection row is five numbers; 1 MiB of serialized row is
# already forged metadata, and bounding the span BEFORE raw_decode
# keeps a single row from materializing a huge nested blob.
_MAX_DETECTION_ROW_CHARS = 1024 * 1024


def _json_error(text: str, pos: int, path: Any,
                message: str) -> ValueError:
    line = text.count("\n", 0, pos) + 1
    column = pos - text.rfind("\n", 0, pos)
    return ValueError(
        f"invalid JSON in detections {path}: {message} "
        f"(line {line}, column {column})")


def _skip_ws(text: str, pos: int) -> int:
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    return pos


def _json_value_span(text: str, pos: int, path: Any) -> int:
    """End offset of the JSON value at ``pos`` without building it.

    Iterative bracket/string scan (depth-capped), so the caller can
    refuse an oversized row/metadata value before raw_decode
    materializes it. Syntax inside the span is still validated by
    raw_decode whenever the caller decodes it.
    """
    pos = _skip_ws(text, pos)
    if pos >= len(text):
        raise _json_error(text, pos, path, "Expecting value")
    if text[pos] == '"':
        i = pos + 1
        while i < len(text):
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == '"':
                return i + 1
            i += 1
        raise _json_error(text, pos, path, "Unterminated string")
    if text[pos] in "[{":
        stack = ["]" if text[pos] == "[" else "}"]
        i = pos + 1
        while i < len(text):
            char = text[i]
            if char == '"':
                i = _json_value_span(text, i, path)
                continue
            if char in "[{":
                stack.append("]" if char == "[" else "}")
                if len(stack) > 200:
                    raise ValueError(
                        f"detections JSON is nested too deeply: {path}")
            elif char in "]}":
                if char != stack[-1]:
                    raise _json_error(text, i, path,
                                      f"Expecting '{stack[-1]}'")
                stack.pop()
                if not stack:
                    return i + 1
            i += 1
        raise _json_error(text, pos, path, "Expecting value")
    i = pos
    while i < len(text) and text[i] not in ",]} \t\r\n":
        i += 1
    if i == pos:
        raise _json_error(text, pos, path, "Expecting value")
    return i


def _parse_detection_array(text: str, pos: int, path: Any,
                           decoder: json.JSONDecoder) -> tuple[list, int]:
    """Parse ``[...]`` element by element, aborting at the cap.

    json.loads on the whole 64 MiB file materialized millions of
    rows before the 200k cap ever fired; here row 200001 aborts
    without decoding (or even scanning) the rest of the file.
    """
    rows: list = []
    pos = _skip_ws(text, pos + 1)  # consume '['
    if pos < len(text) and text[pos] == "]":
        return rows, pos + 1
    while True:
        if len(rows) >= MAX_DETECTIONS:
            raise ValueError(
                f"too many detections: >{MAX_DETECTIONS} "
                f"(cap {MAX_DETECTIONS})")
        pos = _skip_ws(text, pos)
        end = _json_value_span(text, pos, path)
        if end - pos > _MAX_DETECTION_ROW_CHARS:
            raise ValueError(
                f"detection #{len(rows)} too large "
                f"({end - pos} chars, cap "
                f"{_MAX_DETECTION_ROW_CHARS})")
        try:
            row, decoded_end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError as error:
            raise _json_error(text, error.pos, path,
                              error.msg) from error
        except RecursionError as error:
            raise ValueError(
                f"detections JSON is nested too deeply: {path}"
            ) from error
        if decoded_end != end:
            raise _json_error(text, pos, path, "Expecting value")
        rows.append(row)
        pos = _skip_ws(text, end)
        if pos < len(text) and text[pos] == ",":
            pos += 1
            continue
        if pos < len(text) and text[pos] == "]":
            return rows, pos + 1
        raise _json_error(text, pos, path, "Expecting ',' delimiter")


def _parse_detections_text(text: str, path: Any) -> tuple[list, Any]:
    """Incremental top-level parse: ``[...]`` or
    ``{"detections": [...], "duration": ...}`` (either key order,
    last duplicate key wins, like json.loads). Returns
    (rows, recorded_duration_or_None)."""
    decoder = json.JSONDecoder()
    pos = _skip_ws(text, 0)
    if pos >= len(text):
        raise _json_error(text, pos, path, "Expecting value")
    recorded_duration = None
    _duration_seen = False
    if text[pos] == "[":
        rows, pos = _parse_detection_array(text, pos, path, decoder)
    elif text[pos] == "{":
        rows = None
        pos = _skip_ws(text, pos + 1)
        if pos < len(text) and text[pos] == "}":
            pos += 1
        else:
            while True:
                pos = _skip_ws(text, pos)
                end = _json_value_span(text, pos, path)
                try:
                    key, decoded_end = decoder.raw_decode(text, pos)
                except json.JSONDecodeError as error:
                    raise _json_error(text, error.pos, path,
                                      error.msg) from error
                if not isinstance(key, str) or decoded_end != end:
                    raise _json_error(
                        text, pos, path,
                        "Expecting property name enclosed in "
                        "double quotes")
                pos = _skip_ws(text, end)
                if pos >= len(text) or text[pos] != ":":
                    raise _json_error(text, pos, path,
                                      "Expecting ':' delimiter")
                pos = _skip_ws(text, pos + 1)
                if key == "detections" and pos < len(text) \
                        and text[pos] == "[":
                    rows, pos = _parse_detection_array(
                        text, pos, path, decoder)
                else:
                    end = _json_value_span(text, pos, path)
                    if end - pos > _MAX_DETECTION_ROW_CHARS:
                        raise ValueError(
                            f"detections metadata '{key}' too large "
                            f"({end - pos} chars, cap "
                            f"{_MAX_DETECTION_ROW_CHARS})")
                    try:
                        value, decoded_end = decoder.raw_decode(
                            text, pos)
                    except json.JSONDecodeError as error:
                        raise _json_error(text, error.pos, path,
                                          error.msg) from error
                    except RecursionError as error:
                        raise ValueError(
                            "detections JSON is nested too deeply: "
                            f"{path}") from error
                    if decoded_end != end:
                        raise _json_error(text, pos, path,
                                          "Expecting value")
                    if key == "detections":
                        rows = value
                    elif key in ("duration", "source_duration"):
                        # json.loads dict semantics: a later
                        # source_duration did NOT override duration
                        # (duration was read first); keep duration
                        # authoritative when both are present.
                        if key == "duration":
                            recorded_duration = value
                            _duration_seen = True
                        elif not _duration_seen:
                            recorded_duration = value
                    pos = end
                pos = _skip_ws(text, pos)
                if pos < len(text) and text[pos] == ",":
                    pos += 1
                    continue
                if pos < len(text) and text[pos] == "}":
                    pos += 1
                    break
                raise _json_error(text, pos, path,
                                  "Expecting ',' delimiter")
        if rows is None:
            # {"duration": 5} with no detections key: same refusal
            # as before (the dict itself is not a list of rows).
            raise ValueError(
                "detections must be a JSON list of {t, x, y, w, h}")
    else:
        # A scalar top level ("5", "\"x\"", "null"): validate the
        # token, then refuse with the list message, as before.
        end = _json_value_span(text, pos, path)
        try:
            _value, decoded_end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError as error:
            raise _json_error(text, error.pos, path,
                              error.msg) from error
        if decoded_end != end:
            raise _json_error(text, pos, path, "Expecting value")
        pos = end
        if _skip_ws(text, pos) != len(text):
            raise _json_error(text, _skip_ws(text, pos), path,
                              "Extra data")
        raise ValueError(
            "detections must be a JSON list of {t, x, y, w, h}")
    if _skip_ws(text, pos) != len(text):
        raise _json_error(text, _skip_ws(text, pos), path, "Extra data")
    return rows, recorded_duration


def load_detections(path: str | Path, *,
                    duration: float | None = None) -> list[dict[str, float]]:
    from .core import validate_local_path
    validate_local_path(path, label="detections file")
    duration = _check_duration(duration)
    cap = 64 * 1024 * 1024
    # Regular file + bounded read: a fifo/device would block forever,
    # and stat-then-read races a file growing past the cap.
    # O_NONBLOCK + fstat on the fd: stat-then-open races a swap to
    # symlink/FIFO, which would block forever.
    from .core import symlinked_components
    if symlinked_components(path):
        # islink() misses Windows junctions and linked ancestors.
        raise ValueError(
            "symlink not accepted; pass the real file "
            f"(not the link): {path}")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) \
        | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise ValueError(
                "symlink not accepted; pass the real file "
                f"(not the link): {path}") from error
        if error.errno == errno.ENOENT:
            raise ValueError(f"detections file not found: {path}") from error
        if Path(path).is_dir():
            # Windows os.open on a directory raises PermissionError
            # instead of yielding an fd for the fstat check below.
            raise ValueError(
                f"detections path is not a regular file: {path}") from error
        raise
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"detections path is not a regular file: {path}")
        if info.st_size > cap:
            raise ValueError(f"detections file too large (>64 MiB): {path}")
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            raw = handle.read(cap + 1)
    finally:
        if fd >= 0:
            os.close(fd)
    if len(raw) > cap:
        raise ValueError(f"detections file too large (>64 MiB): {path}")
    try:
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"detections file is not valid UTF-8: {path} ({error})") from error
    # Incremental parse: the 200k cap aborts DURING the read, at
    # row 200001, instead of after json.loads materialized the
    # whole (up to 64 MiB) file.
    rows, recorded_duration = _parse_detections_text(text, path)
    if duration is None:
        # Source duration recorded beside the detections bounds t.
        duration = _check_duration(recorded_duration)
    if not isinstance(rows, list):
        raise ValueError("detections must be a JSON list of {t, x, y, w, h}")
    detections = [_validate_detection(row, i, duration=duration)
                  for i, row in enumerate(rows)]
    detections.sort(key=lambda d: d["t"])
    if not detections:
        raise ValueError("no face detections in file")
    return detections


def smooth_path(detections: list[dict[str, float]], *, alpha: float = 0.35,
                deadband_px: float = 6.0,
                duration: float | None = None) -> list[dict[str, float]]:
    """Exponential smoothing + deadband so the crop never jitters."""
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) \
            or not _finite(alpha) or not 0 < alpha <= 1:
        raise ValueError("alpha must be finite and within (0, 1]")
    if isinstance(deadband_px, bool) \
            or not isinstance(deadband_px, (int, float)) \
            or not _finite(deadband_px) or deadband_px < 0:
        raise ValueError("deadband_px must be finite and >= 0")
    if detections is None or isinstance(detections, (str, bytes, dict)) \
            or not hasattr(detections, "__iter__"):
        raise TypeError(
            "detections must be a list/iterable of detection objects, "
            f"got {type(detections).__name__}: {_short_repr(detections)}")
    collected = []
    for det in detections:
        collected.append(det)
        if len(collected) > 200_000:
            raise ValueError("too many detections: >200000 (cap 200000)")
    detections = collected
    if not detections:
        raise ValueError("no face detections to smooth")
    smoothed: list[dict[str, float]] = []
    cx = cy = None
    duration = _check_duration(duration)
    # Public API: out-of-order detections smoothed in input order
    # produced a path travelling backwards in time. Validate then
    # sort chronologically (crop_path already sorted its copy).
    validated = [_validate_detection(det, index, duration=duration)
                 for index, det in enumerate(detections)]
    validated.sort(key=lambda d: d["t"])
    for det in validated:
        center_x, center_y = det["x"] + det["w"] / 2, det["y"] + det["h"] / 2
        if cx is None:
            cx, cy = center_x, center_y
        else:
            # Deadband on the DETECTED distance, before the EMA:
            # gating the EMA step froze the crop forever whenever
            # alpha * distance < deadband (a face that moved 17px
            # and stayed never moved the crop at alpha=0.35,
            # deadband=6). Now a sustained offset past the deadband
            # always steps toward it; sub-deadband jitter still
            # never moves the crop.
            if abs(center_x - cx) >= deadband_px:
                cx += alpha * (center_x - cx)
            if abs(center_y - cy) >= deadband_px:
                cy += alpha * (center_y - cy)
        smoothed.append({"t": det["t"], "cx": round(cx, 1), "cy": round(cy, 1),
                         "w": det["w"], "h": det["h"]})
    return smoothed


def crop_path(detections: list[dict[str, float]], *, source_width: int,
              source_height: int, preset: str = "reels",
              headroom: float = 0.38, duration: float | None = None,
              rotation: float | None = None,
              sample_aspect_ratio: float | None = None) -> dict[str, Any]:
    """Crop rectangle per keyframe keeping the face at ``headroom`` height."""
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {_short_repr(preset)}; choose from {sorted(PRESETS)}")
    for name, value in (("source_width", source_width),
                        ("source_height", source_height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"{name} must be an integer 2-16384: {_short_repr(value)}")
    if isinstance(headroom, bool) or not isinstance(headroom, (int, float)) \
            or not _finite(headroom) or not 0 <= headroom <= 1:
        raise ValueError(f"headroom must be finite within 0-1: {_short_repr(headroom)}")
    # Display-space dimensions: SAR stretches the coded width,
    # rot90/270 swaps the display axes.
    sar = _check_sar(sample_aspect_ratio)
    source_width, source_height = _display_dimensions(
        source_width, source_height, rotation, sar)
    duration = _check_duration(duration)
    target_w, target_h = PRESETS[preset]
    aspect = target_w / target_h
    if source_width < 2 or source_height < 2:
        raise ValueError("source frame too small to crop (need at least 2x2)")
    if max(source_width, source_height) < 144:
        # A 2x2 (or thumbnail) source stretched to a 1080x1920
        # preset is a silent quality lie, not a reframe.
        raise ValueError(
            f"source frame {source_width}x{source_height} is too "
            "small to reframe (need at least 144px on the long side); "
            "upscaling it to the preset would be a blur, not a crop")
    crop_h = source_height
    crop_w = int(crop_h * aspect)
    if crop_w > source_width:
        crop_w = source_width
        crop_h = int(crop_w / aspect)
    crop_w = max(2, crop_w - crop_w % 2)
    crop_h = max(2, crop_h - crop_h % 2)
    crop_w = min(crop_w, source_width - source_width % 2 or 2)
    crop_h = min(crop_h, source_height - source_height % 2 or 2)
    if detections is None or isinstance(detections, (str, bytes, dict)) \
            or not hasattr(detections, "__iter__"):
        raise TypeError(
            "detections must be a list/iterable of detection objects, "
            f"got {type(detections).__name__}: {_short_repr(detections)}")
    # Collect with the cap DURING iteration: sorted() on a huge or
    # infinite generator materialized everything before smooth_path
    # ever saw its 200k cap (hang/OOM instead of a named error).
    collected = []
    for det in detections:
        collected.append(det)
        if len(collected) > 200_000:
            raise ValueError("too many detections: >200000 (cap 200000)")
    if not collected:
        raise ValueError("crop_path needs at least one detection")
    for _i, _row in enumerate(collected):
        _det = _validate_detection(_row, _i, duration=duration)
        if _det["x"] + _det["w"] <= 0 or _det["x"] >= source_width \
                or _det["y"] + _det["h"] <= 0 \
                or _det["y"] >= source_height:
            # Wholly outside the frame = detections from another
            # video/dimensions; clamping invented an edge crop.
            # Partially outside still clamps.
            raise ValueError(
                f"detection #{_i} ({_det['x']:g},{_det['y']:g} "
                f"{_det['w']:g}x{_det['h']:g}) does not intersect "
                f"the {source_width}x{source_height} frame; the "
                "detections do not match this source")
    ordered = sorted(
        collected,
        key=lambda d: _validate_detection(d, duration=duration)["t"])
    keyframes = []
    for point in smooth_path(ordered, duration=duration):
        x = min(max(int(point["cx"] - crop_w / 2), 0), source_width - crop_w)
        y = min(max(int(point["cy"] - crop_h * headroom), 0), source_height - crop_h)
        keyframes.append({"t": point["t"], "x": x, "y": y,
                          "w": crop_w, "h": crop_h})
    source_meta: dict[str, Any] = {"width": source_width,
                                   "height": source_height}
    if sar != 1.0:
        # The render graph needs SAR+rotation to pick its normalize
        # scale (autorotation inverts SAR); square-pixel plans keep
        # the historical {width, height} shape.
        source_meta["sample_aspect_ratio"] = sar
        source_meta["rotation"] = rotation or 0
    return {
        "version": 1, "preset": preset,
        "source": source_meta,
        "crop": {"width": crop_w, "height": crop_h},
        "keyframes": keyframes,
        "privacy": "bounding boxes only; no identity recognition",
    }


def crop_expression(path: dict[str, Any]) -> str:
    """Piecewise-linear FFmpeg crop x/y expressions from keyframes.

    Every number interpolated into the filtergraph is re-validated:
    a forged path dict ({"x": "0,drawtext=..."}) must never inject
    extra filters into the render command.
    """
    if not isinstance(path, dict) or not isinstance(path.get("keyframes"), list) \
            or not path["keyframes"]:
        raise ValueError("crop path needs a non-empty keyframes list")
    if len(path["keyframes"]) > 200_000:
        raise ValueError(
            f"crop path has too many keyframes: {len(path['keyframes'])} "
            "(cap 200000)")
    # Source bounds are mandatory: without them a forged x=16000
    # (or source.width=1e308) built a crop FFmpeg rejects.
    source = path.get("source") if isinstance(
        path.get("source"), dict) else None
    if source is None:
        raise ValueError(
            "crop path needs source {width, height} bounds; "
            "regenerate it with `reelforge tracking plan`")
    for dim in ("width", "height"):
        bound = source.get(dim)
        if isinstance(bound, bool) \
                or not isinstance(bound, (int, float)) \
                or not _finite(bound) or not 2 <= bound <= 16384:
            raise ValueError(
                f"crop source {dim} must be a number 2-16384: "
                f"{_short_repr(bound)}")
    crop = path.get("crop") if isinstance(path.get("crop"), dict) else {}
    for key in ("width", "height"):
        value = crop.get(key)
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"crop {key} must be an integer 2-16384: {_short_repr(value)}")
    frames = []
    previous_t = None
    for index, frame in enumerate(path["keyframes"]):
        if not isinstance(frame, dict):
            raise ValueError(f"crop keyframe #{index} is not an object: {_short_repr(frame)}")
        clean = {}
        for key in ("t", "x", "y", "w", "h"):
            value = frame.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not _finite(value):
                raise ValueError(
                    f"crop keyframe #{index} {key} must be a finite number: {_short_repr(value)}")
            clean[key] = float(value)
        if not 0 <= clean["t"] <= MAX_DETECTION_T \
                or not 0 <= clean["x"] <= 16384 \
                or not 0 <= clean["y"] <= 16384 \
                or not 2 <= clean["w"] <= 16384 or not 2 <= clean["h"] <= 16384:
            raise ValueError(f"crop keyframe #{index} out of range: {_short_repr(frame)}")
        if True:
            for dim, pos, size in (("width", "x", crop["width"]),
                                   ("height", "y", crop["height"])):
                bound = source[dim]
                if clean[pos] + size > bound:
                    raise ValueError(
                        f"crop keyframe #{index} {pos}={clean[pos]:g} "
                        f"with crop {dim} {size} exceeds source "
                        f"{dim} {bound:g}; FFmpeg would reject the "
                        "crop filter")
        if previous_t is not None and clean["t"] < previous_t:
            raise ValueError("crop keyframes must be in chronological order")
        previous_t = clean["t"]
        frames.append({**clean, "x": int(clean["x"]), "y": int(clean["y"]),
                       "w": int(clean["w"]), "h": int(clean["h"])})
    # Cap expression size (Windows CreateProcess limit): keep first/last
    # and evenly sampled keyframes beyond 120 points.
    if len(frames) > 120:
        step = (len(frames) - 1) / 119
        frames = [frames[round(i * step)] for i in range(120)]
    if len(frames) == 1:
        # Declared crop size wins (same as the multi-keyframe path);
        # the keyframe w/h is the detection box, not the output crop.
        return (f"crop={crop['width']}:{crop['height']}:"
                f"{frames[0]['x']}:{frames[0]['y']}")

    # Duplicate timestamps: keep the last keyframe at that instant;
    # interpolating across a zero span extrapolated violently.
    # Dedupe on the millisecond the expression actually prints
    # (:.3f): keyframes 0.4ms apart (1.0002/1.0006) are distinct
    # floats but formatted to a 0.000 span — division by zero in
    # FFmpeg. Normalize t to the rounded value so spans and the
    # printed timestamps always agree.
    deduped: list[dict] = []
    for frame in frames:
        frame = {**frame, "t": round(frame["t"], 3)}
        if deduped and frame["t"] == deduped[-1]["t"]:
            deduped[-1] = frame
        else:
            deduped.append(frame)
    frames = deduped
    if len(frames) == 1:
        return (f"crop={crop['width']}:{crop['height']}:"
                f"{frames[0]['x']}:{frames[0]['y']}")

    def axis(key: str) -> str:
        # Balanced binary tree: a linear if() chain hits FFmpeg's
        # evaluator recursion at ~97 keyframes (exit 234), below
        # the 120 cap. Depth log2(n) keeps every cap reachable.
        def rec(lo: int, hi: int) -> str:
            if hi - lo == 1:
                a, b = frames[lo], frames[hi]
                span = b["t"] - a["t"]
                return (f"({a[key]}+({b[key]}-{a[key]})*"
                        f"(t-{a['t']:.3f})/{span:.3f})")
            mid = (lo + hi) // 2
            return (f"if(lt(t,{frames[mid]['t']:.3f}),"
                    f"{rec(lo, mid)},{rec(mid, hi)})")
        expr = rec(0, len(frames) - 1)
        return (f"if(lt(t,{frames[0]['t']:.3f}),{frames[0][key]},"
                f"if(gte(t,{frames[-1]['t']:.3f}),{frames[-1][key]},{expr}))")

    w, h = path["crop"]["width"], path["crop"]["height"]
    return f"crop={w}:{h}:x='{axis('x')}':y='{axis('y')}'"


def build_tracked_render_command(source: str | Path, output: str | Path,
                                 path: dict[str, Any], *,
                                 preset: str = "reels", fps: int = 30,
                                  has_audio: bool = True,
                                 duration: float | None = None) -> list[str]:
    if not isinstance(has_audio, bool):
        raise ValueError(f"has_audio must be a boolean: {_short_repr(has_audio)}")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {_short_repr(preset)}; choose from {sorted(PRESETS)}")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {_short_repr(fps)}")
    from .core import require_distinct_output, validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="tracking output")
    from .ffmpeg_tools import _refuse_symlink_output
    _refuse_symlink_output(output, "tracking output")
    # -y would truncate the source before FFmpeg reads it.
    require_distinct_output(
        [("tracking source", source)], output,
        output_label="tracking output")
    if isinstance(path, dict) and path.get("preset") \
            and path["preset"] != preset:
        # A square crop scaled to reels is a silent stretch.
        raise ValueError(
            f"tracking path was planned for preset "
            f"{path['preset']!r} but render preset is {_short_repr(preset)}; "
            "re-plan with the render preset")
    width, height = PRESETS[preset]
    # The preset-name guard above is not enough: a forged path with
    # no preset (or a lying one) and a square crop was scaled to
    # reels -- a silent stretch. The crop itself must match the
    # render aspect (2px tolerance for even rounding).
    _crop = path.get("crop") if isinstance(path, dict) else None
    if isinstance(_crop, dict):
        _cw, _ch = _crop.get("width"), _crop.get("height")
        if isinstance(_cw, int) and not isinstance(_cw, bool) \
                and isinstance(_ch, int) \
                and not isinstance(_ch, bool) and _cw > 0 and _ch > 0 \
                and abs(_cw - _ch * width / height) > 2:
            raise ValueError(
                f"tracking crop {_cw}x{_ch} does not match the "
                f"{preset} aspect {width}x{height}; scaling it "
                "would stretch the picture -- re-plan with "
                "`reelforge tracking plan`")
    # SAR normalize must match the display space crop_path planned
    # in. FFmpeg autorotates before the graph and inverts SAR
    # (720x480 SAR 4:3 rot90 enters as 480x720 SAR 3/4, display
    # 480x960): the plain iw*sar scale would produce 360x720 and
    # the planned crop would overflow it. Rotated anamorphic
    # sources normalize the height by 1/sar instead.
    _meta = path.get("source") if isinstance(path, dict) \
        and isinstance(path.get("source"), dict) else {}
    _rotation = _meta.get("rotation")
    if _rotation is not None and (isinstance(_rotation, bool)
            or not isinstance(_rotation, (int, float))
            or not _finite(_rotation)):
        raise ValueError(
            f"crop path source rotation must be a finite number: "
            f"{_short_repr(_rotation)}; regenerate it with `reelforge tracking plan`")
    _sar = _check_sar(_meta.get("sample_aspect_ratio"))
    # Rotated twin of SAR_NORMALIZE: quoted h='...' so the comma
    # in max() cannot split the graph, sar=0 guarded to 1 (the
    # unguarded ih/sar divided by zero on unknown SAR).
    _normalize = (
        "scale=w=iw:h='max(2,trunc(ih/if(gt(sar,0),sar,1)/2)*2)',setsar=1"
        if _sar != 1.0 and _rotation is not None
        and int(round(_rotation)) % 360 in (90, 270)
        else SAR_NORMALIZE)
    from .ffmpeg_tools import safe_tool
    ffmpeg = safe_tool("ffmpeg")
    # Build the COMPLETE graph first, then the command list around it:
    # mutating command[6] used to overwrite the -filter_complex token
    # itself, so every tracked render with audio was malformed.
    graph = (f"[0:v]{_normalize},{crop_expression(path)},scale={width}:{height},fps={fps},"
             f"setsar=1,format=yuv420p[vout]")
    if duration is not None and (isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not _finite(duration)
            or not 0.001 <= duration <= 7 * 24 * 3600):
        # Sub-ms durations format as atrim=0:0.000 (empty audio).
        raise ValueError(
            f"tracking duration must be finite within [0.001, 7d] "
            f"(at least 1ms): {_short_repr(duration)}")
    if has_audio:
        # apad+atrim match audio to the picture: a short track is
        # padded, loudnorm/overlong audio is trimmed back. Only
        # with a known duration — never as a -shortest substitute.
        trim = (f",apad,atrim=0:{float(duration):.3f},"
                "asetpts=PTS-STARTPTS" if duration is not None else "")
        graph += (";[0:a]aresample=48000,"
                  f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000{trim}[aout]")
    from .core import (check_command_length, filter_complex_args,
                       local_input_args)
    # Validate paths BEFORE registering a filter script: a refusal
    # after registration would leak the registry entry/graph.
    from .ffmpeg_tools import _refuse_existing_non_regular
    _refuse_existing_non_regular(source, label="tracking source")
    _refuse_existing_non_regular(output, label="tracking output")
    safe_source, safe_output = _safe(source), _safe(output)
    command = [ffmpeg, "-nostdin", "-hide_banner", "-y",
               *local_input_args(), "-i", safe_source,
               *filter_complex_args(graph), "-map", "[vout]"]
    if has_audio:
        command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
        # Unknown duration: NO -shortest substitute — it truncated
        # the picture whenever the audio track ended first. The
        # video runs its full length; apad/atrim only apply above,
        # when the duration is actually known.
    command += ["-map_metadata", "-1", "-map_chapters", "-1",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-movflags", "+faststart", safe_output]
    return check_command_length(command, label="tracking command")


def callout_anchor(detection: dict[str, float], *, source_width: int,
                   source_height: int,
                   rotation: float | None = None,
                   duration: float | None = None,
                   sample_aspect_ratio: float | None = None) -> dict[str, float]:
    """Normalized callout position beside the face (never over eyes/mouth)."""
    for name, value in (("source_width", source_width),
                        ("source_height", source_height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"{name} must be an integer 2-16384: {_short_repr(value)}")
    source_width, source_height = _display_dimensions(
        source_width, source_height, rotation, sample_aspect_ratio)
    detection = _validate_detection(detection, duration=duration)
    if detection["x"] + detection["w"] <= 0 \
            or detection["x"] >= source_width \
            or detection["y"] + detection["h"] <= 0 \
            or detection["y"] >= source_height:
        # Wholly outside the frame = a detection from another
        # video/dimensions; clamping invented a plausible anchor
        # (same refusal crop_path already makes). Partially
        # outside still clamps below.
        raise ValueError(
            f"detection ({detection['x']:g},{detection['y']:g} "
            f"{detection['w']:g}x{detection['h']:g}) does not "
            f"intersect the {source_width}x{source_height} frame; "
            "the detection does not match this source")
    # Beside the face, never over it: a wide close-up face (right
    # edge past 0.86) clamped the old right-side anchor back ONTO
    # the face. Prefer the right side, fall back to the left, and
    # when neither side fits (face spans the frame) anchor below
    # the chin instead of over the eyes/mouth.
    left = detection["x"] / source_width
    right = (detection["x"] + detection["w"]) / source_width
    y = (detection["y"] + detection["h"] * 0.4) / source_height
    y = min(max(y, 0.14), 0.80)
    if right + 0.06 <= 0.92:
        x = max(right + 0.06, 0.08)
    elif left - 0.06 >= 0.08:
        x = min(left - 0.06, 0.92)
    else:
        bottom = (detection["y"] + detection["h"]) / source_height
        x = min(max((left + right) / 2, 0.08), 0.92)
        y = min(max(bottom + 0.06, 0.14), 0.92)
    return {"x": round(x, 3), "y": round(y, 3)}


def detect_faces_opencv(source: str | Path, *, every_seconds: float = 0.5) -> dict[str, Any]:
    """Optional local detection with OpenCV Haar cascades (boxes only)."""
    from .core import validate_local_path
    validate_local_path(source, label="tracking source")
    if isinstance(every_seconds, bool) \
            or not isinstance(every_seconds, (int, float)) \
            or not _finite(every_seconds) \
            or not 0 < every_seconds <= 3600:
        raise ValueError(
            f"every_seconds must be finite and within (0, 3600]: {every_seconds!r}")
    # Refuse a symlink/junction to UNC BEFORE is_file() follows it:
    # stat() through a link to \\server\share touches SMB (NTLM
    # leak on Windows) before any later probe could refuse it.
    from .ffmpeg_tools import _refuse_existing_non_regular
    _refuse_existing_non_regular(source, label="tracking source")
    if not Path(source).is_file():
        raise FileNotFoundError(f"tracking source not found: {source}")
    try:
        import cv2  # type: ignore
    except ImportError as error:
        raise RuntimeError(
            "opencv-python is not installed. Install the optional extra: "
            "pip install 'opencv-python>=4.8,<4.13' — detection then runs 100% locally, "
            "bounding boxes only, no identity recognition."
        ) from error
    # OpenCV opens the file in its own FFmpeg backend, bypassing the
    # protocol/format whitelist every CLI -i uses: a playlist
    # (HLS/ffconcat) disguised as .mp4 would fetch remote segments /
    # read local files. Probe the container format first and refuse
    # anything that is not a plain local media container.
    from .ffmpeg_tools import probe as _probe
    try:
        _info = _probe(source)
    except Exception as error:
        raise ValueError(
            f"could not probe tracking source {source}: {error}") from error
    _fmt = str(_info.get("format_name", "")).lower()
    _allowed = {"mov", "mp4", "m4a", "3gp", "3g2", "mj2", "matroska",
                "webm", "avi", "mpeg", "mpg", "mpegts", "mpegvideo",
                "asf", "wmv"}
    if not _fmt or not set(_fmt.split(",")) <= _allowed:
        raise ValueError(
            f"tracking source format {_fmt!r} is not a plain local "
            "video container (playlists/HLS/ffconcat are refused): "
            f"{source}")
    # A forged/corrupt header claiming gigantic dimensions must be
    # refused before OpenCV allocates a frame buffer for it.
    for _dim in ("width", "height"):
        _value = _info.get(_dim)
        if _value is None:
            continue  # probe omitted it; frame.shape is checked below
        if isinstance(_value, bool) \
                or not isinstance(_value, (int, float)) \
                or not _finite(_value) \
                or not 0 < _value <= MAX_FRAME_DIM:
            raise ValueError(
                f"tracking source {_dim} {_value!r} is outside "
                f"1-{MAX_FRAME_DIM}; refusing to decode it: {source}")
    _pw, _ph = _info.get("width"), _info.get("height")
    if isinstance(_pw, (int, float)) and isinstance(_ph, (int, float)) \
            and _pw * _ph > MAX_FRAME_PIXELS:
        raise ValueError(
            f"tracking source {_pw}x{_ph} exceeds "
            f"{MAX_FRAME_PIXELS} pixels; refusing to decode it: {source}")
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        raise RuntimeError(
            "OpenCV Haar cascade XML is missing/empty "
            "(haarcascade_frontalface_default.xml); reinstall "
            "opencv-python")
    # Pin OpenCV's FFmpeg backend to the same local-only whitelist
    # the CLI -i uses, so embedded external references (MOV data
    # references, playlists) cannot be resolved by the backend.
    # The env var is read when the capture opens; restore after.
    import os as _os
    _prev_capture_options = _os.environ.get(
        "OPENCV_FFMPEG_CAPTURE_OPTIONS")
    _os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
        "protocol_whitelist;file|format_whitelist;"
        "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpeg,mpg,"
        "mpegts,mpegvideo,asf,wmv")
    # Inherited OPENCV_VIDEOIO_PRIORITY_* can steer backend
    # selection (e.g. prefer a GStreamer/FFmpeg variant that does
    # not honour the capture options above): clear every such
    # variable for the open, restore after. And pin the backend
    # explicitly -- VideoCapture(path) alone lets OpenCV pick
    # any backend, bypassing the FFmpeg whitelist entirely.
    _prev_priority = {name: _os.environ.pop(name)
                      for name in list(_os.environ)
                      if name.startswith("OPENCV_VIDEOIO_PRIORITY_")}
    try:
        _backend = getattr(cv2, "CAP_FFMPEG", None)
        capture = (cv2.VideoCapture(str(source), _backend)
                   if _backend is not None
                   else cv2.VideoCapture(str(source)))
    finally:
        _os.environ.update(_prev_priority)
        if _prev_capture_options is None:
            _os.environ.pop("OPENCV_FFMPEG_CAPTURE_OPTIONS", None)
        else:
            _os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = \
                _prev_capture_options
    if not capture.isOpened():
        capture.release()
        raise ValueError(
            f"could not open video for face detection: {source} "
            "(corrupt file or unsupported codec)")
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or not _finite(fps) or not 0 < fps <= 240:
        fps = 30
    step = max(int(fps * every_seconds), 1)
    detections, index = [], 0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if index % step == 0:
                # Never trust the decoder's frame blindly: shape is
                # checked against the same cap as the probe header
                # before cvtColor allocates its output.
                shape = getattr(frame, "shape", None)
                if not shape or len(shape) < 2 \
                        or not 0 < shape[0] <= MAX_FRAME_DIM \
                        or not 0 < shape[1] <= MAX_FRAME_DIM \
                        or shape[0] * shape[1] > MAX_FRAME_PIXELS \
                        or (len(shape) > 2 and shape[2] not in (1, 3, 4)):
                    raise ValueError(
                        f"decoded frame has implausible shape "
                        f"{shape!r} (cap {MAX_FRAME_DIM}px per side): "
                        f"{source}")
                if len(shape) == 2 or shape[2] == 1:
                    gray = frame if len(shape) == 2 else frame[:, :, 0]
                elif shape[2] == 4:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGRA2GRAY)
                else:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Haar at full 4K/8K resolution is the scan bottleneck:
                # detect on a <=1280px-wide copy, rescale boxes back.
                scale = min(1.0, 1280 / shape[1], 1280 / shape[0]) if shape[1] and shape[0] else 1.0
                small = (cv2.resize(gray, (max(1, int(shape[1] * scale)),
                                           max(1, int(shape[0] * scale))))
                         if scale < 1.0 else gray)
                faces = cascade.detectMultiScale(
                    small, 1.1, 5,
                    minSize=(max(1, int(60 * scale)),) * 2)
                if len(faces):
                    fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
                    x, y, w, h = (fx / scale, fy / scale,
                                  fw / scale, fh / scale)
                    # Container timestamps beat index/fps on VFR;
                    # clamp monotonic so expressions stay ordered.
                    _msec = capture.get(cv2.CAP_PROP_POS_MSEC)
                    _t = (_msec / 1000.0 if _msec and _finite(_msec)
                          and _msec > 0 else index / fps)
                    if detections:
                        _t = max(_t, detections[-1]["t"])
                    detections.append({"t": round(_t, 3), "x": int(x),
                                       "y": int(y), "w": int(w), "h": int(h)})
                    if len(detections) > 200_000:
                        raise ValueError(
                            "too many detections (cap 200000); "
                            "raise every_seconds")
            index += 1
            if index > 2_000_000:
                raise ValueError(
                    "tracking source too long to scan "
                    "(cap 2000000 frames read); trim it or raise "
                    "every_seconds")
    finally:
        capture.release()
    if not detections:
        raise ValueError("no faces detected; check lighting/framing")
    return {"detections": detections, "engine": "opencv-haar-local"}
