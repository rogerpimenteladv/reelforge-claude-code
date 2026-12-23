"""Retake detection: repeated phrases keep only the clean last take."""

from __future__ import annotations

import bisect
import difflib
import math
from collections import Counter
import re
import unicodedata
from typing import Any

from .core import Word, _collect_words, group_words, segments_from_edl


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False


def _normalize(text: str) -> str:
    # casefold first (ß->ss), keep every alphabet: [a-z0-9] erased
    # Chinese/Arabic/Cyrillic repeats into empty norms.
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(
        "".join(c if c.isalnum() else " " for c in folded).split())


def _union_seconds(removals) -> float:
    """Total removed time with overlapping ranges merged once."""
    spans = sorted((float(r["remove_start"]), float(r["remove_end"]))
                   for r in removals
                   if float(r["remove_end"]) > float(r["remove_start"]))
    total = 0.0
    cur_s = cur_e = None
    for start, end in spans:
        if cur_s is None:
            cur_s, cur_e = start, end
        elif start <= cur_e:
            cur_e = max(cur_e, end)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = start, end
    if cur_s is not None:
        total += cur_e - cur_s
    return total


def detect_retakes(words: list[Word], *, threshold: float = 0.72,
                   window_seconds: float = 45.0) -> dict[str, Any]:
    """Find phrases repeated within a window; propose removing earlier takes.

    Similarity is token-sequence based, so a restarted sentence with a
    changed ending still matches its clean re-recording.
    """
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) \
            or not _finite(threshold) or not 0.3 < threshold <= 1:
        # A near-zero threshold matches unrelated phrases (ratio >= 0
        # is always true) and --edl would delete legitimate content.
        raise ValueError(
            f"threshold must be finite and within (0.3, 1]: {threshold!r}")
    if isinstance(window_seconds, bool) \
            or not isinstance(window_seconds, (int, float)) \
            or not _finite(window_seconds) \
            or not 0 <= window_seconds <= 3600:
        raise ValueError(
            f"window_seconds must be finite and within 0-3600: {window_seconds!r}")
    words = _collect_words(words)
    phrases = group_words(words, max_words=14, max_chars=110, max_duration=7.0)
    if len(phrases) > 20_000:
        raise ValueError(f"too many phrases: {len(phrases)} (cap 20000)")
    entries = []
    for i, phrase in enumerate(phrases):
        text = " ".join(w.text for w in phrase)
        norm = _normalize(text)
        entries.append({
            "index": i, "start": math.floor(phrase[0].start * 1000) / 1000,
            "end": math.ceil(max(w.end for w in phrase) * 1000) / 1000, "text": text,
            "norm": norm, "tokens": norm.split(),
            "chars": Counter(norm), "prefix": norm[:24],
        })
    # A shared prefix lowers the bar a little, but never below what
    # the caller's threshold implies: threshold=0.95 must not delete a
    # phrase that merely starts alike (ratio 0.6).
    prefix_bar = min(threshold, max(0.55, threshold - 0.17))
    removals: list[dict[str, Any]] = []
    removed_indexes: set[int] = set()
    # Inverted index, never an all-pairs scan: at the 20k-phrase cap
    # with a 3600s window the pair loop is quadratic (hours). A pair
    # can only reach prefix_bar when it shares vocabulary, so index
    # each phrase by its tokens, by each token's 4-char prefix (a
    # re-take with every word slightly mis-heard still collides) and
    # by the phrase prefix. Keys whose posting list explodes (a word
    # in thousands of phrases carries no signal) are dropped from
    # the index; a global comparison budget bounds the rest. Either
    # cut sets search_truncated so the report never claims an
    # exhaustive search it did not do.
    max_posting = 512
    max_candidate_pairs = 500_000
    max_full_comparisons = 50_000

    def _keys(entry: dict[str, Any]) -> set[str]:
        keys = {"t:" + token for token in entry["tokens"]}
        keys |= {"p:" + token[:4] for token in entry["tokens"]
                 if len(token) >= 4}
        if entry["prefix"]:
            keys.add("x:" + entry["prefix"])
        # Character trigrams: a retake where every word was
        # mis-heard (casa->cata, mesa->meta) shares no token or
        # 4-char prefix yet scores >threshold; trigrams collide.
        norm = entry["norm"].replace(" ", "")
        keys |= {"g:" + norm[i:i + 3] for i in range(len(norm) - 2)}
        return keys

    index: dict[str, list[int]] = {}
    for pos, entry in enumerate(entries):
        if len(entry["tokens"]) < 3:
            continue
        for key in _keys(entry):
            index.setdefault(key, []).append(pos)
    # Exact repeats bypass the posting cap: only the next occurrence
    # is ever needed, so this index stays O(1) per phrase.
    exact: dict[str, list[int]] = {}
    for pos, entry in enumerate(entries):
        if len(entry["tokens"]) >= 3 and entry["norm"]:
            exact.setdefault(entry["norm"], []).append(pos)
    truncated = False
    for key in [k for k, posting in index.items()
                if len(posting) > max_posting]:
        del index[key]
        truncated = True
    candidate_pairs = 0
    full_comparisons = 0
    for i, earlier in enumerate(entries):
        if i in removed_indexes or len(earlier["tokens"]) < 3:
            continue
        candidates: set[int] = set()
        for key in _keys(earlier):
            posting = index.get(key, [])
            start_at = bisect.bisect_right(posting, i)
            # Candidate generation itself counts against the budget:
            # scanning whole postings per phrase was quadratic work
            # the pair counter never saw.
            room = max_candidate_pairs - candidate_pairs
            if len(posting) - start_at > room:
                truncated = True
                candidates.update(posting[start_at:start_at + max(room, 0)])
                candidate_pairs = max_candidate_pairs
            else:
                candidates.update(posting[start_at:])
                candidate_pairs += len(posting) - start_at
        exact_posting = exact.get(earlier["norm"], [])
        exact_at = bisect.bisect_right(exact_posting, i)
        if exact_at < len(exact_posting):
            candidates.add(exact_posting[exact_at])
        # Chronological candidate order keeps "keeping the later
        # take" semantics identical to the old forward scan.
        for j in sorted(candidates):
            later = entries[j]
            if later["start"] - earlier["end"] > window_seconds:
                continue
            if candidate_pairs > max_candidate_pairs:
                truncated = True
                break
            if later["norm"] == earlier["norm"]:
                ratio = 1.0
            else:
                len_a, len_b = len(earlier["norm"]), len(later["norm"])
                if 2 * min(len_a, len_b) / (len_a + len_b) < prefix_bar:
                    continue
                shared = sum((earlier["chars"] & later["chars"]).values())
                if 2 * shared / (len_a + len_b) < prefix_bar:
                    continue
                if full_comparisons >= max_full_comparisons:
                    truncated = True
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
    # Chain rewrite: with three identical takes, removal 0 said
    # "kept 1" while removal 1 also removed 1 -- the report must
    # name the final survivor, not an intermediate removed take.
    _removed = {r["remove_index"] for r in removals}
    _kept_of = {r["remove_index"]: r["kept_index"] for r in removals}
    _text_of = {e["index"]: e["text"] for e in entries}
    for _removal in removals:
        _kept = _removal["kept_index"]
        _seen = set()
        while _kept in _removed and _kept in _kept_of \
                and _kept not in _seen:
            _seen.add(_kept)
            _kept = _kept_of[_kept]
        if _kept != _removal["kept_index"]:
            _removal["kept_index"] = _kept
            if _kept in _text_of:
                _removal["kept_text"] = _text_of[_kept]
    return {
        "version": 1, "threshold": threshold,
        "phrases": len(entries), "retakes_found": len(removals),
        "search_truncated": truncated,
        "removals": removals,
        "removed_seconds": round(_union_seconds(removals), 3),
        "note": "Review before cutting: intentional repetition (rhetoric, "
                "chorus, emphasis) looks identical to a retake."
                + (" Search was truncated by the comparison budget / "
                   "common-token posting cap: some retakes may be "
                   "missing (search_truncated)." if truncated else ""),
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
               for v in (start, end)) or not (_finite(start)
               and _finite(end)) or not 0 <= start < end:
            raise ValueError(f"invalid retake removal range: {entry!r}")
        removals.append((float(start), float(end)))
    # Merge removals ONCE and sweep segments/removals together:
    # subtracting every removal from every segment piece-by-piece is
    # quadratic (20k removals x 100k segments hangs for minutes).
    removals.sort()
    merged: list[tuple[float, float]] = []
    for cut_start, cut_end in removals:
        if merged and cut_start <= merged[-1][1]:
            if cut_end > merged[-1][1]:
                merged[-1] = (merged[-1][0], cut_end)
        else:
            merged.append((cut_start, cut_end))
    # Only removals that actually intersect a segment count as applied;
    # counted in the same linear pass (both lists are chronological).
    # Count ORIGINAL removals intersecting a segment: overlapping
    # removals merge into one cut, but both were applied — counting
    # merged cuts reported the second as "ignored".
    effective = 0
    seg_index = 0
    for cut_start, cut_end in removals:
        while seg_index < len(validated) \
                and validated[seg_index].end <= cut_start:
            seg_index += 1
        if seg_index < len(validated) \
                and validated[seg_index].start < cut_end:
            effective += 1
    kept: list[dict[str, Any]] = []
    max_pieces = 100_000  # same cap segments_from_edl enforces
    cut_index = 0
    for segment in validated:
        while cut_index < len(merged) and merged[cut_index][1] <= segment.start:
            cut_index += 1
        cursor = segment.start
        probe = cut_index
        touched = probe < len(merged) and merged[probe][0] < segment.end
        while probe < len(merged) and merged[probe][0] < segment.end:
            cut_start, cut_end = merged[probe]
            if cut_start > cursor:
                piece = (cursor, min(cut_start, segment.end))
                if piece[1] - piece[0] >= 0.12:
                    if len(kept) >= max_pieces:
                        raise ValueError(
                            "retake removals would fragment the edit into "
                            f"more than {max_pieces} pieces (cap {max_pieces})")
                    kept.append({"start": round(piece[0], 3),
                                 "end": round(piece[1], 3),
                                 "duration": round(piece[1] - piece[0], 3),
                                 "zoom": segment.zoom})
            cursor = max(cursor, cut_end)
            if cursor >= segment.end:
                break
            probe += 1
        # The 0.12s floor only drops fragments a cut created; an
        # intact segment shorter than that is footage, not residue.
        if segment.end - cursor >= 0.12 or not touched:
            if len(kept) >= max_pieces:
                raise ValueError(
                    "retake removals would fragment the edit into "
                    f"more than {max_pieces} pieces (cap {max_pieces})")
            kept.append({"start": round(cursor, 3),
                         "end": round(segment.end, 3),
                         "duration": round(segment.end - cursor, 3),
                         "zoom": segment.zoom})
    if not kept:
        raise ValueError(
            "retake removals would delete the whole edit; refusing to "
            "produce an empty EDL (review the removals/threshold)")
    for i, segment in enumerate(kept):
        segment["index"] = i
    edited = sum(s["duration"] for s in kept)
    # removed_duration = actual intersection of merged cuts with
    # the validated segments (source-edited also counted footage
    # that was never in any segment).
    _removed = 0.0
    _ci = 0
    for _seg in validated:
        while _ci < len(merged) and merged[_ci][1] <= _seg.start:
            _ci += 1
        _probe = _ci
        while _probe < len(merged) and merged[_probe][0] < _seg.end:
            _removed += (min(merged[_probe][1], _seg.end)
                         - max(merged[_probe][0], _seg.start))
            _probe += 1
    # Extras beyond the known EDL keys are preserved only when they
    # are plain finite JSON; a forged NaN/blob extra broke export
    # later instead of failing here by name.
    _known = {"segments", "source", "source_duration",
              "edited_duration", "removed_duration",
              "retakes_applied", "retakes_ignored", "title"}
    def _json_finite(value, depth=0):
        if depth > 8:
            return False
        if value is None or isinstance(value, bool):
            return True
        if isinstance(value, str):
            if len(value) > 100_000:
                return False
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                return False
            return True
        if isinstance(value, (int, float)):
            return _finite(value)
        if isinstance(value, list):
            return len(value) <= 100_000 and all(
                _json_finite(v, depth + 1) for v in value)
        if isinstance(value, dict):
            return len(value) <= 10_000 and all(
                isinstance(k, str) and len(k) <= 200
                and _json_finite(k, depth + 1)
                and _json_finite(v, depth + 1)
                for k, v in value.items())
        return False
    # Known fields keep their types: title={"x":1} or source=123
    # used to ride through and break later unnamed.
    for _field in ("title", "source"):
        if _field in edl and not isinstance(edl[_field], str):
            raise ValueError(
                f"EDL {_field} must be a string: {edl[_field]!r}")
    for _key, _value in edl.items():
        if _key not in {"segments", "source_duration"} \
                and not _json_finite(_value):
            raise ValueError(
                f"EDL extra field {_key!r} is not plain finite JSON; "
                "remove it before applying retakes")
    # A present-but-forged source_duration ("x", NaN, bool, <= 0)
    # must be refused naming the field: silently substituting
    # `edited` for the arithmetic still preserved the forged value
    # verbatim in the returned EDL via **edl.
    if "source_duration" in edl:
        source_duration = edl["source_duration"]
        if isinstance(source_duration, bool) \
                or not isinstance(source_duration, (int, float)) \
                or not _finite(source_duration) \
                or not 0 < source_duration <= 7 * 24 * 3600:
            raise ValueError(
                f"EDL source_duration must be a finite number > 0: "
                f"{source_duration!r}")
        source_duration = float(source_duration)
        _max_end = max((s.end for s in validated), default=0.0)
        if source_duration < _max_end:
            raise ValueError(
                f"EDL source_duration {source_duration}s is "
                f"shorter than the last segment end {_max_end}s")
    else:
        # Absent: at least the last segment end, never just the
        # kept duration (segments 10-15 fabricated source=3s).
        source_duration = max(
            edited, max((s.end for s in validated), default=0.0))
    return {
        **edl, "segments": kept,
        "source_duration": round(source_duration, 3),
        "edited_duration": round(edited, 3),
        "removed_duration": round(_removed, 3),
        "retakes_applied": effective,
        "retakes_ignored": len(removals) - effective,
    }
