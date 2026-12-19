"""B-roll planning: asset catalog, semantic matching and FFmpeg overlays.

The plan is JSON first (reviewable, license-aware), render second. Assets can
be local files today; stock/AI providers only need to drop files plus a
sidecar ``<file>.json`` with title/tags/license/source into the catalog.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import stat
import unicodedata
from pathlib import Path
from typing import Any, Iterable

from .core import PRESETS, Word, group_words

MEDIA_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".png", ".jpg", ".jpeg", ".webp"}
MAX_CATALOG_ASSETS = 100_000
MAX_SCAN_VISITED = 250_000
STOPWORDS = {
    "a", "o", "e", "de", "do", "da", "em", "no", "na", "que", "para", "com",
    "um", "uma", "você", "voce", "se", "por", "ao", "os", "as", "the", "and",
    "to", "of", "in", "is", "you", "for", "on", "with",
}



def _safe(path):
    from .core import validate_local_path
    text = validate_local_path(path)
    return "./" + text if text.startswith("-") else text


def _tokens(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return {t for t in re.findall(r"[a-z0-9]+", folded) if len(t) > 2 and t not in STOPWORDS}


def scan_catalog(folder: str | Path) -> list[dict[str, Any]]:
    """Catalog every media file under ``folder`` with sidecar metadata."""
    from .core import validate_local_path
    validate_local_path(folder, label="b-roll folder")
    root = Path(folder)
    if not root.exists():
        raise FileNotFoundError(f"b-roll folder not found: {root}")
    if not root.is_dir():
        raise ValueError(f"b-roll folder is not a directory: {root}")
    assets: list[dict[str, Any]] = []
    # Iterative walk with a visited-entries cap: sorted(rglob("*"))
    # materialized the whole tree (a hostile/huge folder hangs or OOMs
    # before any cap fires) and followed symlinked assets/sidecars out
    # of the catalog root. Symlinks are skipped, never cataloged.
    max_visited = MAX_SCAN_VISITED
    visited = 0
    pending = [root]
    media_paths: list[Path] = []
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    visited += 1
                    if visited > max_visited:
                        raise ValueError(
                            "b-roll folder too large to scan "
                            f"(cap {max_visited} entries visited); "
                            "point --folder at a smaller catalog")
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False) \
                            and Path(entry.name).suffix.lower() \
                            in MEDIA_SUFFIXES:
                        if len(media_paths) >= MAX_CATALOG_ASSETS:
                            raise ValueError(
                                "b-roll catalog too large "
                                f"(cap {MAX_CATALOG_ASSETS} assets)")
                        media_paths.append(Path(entry.path))
        except OSError:
            if folder == root:
                raise
            continue  # unreadable subfolder: skip, keep cataloging
    for path in sorted(media_paths):
        meta: dict[str, Any] = {}
        sidecar = path.with_suffix(path.suffix + ".json")
        if os.path.lexists(sidecar):
            try:
                # Regular file only, never a link/fifo/device, and a
                # bounded read (stat-then-read races a growing file).
                info = sidecar.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("sidecar is not a regular file")
                with open(sidecar, "rb") as handle:
                    raw_sidecar = handle.read(1024 * 1024 + 1)
                if len(raw_sidecar) > 1024 * 1024:
                    raise ValueError("sidecar too large (>1 MiB)")
                meta = json.loads(raw_sidecar.decode("utf-8-sig"))
                if not isinstance(meta, dict):
                    raise ValueError("sidecar is not a JSON object")
                if not isinstance(meta.get("tags", []), list) \
                        or len(meta.get("tags", [])) > 1000:
                    raise ValueError("sidecar tags must be a list of strings")
            except (ValueError, OSError, RecursionError, UnicodeDecodeError):
                meta = {"sidecar_error": str(sidecar)}
        title = str(meta.get("title") or path.stem.replace("-", " ").replace("_", " "))
        tags = [str(t) for t in meta.get("tags", [])]
        assets.append({
            "path": str(path),
            "kind": "image" if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else "video",
            "title": title,
            "tags": tags,
            "license": meta.get("license", "unknown — verify before publishing"),
            "source": meta.get("source", "local"),
            "credit": meta.get("credit", ""),
            "tokens": sorted(_tokens(title + " " + " ".join(tags) + " " + path.stem)),
            **({"sidecar_error": meta["sidecar_error"]}
               if "sidecar_error" in meta else {}),
        })
    return assets


def match_assets(text: str, catalog: Iterable[dict[str, Any]], *, limit: int = 3) -> list[dict[str, Any]]:
    """Rank catalog assets by token overlap with a spoken phrase."""
    if isinstance(limit, bool) or not isinstance(limit, int) \
            or not 0 <= limit <= 1000:
        raise ValueError(f"limit must be an integer 0-1000: {limit!r}")
    if not isinstance(text, str):
        raise ValueError(f"match text must be a string: {text!r}")
    wanted = _tokens(text)
    scored = []
    for asset in catalog:
        if not isinstance(asset, dict) or not asset.get("path"):
            raise ValueError(
                f"b-roll catalog entry lacks a 'path': {asset!r}; "
                "regenerate it with `reelforge broll scan`")
        tokens = asset.get("tokens", [])
        if isinstance(tokens, str) or not isinstance(tokens, (list, tuple, set)):
            raise ValueError(
                f"b-roll catalog tokens must be a list: {asset!r}; "
                "regenerate it with `reelforge broll scan`")
        overlap = wanted & {str(t) for t in tokens}
        if overlap:
            scored.append({**asset, "score": len(overlap), "matched": sorted(overlap)})
    scored.sort(key=lambda a: (-a["score"], a["path"]))
    return scored[:limit]


def plan_broll(words: list[Word], catalog: list[dict[str, Any]], *,
               every_seconds: float = 7.0, slot_duration: float = 2.6,
               mode: str = "pip") -> dict[str, Any]:
    """Propose B-roll slots on phrase boundaries, matched to the catalog.

    Slots never cover the hook (first 3s) and keep gaps so the speaker's
    face remains the anchor of the edit.
    """
    if not isinstance(mode, str) or mode not in {"pip", "fullscreen", "split"}:
        raise ValueError("mode must be pip, fullscreen or split")
    if isinstance(every_seconds, bool) \
            or not isinstance(every_seconds, (int, float)) \
            or not math.isfinite(every_seconds) or not 0 < every_seconds <= 3600:
        raise ValueError("every_seconds must be finite and within (0, 3600]")
    if isinstance(slot_duration, bool) \
            or not isinstance(slot_duration, (int, float)) \
            or not math.isfinite(slot_duration) or not 0 < slot_duration <= 3600:
        raise ValueError("slot_duration must be finite and within (0, 3600]")
    if isinstance(catalog, list) and len(catalog) > 100_000:
        raise ValueError(f"b-roll catalog too large: {len(catalog)} (cap 100000)")
    phrases = group_words(words, max_words=9, max_chars=64, max_duration=4.5)
    if len(phrases) > 10_000:
        raise ValueError(f"too many b-roll phrases: {len(phrases)} (cap 10000)")
    slots: list[dict[str, Any]] = []
    next_allowed = 3.0
    for phrase in phrases:
        start, end = phrase[0].start, phrase[-1].end
        if start < next_allowed:
            continue
        text = " ".join(w.text for w in phrase)
        matches = match_assets(text, catalog)
        slot_end = min(max(w.end for w in phrase), start + slot_duration)
        if slot_end - start < 0.4:
            continue  # sub-0.4s flash: never emit a slot that just blinks
        slots.append({
            "start": round(start, 3),
            "end": round(slot_end, 3),
            "phrase": text,
            "mode": mode,
            "asset": matches[0]["path"] if matches else None,
            "alternatives": [m["path"] for m in matches[1:]],
            "license": matches[0]["license"] if matches else None,
            "needs_asset": not matches,
            "search_query": " ".join(sorted(_tokens(text))[:6]),
        })
        next_allowed = start + every_seconds
    return {
        "version": 1,
        "mode": mode,
        "slots": slots,
        "unmatched": sum(1 for s in slots if s["needs_asset"]),
        "license_manifest": [
            {"asset": s["asset"], "license": s["license"]}
            for s in slots if s["asset"]
        ],
    }


def build_broll_command(base: str | Path, plan: dict[str, Any], output: str | Path, *,
                        preset: str = "reels", fps: int = 30,
                        mode: str | None = None,
                        base_duration: float | None = None) -> list[str]:
    """FFmpeg command compositing planned B-roll over an edited base video.

    ``pip`` keeps the speaker full-frame with a rounded-corner-look inset;
    ``fullscreen`` covers the frame during the slot; ``split`` stacks B-roll
    on top and speaker below. Audio always comes from the base.
    """
    if mode is not None and (not isinstance(mode, str)
                             or mode not in {"pip", "fullscreen", "split"}):
        raise ValueError("mode must be pip, fullscreen or split")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {fps!r}")
    from .core import validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="b-roll output")
    if not isinstance(plan, dict) or not isinstance(plan.get("slots", []), list):
        raise ValueError("b-roll plan must be an object with a slots list")
    width, height = PRESETS[preset]
    # Base duration, when known (explicit arg wins over plan metadata),
    # bounds every slot: an overlay past the end of the base video is a
    # plan/video mismatch, not a render.
    if base_duration is None:
        base_duration = plan.get("base_duration", plan.get("duration"))
    if base_duration is not None and (
            isinstance(base_duration, bool)
            or not isinstance(base_duration, (int, float))
            or not math.isfinite(base_duration)
            or not 0 < base_duration <= 7 * 24 * 3600):
        raise ValueError(
            f"b-roll base duration must be finite within (0, 7d]: "
            f"{base_duration!r}")
    if len(plan.get("slots", [])) > 512:
        raise ValueError(
            f"b-roll plan has too many slots: {len(plan['slots'])} (cap 512)")
    slots = []
    for raw_slot in plan.get("slots", []):
        if not isinstance(raw_slot, dict):
            raise ValueError(f"b-roll slot is not an object: {raw_slot!r}")
        if not raw_slot.get("asset"):
            continue
        if not isinstance(raw_slot["asset"], str):
            raise ValueError(f"b-roll slot asset must be a path string: {raw_slot!r}")
        # Normalize string timings ("1.5") to floats once: later
        # arithmetic (end-start) must not die with a bare TypeError.
        try:
            start, end = float(raw_slot["start"]), float(raw_slot["end"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"b-roll slot lacks numeric start/end: {raw_slot!r}") from error
        if isinstance(raw_slot["start"], bool) or isinstance(raw_slot["end"], bool) \
                or not (math.isfinite(start) and math.isfinite(end)) \
                or start < 0 or start > 7 * 24 * 3600 \
                or end <= start or end - start > 3600:
            raise ValueError(
                "b-roll slot must satisfy 0 <= start <= 7d < end "
                f"(finite, <=1h long): {raw_slot!r}")
        if base_duration is not None and end > float(base_duration) + 0.05:
            raise ValueError(
                f"b-roll slot ends at {end}s, beyond the base duration "
                f"{base_duration}s; the plan does not match this video")
        if slots and start < slots[-1]["end"]:
            raise ValueError(
                "b-roll slots must be chronological and non-overlapping: "
                f"slot at {start}s overlaps the previous slot ending "
                f"at {slots[-1]['end']}s")
        slot = {**raw_slot, "start": start, "end": end}
        slot_mode = mode or slot.get("mode", plan.get("mode", "pip"))
        if slot_mode not in {"pip", "fullscreen", "split"}:
            raise ValueError(
                f"unknown b-roll mode {slot_mode!r}; use pip, fullscreen or split")
        slots.append(slot)
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    from .core import local_input_args
    command = [ffmpeg, "-nostdin", "-hide_banner", "-y",
               *local_input_args(), "-i", _safe(base)]
    for slot in slots:
        slot_len = f"{slot['end'] - slot['start']:.3f}"
        command += local_input_args()
        if Path(slot["asset"]).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            command += ["-loop", "1", "-t", slot_len]
        else:
            # A clip shorter than its slot loops to fill it instead of
            # vanishing mid-slot; -t bounds the looped input.
            command += ["-stream_loop", "-1", "-t", slot_len]
        command += ["-i", _safe(slot["asset"])]
    base_chain = (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                  f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p")
    if not slots:
        graph = base_chain + "[vout]"
    else:
        parts: list[str] = [base_chain + "[base]"]
        current = "[base]"
        for i, slot in enumerate(slots, start=1):
            slot_mode = mode or slot.get("mode", plan.get("mode", "pip"))
            if slot_mode == "fullscreen":
                parts.append(
                    f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB[b{i}]"
                )
                x = y = "0"
            elif slot_mode == "split":
                half = height // 2
                parts.append(
                    f"[{i}:v]scale={width}:{half}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{half},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB[b{i}]"
                )
                x, y = "0", "0"
            else:  # pip
                pip_w = int(width * 0.42)
                pip_h = int(pip_w * 9 / 16)
                parts.append(
                    f"[{i}:v]scale={pip_w}:{pip_h}:force_original_aspect_ratio=increase,"
                    f"crop={pip_w}:{pip_h},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB,"
                    f"drawbox=x=0:y=0:w=iw:h=ih:color=0xFFD700:t=6[b{i}]"
                )
                x, y = f"W-w-{int(width * 0.05)}", f"{int(height * 0.16)}"
            nxt = f"[v{i}]" if i < len(slots) else "[vout]"
            parts.append(
                f"{current}[b{i}]overlay=x={x}:y={y}:"
                f"enable='between(t,{slot['start']:.3f},{slot['end']:.3f})':"
                f"eof_action=pass{nxt}"
            )
            current = nxt
        graph = ";".join(parts)
    from .core import filter_complex_args
    command += [
        *filter_complex_args(graph), "-map", "[vout]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", _safe(output),
    ]
    return command
