"""Face tracking: detection smoothing, auto-reframe crop paths, anchors.

Detections are JSON (``[{t, x, y, w, h}]`` in source pixels) from any
engine. ReelForge smooths them into a stable crop path, emits an FFmpeg
crop expression, and can run OpenCV Haar detection locally when the
optional ``opencv-python`` package is installed. No face data leaves the
machine and no identity recognition is performed — boxes only.
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from typing import Any

from .core import PRESETS


def _safe(path: str | Path) -> str:
    from .core import validate_local_path
    text = validate_local_path(path)
    return "./" + text if text.startswith("-") else text


def _validate_detection(row: Any, index: int = 0) -> dict[str, float]:
    if not isinstance(row, dict):
        raise ValueError(f"detection #{index} is not an object: {row!r}")
    det = {}
    for key in ("t", "x", "y", "w", "h"):
        value = row.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"detection #{index} {key} must be a number: {value!r}")
        if not math.isfinite(value):
            raise ValueError(f"detection #{index} {key} must be finite: {value!r}")
        det[key] = float(value)
    if det["t"] < 0 or det["w"] <= 0 or det["h"] <= 0:
        raise ValueError(
            f"detection #{index} must satisfy t >= 0, w > 0, h > 0: {row!r}")
    return det


def load_detections(path: str | Path) -> list[dict[str, float]]:
    from .core import validate_local_path
    validate_local_path(path, label="detections file")
    try:
        if Path(path).stat().st_size > 64 * 1024 * 1024:
            raise ValueError(f"detections file too large (>64 MiB): {path}")
        text = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"detections file is not valid UTF-8: {path} ({error})") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"invalid JSON in detections {path}: {error.msg} "
            f"(line {error.lineno}, column {error.colno})") from error
    except RecursionError as error:
        raise ValueError(
            f"detections JSON is nested too deeply: {path}") from error
    rows = data.get("detections", data) if isinstance(data, dict) else data
    if isinstance(rows, list) and len(rows) > 200_000:
        raise ValueError(f"too many detections: {len(rows)} (cap 200000)")
    if not isinstance(rows, list):
        raise ValueError("detections must be a JSON list of {t, x, y, w, h}")
    detections = [_validate_detection(row, i) for i, row in enumerate(rows)]
    detections.sort(key=lambda d: d["t"])
    if not detections:
        raise ValueError("no face detections in file")
    return detections


def smooth_path(detections: list[dict[str, float]], *, alpha: float = 0.35,
                deadband_px: float = 6.0) -> list[dict[str, float]]:
    """Exponential smoothing + deadband so the crop never jitters."""
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) \
            or not math.isfinite(alpha) or not 0 < alpha <= 1:
        raise ValueError("alpha must be finite and within (0, 1]")
    if isinstance(deadband_px, bool) \
            or not isinstance(deadband_px, (int, float)) \
            or not math.isfinite(deadband_px) or deadband_px < 0:
        raise ValueError("deadband_px must be finite and >= 0")
    if not detections:
        raise ValueError("no face detections to smooth")
    if len(detections) > 200_000:
        raise ValueError(f"too many detections: {len(detections)} (cap 200000)")
    smoothed: list[dict[str, float]] = []
    cx = cy = None
    for index, det in enumerate(detections):
        det = _validate_detection(det, index)
        center_x, center_y = det["x"] + det["w"] / 2, det["y"] + det["h"] / 2
        if cx is None:
            cx, cy = center_x, center_y
        else:
            next_x = cx + alpha * (center_x - cx)
            next_y = cy + alpha * (center_y - cy)
            if abs(next_x - cx) >= deadband_px:
                cx = next_x
            if abs(next_y - cy) >= deadband_px:
                cy = next_y
        smoothed.append({"t": det["t"], "cx": round(cx, 1), "cy": round(cy, 1),
                         "w": det["w"], "h": det["h"]})
    return smoothed


def crop_path(detections: list[dict[str, float]], *, source_width: int,
              source_height: int, preset: str = "reels",
              headroom: float = 0.38) -> dict[str, Any]:
    """Crop rectangle per keyframe keeping the face at ``headroom`` height."""
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    for name, value in (("source_width", source_width),
                        ("source_height", source_height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"{name} must be an integer 2-16384: {value!r}")
    if isinstance(headroom, bool) or not isinstance(headroom, (int, float)) \
            or not math.isfinite(headroom) or not 0 <= headroom <= 1:
        raise ValueError(f"headroom must be finite within 0-1: {headroom!r}")
    target_w, target_h = PRESETS[preset]
    aspect = target_w / target_h
    if source_width < 2 or source_height < 2:
        raise ValueError("source frame too small to crop (need at least 2x2)")
    crop_h = source_height
    crop_w = int(crop_h * aspect)
    if crop_w > source_width:
        crop_w = source_width
        crop_h = int(crop_w / aspect)
    crop_w = max(2, crop_w - crop_w % 2)
    crop_h = max(2, crop_h - crop_h % 2)
    crop_w = min(crop_w, source_width - source_width % 2 or 2)
    crop_h = min(crop_h, source_height - source_height % 2 or 2)
    if not detections:
        raise ValueError("crop_path needs at least one detection")
    ordered = sorted(detections, key=lambda d: _validate_detection(d)["t"])
    keyframes = []
    for point in smooth_path(ordered):
        x = min(max(int(point["cx"] - crop_w / 2), 0), source_width - crop_w)
        y = min(max(int(point["cy"] - crop_h * headroom), 0), source_height - crop_h)
        keyframes.append({"t": point["t"], "x": x, "y": y,
                          "w": crop_w, "h": crop_h})
    return {
        "version": 1, "preset": preset,
        "source": {"width": source_width, "height": source_height},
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
    crop = path.get("crop") if isinstance(path.get("crop"), dict) else {}
    for key in ("width", "height"):
        value = crop.get(key)
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"crop {key} must be an integer 2-16384: {value!r}")
    frames = []
    previous_t = None
    for index, frame in enumerate(path["keyframes"]):
        if not isinstance(frame, dict):
            raise ValueError(f"crop keyframe #{index} is not an object: {frame!r}")
        clean = {}
        for key in ("t", "x", "y", "w", "h"):
            value = frame.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value):
                raise ValueError(
                    f"crop keyframe #{index} {key} must be a finite number: {value!r}")
            clean[key] = float(value)
        if clean["t"] < 0 or clean["x"] < 0 or clean["y"] < 0 \
                or not 2 <= clean["w"] <= 16384 or not 2 <= clean["h"] <= 16384:
            raise ValueError(f"crop keyframe #{index} out of range: {frame!r}")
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
        return f"crop={frames[0]['w']}:{frames[0]['h']}:{frames[0]['x']}:{frames[0]['y']}"

    def axis(key: str) -> str:
        expr = str(frames[-1][key])
        for a, b in zip(reversed(frames[:-1]), reversed(frames[1:])):
            span = max(b["t"] - a["t"], 0.001)
            lerp = f"({a[key]}+({b[key]}-{a[key]})*(t-{a['t']:.3f})/{span:.3f})"
            expr = f"if(lt(t,{b['t']:.3f}),{lerp},{expr})"
        return expr

    w, h = path["crop"]["width"], path["crop"]["height"]
    return f"crop={w}:{h}:x='{axis('x')}':y='{axis('y')}'"


def build_tracked_render_command(source: str | Path, output: str | Path,
                                 path: dict[str, Any], *,
                                 preset: str = "reels", fps: int = 30,
                                 has_audio: bool = True) -> list[str]:
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {fps!r}")
    from .core import validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="tracking output")
    width, height = PRESETS[preset]
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    # Build the COMPLETE graph first, then the command list around it:
    # mutating command[6] used to overwrite the -filter_complex token
    # itself, so every tracked render with audio was malformed.
    graph = (f"[0:v]{crop_expression(path)},scale={width}:{height},fps={fps},"
             f"setsar=1,format=yuv420p[vout]")
    if has_audio:
        graph += (";[0:a]aresample=48000,"
                  "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    from .core import filter_complex_args
    command = [ffmpeg, "-nostdin", "-hide_banner", "-y", "-i", _safe(source),
               *filter_complex_args(graph), "-map", "[vout]"]
    if has_audio:
        command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    command += ["-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-movflags", "+faststart", _safe(output)]
    return command


def callout_anchor(detection: dict[str, float], *, source_width: int,
                   source_height: int) -> dict[str, float]:
    """Normalized callout position beside the face (never over eyes/mouth)."""
    for name, value in (("source_width", source_width),
                        ("source_height", source_height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 2 <= value <= 16384:
            raise ValueError(f"{name} must be an integer 2-16384: {value!r}")
    detection = _validate_detection(detection)
    x = (detection["x"] + detection["w"]) / source_width
    y = (detection["y"] + detection["h"] * 0.4) / source_height
    return {"x": round(min(max(x + 0.06, 0.08), 0.92), 3),
            "y": round(min(max(y, 0.14), 0.80), 3)}


def detect_faces_opencv(source: str | Path, *, every_seconds: float = 0.5) -> dict[str, Any]:
    """Optional local detection with OpenCV Haar cascades (boxes only)."""
    from .core import validate_local_path
    validate_local_path(source, label="tracking source")
    if isinstance(every_seconds, bool) \
            or not isinstance(every_seconds, (int, float)) \
            or not math.isfinite(every_seconds) \
            or not 0 < every_seconds <= 3600:
        raise ValueError(
            f"every_seconds must be finite and within (0, 3600]: {every_seconds!r}")
    if not Path(source).is_file():
        raise FileNotFoundError(f"tracking source not found: {source}")
    try:
        import cv2  # type: ignore
    except ImportError as error:
        raise RuntimeError(
            "opencv-python is not installed. Install the optional extra: "
            "pip install opencv-python — detection then runs 100% locally, "
            "bounding boxes only, no identity recognition."
        ) from error
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        capture.release()
        raise ValueError(
            f"could not open video for face detection: {source} "
            "(corrupt file or unsupported codec)")
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or not math.isfinite(fps) or fps <= 0:
        fps = 30
    step = max(int(fps * every_seconds), 1)
    detections, index = [], 0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if index % step == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
                if len(faces):
                    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                    detections.append({"t": round(index / fps, 3), "x": int(x),
                                       "y": int(y), "w": int(w), "h": int(h)})
                    if len(detections) > 200_000:
                        raise ValueError(
                            "too many detections (cap 200000); "
                            "raise every_seconds")
            index += 1
    finally:
        capture.release()
    if not detections:
        raise ValueError("no faces detected; check lighting/framing")
    return {"detections": detections, "engine": "opencv-haar-local"}
