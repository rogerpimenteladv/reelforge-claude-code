"""Retake detection: repeated phrases keep only the clean last take."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any

from .core import Word, group_words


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
    phrases = group_words(words, max_words=14, max_chars=110, max_duration=7.0)
    entries = []
    for i, phrase in enumerate(phrases):
        text = " ".join(w.text for w in phrase)
        entries.append({
            "index": i, "start": round(phrase[0].start, 3),
            "end": round(phrase[-1].end, 3), "text": text,
            "norm": _normalize(text),
        })
    removals: list[dict[str, Any]] = []
    removed_indexes: set[int] = set()
    for i, earlier in enumerate(entries):
        if i in removed_indexes or len(earlier["norm"].split()) < 3:
            continue
        for later in entries[i + 1:]:
            if later["start"] - earlier["end"] > window_seconds:
                break
            ratio = difflib.SequenceMatcher(
                None, earlier["norm"], later["norm"]).ratio()
            prefix = later["norm"].startswith(earlier["norm"][:24])
            if ratio >= threshold or (prefix and ratio >= 0.55):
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
    removals = [(r["remove_start"], r["remove_end"]) for r in report["removals"]]
    kept: list[dict[str, Any]] = []
    for segment in edl.get("segments", []):
        pieces = [(float(segment["start"]), float(segment["end"]))]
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
                             "zoom": segment.get("zoom", 1.0)})
    if not kept:
        raise ValueError(
            "retake removals would delete the whole edit; refusing to "
            "produce an empty EDL (review the removals/threshold)")
    for i, segment in enumerate(kept):
        segment["index"] = i
    edited = sum(s["duration"] for s in kept)
    return {
        **edl, "segments": kept,
        "edited_duration": round(edited, 3),
        "removed_duration": round(
            max(0.0, float(edl.get("source_duration", edited)) - edited), 3),
        "retakes_applied": len(removals),
    }
