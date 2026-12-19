"""Retake detection: repeated phrases keep only the clean last take."""

from __future__ import annotations

import difflib
import math
from collections import Counter
import re
import unicodedata
from typing import Any

from .core import MAX_WORDS, Word, group_words, segments_from_edl


def _normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", "", folded).strip()


def detect_retakes(words: list[Word], *, threshold: float = 0.72,
                   window_seconds: float = 45.0) -> dict[str, Any]:
    """Find phrases repeated within a window; propose removing earlier takes.

    Similarity is token-sequence based, so a restarted sentence with a
    changed ending still matches its clean re-recording.
    """
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) \
            or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError(f"threshold must be finite and within 0-1: {threshold!r}")
    if isinstance(window_seconds, bool) \
            or not isinstance(window_seconds, (int, float)) \
            or not math.isfinite(window_seconds) \
            or not 0 <= window_seconds <= 3600:
        raise ValueError(
            f"window_seconds must be finite and within 0-3600: {window_seconds!r}")
    if len(words) > MAX_WORDS:
        raise ValueError(f"too many words: {len(words)} (cap {MAX_WORDS})")
    phrases = group_words(words, max_words=14, max_chars=110, max_duration=7.0)
    if len(phrases) > 20_000:
        raise ValueError(f"too many phrases: {len(phrases)} (cap 20000)")
    entries = []
    for i, phrase in enumerate(phrases):
        text = " ".join(w.text for w in phrase)
        norm = _normalize(text)
        entries.append({
            "index": i, "start": round(phrase[0].start, 3),
            "end": round(max(w.end for w in phrase), 3), "text": text,
            "norm": norm, "tokens": norm.split(),
            "chars": Counter(norm), "prefix": norm[:24],
        })
    # A shared prefix lowers the bar a little, but never below what
    # the caller's threshold implies: threshold=0.95 must not delete a
    # phrase that merely starts alike (ratio 0.6).
    prefix_bar = min(threshold, max(0.55, threshold - 0.17))
    removals: list[dict[str, Any]] = []
    removed_indexes: set[int] = set()
    for i, earlier in enumerate(entries):
        if i in removed_indexes or len(earlier["tokens"]) < 3:
            continue
        # Full SequenceMatcher.ratio() on every pair is quadratic and
        # slow (200 phrases ~25s). Cheap upper bounds first — length
        # ratio and character-multiset overlap both cap the true
        # ratio — and a hard cap on full comparisons per phrase;
        # exact repeats are always caught without the matcher.
        full_comparisons = 0
        for later in entries[i + 1:]:
            if later["start"] - earlier["end"] > window_seconds:
                break
            if len(later["tokens"]) < 3:
                continue
            if later["norm"] == earlier["norm"]:
                ratio = 1.0
            else:
                len_a, len_b = len(earlier["norm"]), len(later["norm"])
                if 2 * min(len_a, len_b) / (len_a + len_b) < prefix_bar:
                    continue
                shared = sum((earlier["chars"] & later["chars"]).values())
                if 2 * shared / (len_a + len_b) < prefix_bar:
                    continue
                if full_comparisons >= 64:
                    continue
                full_comparisons += 1
                ratio = difflib.SequenceMatcher(
                    None, earlier["norm"], later["norm"],
                    autojunk=False).ratio()
            prefix = later["norm"].startswith(earlier["prefix"])
            if ratio >= threshold or (prefix and ratio >= prefix_bar):
                removals.append({
                    "remove_index": earlier["index"],
                    "remove_start": earlier["start"],
                    "remove_end": earlier["end"],
                    "removed_text": earlier["text"],
                    "kept_index": later["index"],
                    "kept_text": later["text"],
                    "similarity": round(ratio, 3),
                    "reason": "repeated phrase; keeping the later take",
                })
                removed_indexes.add(i)
                break
    return {
        "version": 1, "threshold": threshold,
        "phrases": len(entries), "retakes_found": len(removals),
        "removals": removals,
        "removed_seconds": round(
            sum(r["remove_end"] - r["remove_start"] for r in removals), 3),
        "note": "Review before cutting: intentional repetition (rhetoric, "
                "chorus, emphasis) looks identical to a retake.",
    }


def apply_retakes_to_edl(edl: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    """Subtract removal ranges from EDL segments, recomputing durations."""
    if not isinstance(report, dict) or not isinstance(report.get("removals"), list):
        raise ValueError("retake report must be an object with a removals list")
    if len(report["removals"]) > 20_000:
        raise ValueError(
            f"retake report has too many removals: {len(report['removals'])} "
            "(cap 20000)")
    # Validate the EDL itself (segments, overlap, zoom) instead of
    # trusting forged segment dicts.
    validated = segments_from_edl(edl)
    removals = []
    for entry in report["removals"]:
        try:
            start, end = entry["remove_start"], entry["remove_end"]
        except (KeyError, TypeError) as error:
            raise ValueError(f"retake removal lacks remove_start/remove_end: {entry!r}") from error
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in (start, end)) or not (math.isfinite(start)
               and math.isfinite(end)) or not 0 <= start < end:
            raise ValueError(f"invalid retake removal range: {entry!r}")
        removals.append((float(start), float(end)))
    kept: list[dict[str, Any]] = []
    effective = 0
    for segment in validated:
        pieces = [(segment.start, segment.end)]
        for cut_start, cut_end in removals:
            next_pieces = []
            for start, end in pieces:
                if cut_end <= start or cut_start >= end:
                    next_pieces.append((start, end))
                    continue
                if cut_start > start:
                    next_pieces.append((start, cut_start))
                if cut_end < end:
                    next_pieces.append((cut_end, end))
            pieces = next_pieces
        for start, end in pieces:
            if end - start >= 0.12:
                kept.append({"start": round(start, 3), "end": round(end, 3),
                             "duration": round(end - start, 3),
                             "zoom": segment.zoom})
    # Only removals that actually intersect a kept segment count as
    # applied; a removal outside the EDL changes nothing.
    effective = sum(
        1 for cut_start, cut_end in removals
        if any(cut_start < seg.end and cut_end > seg.start
               for seg in validated))
    if not kept:
        raise ValueError(
            "retake removals would delete the whole edit; refusing to "
            "produce an empty EDL (review the removals/threshold)")
    for i, segment in enumerate(kept):
        segment["index"] = i
    edited = sum(s["duration"] for s in kept)
    source_duration = edl.get("source_duration", edited)
    if isinstance(source_duration, bool) \
            or not isinstance(source_duration, (int, float)) \
            or not math.isfinite(source_duration) or source_duration <= 0:
        source_duration = edited
    return {
        **edl, "segments": kept,
        "edited_duration": round(edited, 3),
        "removed_duration": round(
            max(0.0, float(source_duration) - edited), 3),
        "retakes_applied": effective,
        "retakes_ignored": len(removals) - effective,
    }
