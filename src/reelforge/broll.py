"""B-roll planning: asset catalog, semantic matching and FFmpeg overlays.

The plan is JSON first (reviewable, license-aware), render second. Assets can
be local files today; stock/AI providers only need to drop files plus a
sidecar ``<file>.json`` with title/tags/license/source into the catalog.
"""

from __future__ import annotations

import errno
import heapq
import json
import math
import os
import re
import shutil
import stat
import sys
import unicodedata
import warnings
from pathlib import Path
from typing import Any, Iterable

from .core import (PRESETS, Word, _collect_words, _short_repr,
                   group_words)

MEDIA_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".png", ".jpg", ".jpeg", ".webp"}
MAX_CATALOG_ASSETS = 100_000
MAX_SCAN_VISITED = 250_000
# Per-asset token bounds: scan_catalog emits title+tags+stem tokens
# (tags capped at 1000 sidecar strings), so a forged catalog entry
# with millions of tokens is not one this tool produced — and each
# token becomes an inverted-index posting in plan_broll.
MAX_TOKENS_PER_ASSET = 8192
MAX_TOKEN_CHARS = 256
# Posting cap per token in plan_broll's inverted index: a token in
# every asset (100k postings) would make each phrase scan the whole
# catalog again. Pruning keeps multi-token matches first (an asset
# sharing 2+ wanted tokens outranks every single-token match, so a
# late-path best match must survive), then path order; any pruning
# of a wanted token flags search_truncated with a warning, because
# the survivors are not guaranteed to hold the true top-3.
MAX_POSTING = 4096
MAX_BROLL_SLOTS = 128
# Planning is pure JSON (no argv): a long transcript legitimately
# plans hundreds of slots. Only the RENDER repeats every slot in
# the FFmpeg argv, so only rendering is bound by the 128 ceiling.
MAX_PLAN_SLOTS = 512
MAX_TOTAL_TOKENS = 8_000_000
# Quoted w='...' (like ffmpeg_tools._SAR_SCALE): the comma inside
# max() would otherwise split the filtergraph. sar is 0 when
# unknown, so guard it to square pixels instead of scale=w=0.
SAR_NORMALIZE = ("scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)'"
                 ":h=ih,setsar=1")
STOPWORDS = {
    "a", "o", "e", "de", "do", "da", "em", "no", "na", "que", "para", "com",
    "um", "uma", "você", "voce", "se", "por", "ao", "os", "as", "the", "and",
    "to", "of", "in", "is", "you", "for", "on", "with",
}



def _safe(path):
    from .core import validate_local_path
    text = validate_local_path(path)
    return "./" + text if text.startswith("-") else text


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False


def _is_reparse_point(path: str | Path, entry: Any = None) -> bool:
    """Windows junction/reparse point (is_symlink() misses junctions).

    A junctioned subfolder inside the catalog root otherwise walks
    straight out of the root: entry.is_symlink() is False for a
    junction and is_dir(follow_symlinks=False) still descends.
    """
    is_junction = getattr(Path(path), "is_junction", None)
    if callable(is_junction):
        try:
            if is_junction():
                return True
        except OSError:
            pass
    try:
        info = (entry.stat(follow_symlinks=False) if entry is not None
                else os.lstat(path))
    except OSError:
        return False
    # FILE_ATTRIBUTE_REPARSE_POINT; absent on POSIX.
    return bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _truncate_sidecar_error(text: str) -> str:
    """Cap sidecar_error at the 8192 the catalog validator enforces:
    scan must never emit a catalog plan/match then refuse."""
    if len(text) <= 8192:
        return text
    return text[:8189] + "..."


def _check_catalog(catalog: Any) -> Any:
    """Type guard naming the field: catalog=None used to leak a bare
    ``'NoneType' object is not iterable`` from the matching loop."""
    if catalog is None or isinstance(catalog, (str, bytes, dict)) \
            or not hasattr(catalog, "__iter__"):
        raise TypeError(
            "catalog must be a list/iterable of catalog asset "
            f"objects, got {type(catalog).__name__}: "
            f"{_short_repr(catalog)}")
    return catalog


def _validate_catalog_asset(asset: Any) -> Any:
    """Forged catalog entries fail naming the field, never KeyError
    (plan read matches[0]["license"]) or TypeError (sorting a
    non-string path against strings). scan_catalog always emits
    non-empty string path/license; anything else is not a catalog
    this tool produced."""
    if not isinstance(asset, dict):
        raise ValueError(
            f"b-roll catalog entry must be an object with 'path' and "
            f"'license' fields: {_short_repr(asset)}; regenerate it with "
            "`reelforge broll scan`")
    for field, cap in (("path", 4096), ("license", 2000)):
        value = asset.get(field)
        if isinstance(value, str) and len(value) > cap:
            # scan caps sidecar license at 2000; a forged catalog
            # copied a 1 MiB license into every match/plan.
            raise ValueError(
                f"b-roll catalog entry field '{field}' too long "
                f"({len(value)} chars, cap {cap}); regenerate it "
                "with `reelforge broll scan`")
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"b-roll catalog entry field '{field}' must be a "
                f"non-empty string: {_short_repr(asset)}; regenerate it with "
                "`reelforge broll scan`")
    # A forged catalog must not plan a slot "with asset" that the
    # render then refuses (URL, non-media suffix, image-sequence
    # pattern, control chars): same local-path + media-suffix rule
    # scan_catalog enforces, plus kind/suffix coherence.
    from .core import validate_local_path
    try:
        validate_local_path(asset["path"], label="b-roll catalog path")
    except ValueError as error:
        raise ValueError(
            f"{error}; regenerate it with `reelforge broll scan`"
        ) from error
    _suffix = Path(asset["path"]).suffix.lower()
    if _suffix not in MEDIA_SUFFIXES:
        raise ValueError(
            f"b-roll catalog entry path must be a media file "
            f"({sorted(MEDIA_SUFFIXES)}): "
            f"{_short_repr(asset['path'])}; regenerate it with "
            "`reelforge broll scan`")
    _kind = asset.get("kind")
    if _kind in ("image", "video"):
        _image = _suffix in (".png", ".jpg", ".jpeg", ".webp")
        if (_kind == "image") != _image:
            raise ValueError(
                f"b-roll catalog entry kind {_short_repr(_kind)} does not match "
                f"its path suffix {_short_repr(_suffix)}: "
                f"{_short_repr(asset['path'])}; regenerate it with "
                "`reelforge broll scan`")
    # Every whitelisted field match_assets copies verbatim gets the
    # same type/cap scan_catalog emits (kind/title/tags/source/
    # credit/sidecar_error were forged-blob carriers).
    if "kind" in asset and asset["kind"] not in ("image", "video"):
        raise ValueError(
            f"b-roll catalog entry field 'kind' must be 'image' or "
            f"'video': {asset['kind']!r}; regenerate it with "
            "`reelforge broll scan`")
    for field, cap in (("title", 2000), ("source", 2000),
                       ("credit", 2000), ("sidecar_error", 8192)):
        if field in asset and (not isinstance(asset[field], str)
                               or len(asset[field]) > cap):
            raise ValueError(
                f"b-roll catalog entry field '{field}' must be a "
                f"string up to {cap} chars; regenerate it with "
                "`reelforge broll scan`")
    if "tags" in asset:
        tags = asset["tags"]
        if isinstance(tags, str) or not isinstance(tags, (list, tuple)) \
                or len(tags) > 1000 or not all(
                    isinstance(t, str) and len(t) <= 200 for t in tags):
            raise ValueError(
                "b-roll catalog entry field 'tags' must be a list of "
                "up to 1000 strings of up to 200 chars; regenerate "
                "it with `reelforge broll scan`")
    tokens = asset.get("tokens", [])
    if isinstance(tokens, str) \
            or not isinstance(tokens, (list, tuple, set)):
        raise ValueError(
            f"b-roll catalog entry field 'tokens' must be a list: "
            f"{_short_repr(asset)}; regenerate it with `reelforge broll scan`")
    if len(tokens) > MAX_TOKENS_PER_ASSET:
        raise ValueError(
            f"b-roll catalog entry has too many tokens: "
            f"{len(tokens)} (cap {MAX_TOKENS_PER_ASSET}); regenerate "
            "it with `reelforge broll scan`")
    for token in tokens:
        if not isinstance(token, str) or len(token) > MAX_TOKEN_CHARS:
            raise ValueError(
                f"b-roll catalog entry token must be a string up to "
                f"{MAX_TOKEN_CHARS} chars: {token!r}; regenerate it "
                "with `reelforge broll scan`")
    return tokens


def _tokens(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    # Unicode alnum tokens: [a-z0-9] erased CJK catalogs entirely
    # and len>2 erased "IA"; both scan and match use this, so an
    # identical Chinese filename never matched its own phrase.
    return {t for t in re.findall(r"[^\W_]+", folded)
            if len(t) >= 2 and t not in STOPWORDS}


def scan_catalog(folder: str | Path) -> list[dict[str, Any]]:
    """Catalog every media file under ``folder`` with sidecar metadata."""
    from .core import validate_local_path
    validate_local_path(folder, label="b-roll folder")
    root = Path(folder)
    # Root link refused BEFORE exists()/resolve(): a junctioned
    # assets/broll to UNC touches SMB and catalogs a remote share
    # into the agent context. Point --folder at the real folder.
    from .core import symlinked_components as _linked_root
    if _linked_root(root):
        raise ValueError(
            f"b-roll folder is a symlink/junction, not followed: "
            f"{root}; pass the real folder")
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
    # Containment anchor: every descended folder / cataloged asset
    # must resolve inside the root the user pointed at (the root
    # itself is refused above if linked).
    root_resolved = root.resolve()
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
                    if entry.is_symlink() \
                            or _is_reparse_point(entry.path, entry):
                        # Symlink AND Windows junction/reparse point:
                        # either one escapes the catalog root.
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if not Path(entry.path).resolve().is_relative_to(
                                root_resolved):
                            continue
                        pending.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False) \
                            and Path(entry.name).suffix.lower() \
                            in MEDIA_SUFFIXES:
                        # Never catalog an asset the render refuses:
                        # an image-sequence name (frame%03d.mp4) or a
                        # control character in the file name fails
                        # validate_local_path at render time, so the
                        # catalog promised a slot that cannot render.
                        if not Path(entry.path).resolve().is_relative_to(
                                root_resolved):
                            continue
                        try:
                            validate_local_path(
                                entry.path, label="b-roll asset")
                        except ValueError as error:
                            print(f"WARNING: b-roll asset skipped "
                                  f"(render would refuse it): "
                                  f"{entry.path!r} ({error})",
                                  file=sys.stderr)
                            continue
                        if len(media_paths) >= MAX_CATALOG_ASSETS:
                            raise ValueError(
                                "b-roll catalog too large "
                                f"(cap {MAX_CATALOG_ASSETS} assets)")
                        media_paths.append(Path(entry.path))
        except OSError as error:
            if folder == root:
                raise
            # Never silently incomplete: name the skipped subfolder.
            print(f"WARNING: b-roll subfolder skipped (unreadable): "
                  f"{folder} ({error}); catalog is incomplete",
                  file=sys.stderr)
            continue
    for path in sorted(media_paths):
        meta: dict[str, Any] = {}
        sidecar = path.with_suffix(path.suffix + ".json")
        if os.path.lexists(sidecar):
            try:
                # Regular file only, never a link/fifo/device, and a
                # bounded read (stat-then-read races a growing file).
                # O_NONBLOCK + fstat on the fd: a swap to symlink/FIFO
                # between lstat and open must not block or escape.
                if os.path.islink(sidecar) \
                        or _is_reparse_point(sidecar):
                    raise ValueError(
                        "symlink not accepted; pass the real file "
                        f"(not the link): {sidecar}")
                flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) \
                    | getattr(os, "O_NOFOLLOW", 0)
                fd = os.open(sidecar, flags)
                try:
                    if not stat.S_ISREG(os.fstat(fd).st_mode):
                        raise ValueError("sidecar is not a regular file")
                    with os.fdopen(fd, "rb") as handle:
                        fd = -1
                        raw_sidecar = handle.read(1024 * 1024 + 1)
                finally:
                    if fd >= 0:
                        os.close(fd)
                if len(raw_sidecar) > 1024 * 1024:
                    raise ValueError("sidecar too large (>1 MiB)")
                meta = json.loads(raw_sidecar.decode(
                    "utf-16" if raw_sidecar[:2] in (b"\xff\xfe", b"\xfe\xff")
                    else "utf-8-sig"))
                if not isinstance(meta, dict):
                    raise ValueError("sidecar is not a JSON object")
                # Explicit depth cap, iterative: Python 3.14 on
                # Ubuntu parses 20000-deep JSON without
                # RecursionError (Windows raises), so relying on
                # the parser made forged nesting platform-dependent.
                _stack = [(meta, 0)]
                while _stack:
                    _node, _depth = _stack.pop()
                    if _depth > 64:
                        raise ValueError(
                            "sidecar JSON nested too deep (cap 64)")
                    if isinstance(_node, dict):
                        _stack.extend((v, _depth + 1)
                                      for v in _node.values())
                    elif isinstance(_node, list):
                        _stack.extend((v, _depth + 1) for v in _node)
                json.dumps(meta).encode("utf-8")  # surrogates -> error
                if not isinstance(meta.get("tags", []), list) \
                        or len(meta.get("tags", [])) > 1000 \
                        or not all(isinstance(t, str)
                                   for t in meta.get("tags", [])):
                    raise ValueError("sidecar tags must be a list of strings")
                if any(len(t) > 200 for t in meta.get("tags", [])):
                    # Per-tag cap like title/license: one 1 MiB tag
                    # otherwise rides verbatim into the catalog JSON.
                    raise ValueError(
                        "sidecar tag too long (cap 200 chars per tag)")
                for field in ("title", "license", "source", "credit"):
                    if field in meta and not isinstance(meta[field], str):
                        raise ValueError(
                            f"sidecar {field} must be a string")
                    if field in meta and len(meta[field]) > 2000:
                        raise ValueError(
                            f"sidecar {field} too long (cap 2000 chars)")
            except (ValueError, OSError, RecursionError,
                    UnicodeDecodeError) as error:
                # Same clear symlink wording as tracking/voice; the
                # scan stays non-fatal per-asset (sidecar_error), but
                # never a bare ELOOP / silent metadata loss.
                if isinstance(error, OSError) \
                        and error.errno == errno.ELOOP:
                    meta = {"sidecar_error": _truncate_sidecar_error(
                            "symlink not accepted; pass the real file "
                            f"(not the link): {sidecar}")}
                else:
                    # Keep the reason (bad JSON vs too large vs wrong
                    # type): the path alone is not actionable. Capped
                    # at 8192 like the catalog validator: a deep path
                    # plus a long parser error otherwise emitted a
                    # catalog plan/match refuse as forged.
                    meta = {"sidecar_error": _truncate_sidecar_error(
                        f"{sidecar}: {error}")}
        from .core import strip_c0 as _strip_c0
        for _f in ("title", "license", "source", "credit"):
            if isinstance(meta.get(_f), str):
                meta[_f] = _strip_c0(meta[_f])
        if isinstance(meta.get("tags"), list):
            meta["tags"] = [_strip_c0(t) if isinstance(t, str) else t
                            for t in meta["tags"]]
        raw_title = meta.get("title")
        title = (raw_title.strip() if isinstance(raw_title, str)
                 and raw_title.strip()
                 else path.stem.replace("-", " ").replace("_", " "))
        tags = [str(t) for t in meta.get("tags", [])]
        assets.append({
            "path": str(path),
            "kind": "image" if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else "video",
            "title": title,
            "tags": tags,
            # Blank sidecar strings fall back to the defaults: an
            # emitted license "" would break the scan->plan round-trip
            # (_validate_catalog_asset requires non-empty) with a
            # "regenerate" hint that reproduces the same error.
            "license": (meta.get("license") or "").strip()
                       or "unknown — verify before publishing",
            "source": (meta.get("source") or "").strip() or "local",
            "credit": (meta.get("credit") or "").strip(),
            # Round-trip invariant: scan must never emit a catalog that
            # plan/match then refuse (token count/length caps).
            "tokens": sorted(t for t in _tokens(
                title + " " + " ".join(tags) + " " + path.stem)
                if len(t) <= MAX_TOKEN_CHARS)[:MAX_TOKENS_PER_ASSET],
            **({"sidecar_error":
                _truncate_sidecar_error(meta["sidecar_error"])}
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
    if len(text) > 100_000:
        raise ValueError(
            f"match text too long: {len(text)} chars (cap 100000)")
    _check_catalog(catalog)
    wanted = _tokens(text)
    scored = []
    # Same catalog cap as plan_broll, counted while iterating so a
    # generator catalog cannot stream forever either.
    count = 0
    total_tokens = 0
    for asset in catalog:
        count += 1
        if count > MAX_CATALOG_ASSETS:
            raise ValueError(
                f"b-roll catalog too large: >{MAX_CATALOG_ASSETS} "
                f"(cap {MAX_CATALOG_ASSETS})")
        tokens = _validate_catalog_asset(asset)
        total_tokens += len(tokens)
        if total_tokens > MAX_TOTAL_TOKENS:
            raise ValueError(
                f"b-roll catalog token total exceeds "
                f"{MAX_TOTAL_TOKENS}; trim the catalog")
        if not limit:
            continue
        overlap = {t for t in tokens if t in wanted}
        if overlap:
            # Whitelist: forged extra fields (giant blobs) must not
            # ride verbatim into matches/plans; scan emits exactly
            # these keys (+ optional sidecar_error).
            _row = {key: asset[key] for key in
                    ("path", "kind", "title", "tags", "license",
                     "source", "credit", "tokens", "sidecar_error")
                    if key in asset}
            # API callers may pass set/tuple; result must stay JSON.
            if "tokens" in _row:
                _row["tokens"] = sorted(str(t) for t in _row["tokens"])
            if "tags" in _row:
                _row["tags"] = [str(t) for t in _row["tags"]]
            scored.append({**_row,
                "score": len(overlap), "matched": sorted(overlap)})
            if len(scored) > max(limit * 4, 1024):
                # Top-k pruning: never materialize a scored copy of
                # the whole catalog just to keep `limit` rows.
                scored.sort(key=lambda a: (-a["score"], a["path"]))
                del scored[limit:]
    scored.sort(key=lambda a: (-a["score"], a["path"]))
    return scored[:limit]


def plan_broll(words: list[Word], catalog: list[dict[str, Any]], *,
               every_seconds: float = 7.0, slot_duration: float = 2.6,
               mode: str = "pip") -> dict[str, Any]:
    """Propose B-roll slots on phrase boundaries, matched to the catalog.

    Slots never cover the hook (first 3s of the transcript, which may
    start at an offset) and keep gaps so the speaker's face remains
    the anchor of the edit.
    """
    if not isinstance(mode, str) or mode not in {"pip", "fullscreen", "split"}:
        raise ValueError("mode must be pip, fullscreen or split")
    if isinstance(every_seconds, bool) \
            or not isinstance(every_seconds, (int, float)) \
            or not _finite(every_seconds) or not 0 < every_seconds <= 3600:
        raise ValueError("every_seconds must be finite and within (0, 3600]")
    if isinstance(slot_duration, bool) \
            or not isinstance(slot_duration, (int, float)) \
            or not _finite(slot_duration) \
            or not 0.4 <= slot_duration <= 3600:
        # Below 0.4s every slot is skipped as a flash and the plan
        # came back empty with no warning: refuse up front.
        raise ValueError(
            "slot_duration must be finite and within [0.4, 3600]")
    _check_catalog(catalog)
    words = _collect_words(words)
    if isinstance(catalog, list) and len(catalog) > MAX_CATALOG_ASSETS:
        raise ValueError(
            f"b-roll catalog too large: {len(catalog)} "
            f"(cap {MAX_CATALOG_ASSETS})")
    # Materialize: the index below re-reads catalog[pos], so a
    # generator catalog died with a cryptic TypeError mid-plan.
    # Cap while collecting so it cannot stream forever either.
    collected_catalog: list[dict[str, Any]] = []
    for asset in catalog:
        collected_catalog.append(asset)
        if len(collected_catalog) > MAX_CATALOG_ASSETS:
            raise ValueError(
                f"b-roll catalog too large: >{MAX_CATALOG_ASSETS} "
                f"(cap {MAX_CATALOG_ASSETS})")
    catalog = collected_catalog
    phrases = group_words(words, max_words=9, max_chars=64, max_duration=4.5)
    if len(phrases) > 10_000:
        raise ValueError(f"too many b-roll phrases: {len(phrases)} (cap 10000)")
    # Inverted index token -> catalog positions, built once: matching
    # each phrase against the whole catalog is phrases x catalog
    # (10k x 100k at the caps = hours).
    wanted_union: set[str] = set()
    for phrase in phrases:
        wanted_union |= _tokens(" ".join(w.text for w in phrase))
    index: dict[str, list[int]] = {}
    # Wanted-token overlap per asset: pruning priority (see
    # MAX_POSTING). An asset matching several wanted tokens is a
    # candidate best match for some phrase and must not be pruned
    # behind thousands of single-token matches.
    overlap_counts: list[int] = []
    total_tokens = 0
    for pos, asset in enumerate(catalog):
        if pos >= MAX_CATALOG_ASSETS:
            raise ValueError(
                f"b-roll catalog too large: >{MAX_CATALOG_ASSETS} "
                f"(cap {MAX_CATALOG_ASSETS})")
        tokens = _validate_catalog_asset(asset)
        total_tokens += len(tokens)
        if total_tokens > MAX_TOTAL_TOKENS:
            raise ValueError(
                f"b-roll catalog token total exceeds "
                f"{MAX_TOTAL_TOKENS}; trim the catalog")
        unique_tokens = set(tokens)
        overlap_counts.append(len(unique_tokens & wanted_union))
        for token in unique_tokens:
            index.setdefault(token, []).append(pos)
    # Posting cap with top-k pruning (see MAX_POSTING): only wanted
    # tokens are ever scanned, so only their pruning can truncate
    # the search. Keep multi-token matches first, then path order.
    pruned_tokens = 0
    for token, posting in index.items():
        if token in wanted_union and len(posting) > MAX_POSTING:
            posting.sort(key=lambda pos: (-overlap_counts[pos],
                                          catalog[pos]["path"]))
            del posting[MAX_POSTING:]
            pruned_tokens += 1
    slots: list[dict[str, Any]] = []
    match_cache: dict[frozenset, list[dict[str, Any]]] = {}
    scan_budget = 2_000_000  # total posting visits across all phrases
    search_truncated = pruned_tokens > 0
    # Hook protection is relative to the transcript start: an
    # offset transcript (first phrase at t=100) still has its hook
    # in its first 3s, not at absolute t<3.
    next_allowed = (phrases[0][0].start + 3.0) if phrases else 3.0
    for phrase in phrases:
        start, end = phrase[0].start, phrase[-1].end
        if start < next_allowed:
            continue
        text = " ".join(w.text for w in phrase)
        wanted = _tokens(text)
        cache_key = frozenset(wanted)
        if cache_key in match_cache:
            matches = match_cache[cache_key]
        else:
            overlap: dict[int, set[str]] = {}
            for token in wanted:
                posting = index.get(token, ())
                if len(posting) > scan_budget:
                    # Exhausted budget must fail loudly: slicing
                    # silently reported needs_asset for slots that
                    # do have matching assets.
                    raise ValueError(
                        "b-roll search budget exhausted; narrow the "
                        "catalog or raise --every so fewer phrases "
                        "are matched")
                scan_budget -= len(posting)
                for pos in posting:  # only assets sharing a token
                    overlap.setdefault(pos, set()).add(token)
            # nsmallest top-3, never a full sort of every overlapping
            # asset (a common token overlaps thousands) per phrase.
            best = heapq.nsmallest(
                3, overlap.items(),
                key=lambda item: (-len(item[1]), catalog[item[0]]["path"]))
            matches = [{**catalog[pos], "score": len(toks),
                        "matched": sorted(toks)} for pos, toks in best]
            match_cache[cache_key] = matches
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
        if len(slots) > MAX_PLAN_SLOTS:
            raise ValueError(
                f"b-roll plan would exceed {MAX_PLAN_SLOTS} slots "
                f"(cap {MAX_PLAN_SLOTS}); raise --every or shorten "
                "the transcript")
        # Never schedule the next slot inside this one: the render
        # rejects overlapping slots, so the plan must not emit them.
        next_allowed = max(start + every_seconds, slot_end)
    warnings = []
    if search_truncated:
        warnings.append(
            f"b-roll search truncated: {pruned_tokens} wanted token "
            f"posting(s) pruned to {MAX_POSTING} assets each "
            "(multi-token matches kept first); the best match may "
            "be missing — narrow the catalog for an exact search")
    if len(slots) > MAX_BROLL_SLOTS:
        warnings.append(
            f"{len(slots)} slots planned, but one render holds at "
            f"most {MAX_BROLL_SLOTS} (Windows command-line limit); "
            "split the render into parts or raise --every")
    return {
        "version": 1,
        "mode": mode,
        "slots": slots,
        "warnings": warnings,
        "unmatched": sum(1 for s in slots if s["needs_asset"]),
        "search_truncated": search_truncated,
        "license_manifest": [
            {"asset": s["asset"], "license": s["license"]}
            for s in slots if s["asset"]
        ],
    }


def build_broll_command(base: str | Path, plan: dict[str, Any], output: str | Path, *,
                        preset: str = "reels", fps: int = 30,
                        mode: str | None = None,
                        base_duration: float | None = None,
                        has_audio: bool | None = None) -> list[str]:
    """FFmpeg command compositing planned B-roll over an edited base video.

    ``pip`` keeps the speaker full-frame with a rounded-corner-look inset;
    ``fullscreen`` covers the frame during the slot; ``split`` stacks B-roll
    on top and speaker below. Audio always comes from the base.
    """
    if has_audio is not None and not isinstance(has_audio, bool):
        raise ValueError(f"has_audio must be a boolean: {_short_repr(has_audio)}")
    if mode is not None and (not isinstance(mode, str)
                             or mode not in {"pip", "fullscreen", "split"}):
        raise ValueError("mode must be pip, fullscreen or split")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {_short_repr(preset)}; choose from {sorted(PRESETS)}")
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
        raise ValueError(f"fps must be an integer 1-240: {_short_repr(fps)}")
    from .core import require_distinct_output, validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="b-roll output")
    from .ffmpeg_tools import _refuse_symlink_output
    _refuse_symlink_output(output, "b-roll output")
    # -y would truncate the base/asset before FFmpeg reads it.
    require_distinct_output(
        [("b-roll base", base)], output, output_label="b-roll output")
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
            or not _finite(base_duration)
            or not 0.001 <= base_duration <= 7 * 24 * 3600):
        # Sub-ms durations format as atrim=0:0.000 (empty audio);
        # 1ms is the timeline resolution everywhere else too.
        raise ValueError(
            f"b-roll base duration must be finite within "
            f"[0.001, 7d] (at least 1ms): {base_duration!r}")
    # Only slots WITH an asset enter the argv; unmatched slots are
    # skipped below, so they must not count against the cap.
    _with_asset = sum(1 for s in plan.get("slots", [])
                      if isinstance(s, dict) and s.get("asset"))
    if _with_asset > MAX_BROLL_SLOTS:
        raise ValueError(
            f"b-roll plan has too many slots: {_with_asset} "
            f"(cap {MAX_BROLL_SLOTS}: every slot repeats its input "
            "args in the render argv, past the Windows command-line "
            "limit); split the render into parts")
    slots = []
    for raw_slot in plan.get("slots", []):
        if not isinstance(raw_slot, dict):
            raise ValueError(f"b-roll slot is not an object: {raw_slot!r}")
        if not raw_slot.get("asset"):
            continue
        if not isinstance(raw_slot["asset"], str):
            raise ValueError(f"b-roll slot asset must be a path string: {raw_slot!r}")
        if Path(raw_slot["asset"]).suffix.lower() not in MEDIA_SUFFIXES:
            raise ValueError(
                f"b-roll slot asset must be a media file "
                f"({sorted(MEDIA_SUFFIXES)}): {raw_slot['asset']!r}")
        # Normalize string timings ("1.5") to floats once: later
        # arithmetic (end-start) must not die with a bare TypeError.
        try:
            start, end = float(raw_slot["start"]), float(raw_slot["end"])
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"b-roll slot lacks numeric start/end: {raw_slot!r}") from error
        if isinstance(raw_slot["start"], bool) or isinstance(raw_slot["end"], bool) \
                or not (_finite(start) and _finite(end)) \
                or start < 0 or start > 7 * 24 * 3600 \
                or end <= start or end - start > 3600 \
                or round(end - start, 3) <= 0 \
                or round(end, 3) <= round(start, 3):
            raise ValueError(
                "b-roll slot must satisfy 0 <= start <= 7d < end "
                "(finite, <=1h long, at least 1ms at the printed "
                f"millisecond resolution): {raw_slot!r}")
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
        if not isinstance(slot_mode, str) \
                or slot_mode not in {"pip", "fullscreen", "split"}:
            raise ValueError(
                f"unknown b-roll mode {slot_mode!r}; use pip, fullscreen or split")
        slots.append(slot)
    total_slots = len(plan.get("slots", []))
    unmatched = total_slots - len(slots)
    if not slots:
        # False success: compositing nothing and calling it a
        # B-roll render hides a plan/catalog mismatch.
        raise ValueError(
            f"b-roll render has no slot with an asset "
            f"({unmatched} of {total_slots} slots unmatched); "
            "add assets to the catalog/plan or re-run broll plan")
    if unmatched:
        warnings.warn(
            f"{unmatched} of {total_slots} b-roll slots have no "
            "asset and will render without B-roll",
            UserWarning, stacklevel=2)
    require_distinct_output(
        [("b-roll asset", slot["asset"]) for slot in slots],
        output, output_label="b-roll output")
    from .ffmpeg_tools import _refuse_existing_non_regular, safe_tool
    _refuse_existing_non_regular(base, label="b-roll base")
    for _slot in slots:
        _refuse_existing_non_regular(_slot["asset"], label="b-roll asset")
    _refuse_existing_non_regular(output, label="b-roll output")
    ffmpeg = safe_tool("ffmpeg")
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
    base_chain = (f"[0:v]setpts=PTS-STARTPTS,{SAR_NORMALIZE},scale={width}:{height}:force_original_aspect_ratio=increase,"
                  f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p")
    if not slots:
        graph = base_chain + "[vout]"
    else:
        parts: list[str] = [base_chain + "[base]"]
        current = "[base]"
        for i, slot in enumerate(slots, start=1):
            slot_mode = mode or slot.get("mode", plan.get("mode", "pip"))
            main_label = current
            if slot_mode == "fullscreen":
                parts.append(
                    f"[{i}:v]{SAR_NORMALIZE},scale={width}:{height}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB[b{i}]"
                )
                x = y = "0"
            elif slot_mode == "split":
                half = height // 2
                parts.append(
                    f"[{i}:v]{SAR_NORMALIZE},scale={width}:{half}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{half},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB[b{i}]"
                )
                x, y = "0", "0"
                # The speaker must be RESIZED into the lower half
                # during the slot, not left full-frame behind the
                # B-roll (which showed only the bottom crop of the
                # speaker). Split the running composite (slots are
                # non-overlapping, so during this slot it is the
                # base picture whatever modes came before), scale
                # one branch to exactly width x half and overlay it
                # at y=half, time-gated to the slot; outside the
                # slot the full-frame main passes through untouched.
                parts.append(
                    f"{current}split=2[full{i}][src{i}];"
                    f"[src{i}]scale={width}:{half}:"
                    f"force_original_aspect_ratio=increase,"
                    f"crop={width}:{half},setsar=1[bottom{i}];"
                    f"[full{i}][bottom{i}]overlay=x=0:y={half}:"
                    f"enable='gte(t,{slot['start']:.3f})*"
                    f"lt(t,{slot['end']:.3f})':eof_action=pass[comp{i}]"
                )
                main_label = f"[comp{i}]"
            else:  # pip
                pip_w = int(width * 0.42)
                pip_h = int(pip_w * 9 / 16)
                parts.append(
                    f"[{i}:v]{SAR_NORMALIZE},scale={pip_w}:{pip_h}:force_original_aspect_ratio=increase,"
                    f"crop={pip_w}:{pip_h},fps={fps},setsar=1,"
                    f"trim=duration={slot['end'] - slot['start']:.3f},"
                    f"setpts=PTS-STARTPTS+{slot['start']:.3f}/TB,"
                    f"drawbox=x=0:y=0:w=iw:h=ih:color=0xFFD700:t=6[b{i}]"
                )
                x, y = f"W-w-{int(width * 0.05)}", f"{int(height * 0.16)}"
            nxt = f"[v{i}]" if i < len(slots) else "[vout]"
            parts.append(
                f"{main_label}[b{i}]overlay=x={x}:y={y}:"
                f"enable='gte(t,{slot['start']:.3f})*lt(t,{slot['end']:.3f})':"
                f"eof_action=pass{nxt}"
            )
            current = nxt
        graph = ";".join(parts)
    # Audio matched to picture: when the base is known to have
    # audio and its duration, apad+atrim pads a short track to the
    # video duration (and trims an overlong one). Unknown/silent
    # bases keep the optional 0:a? map so they still render.
    audio_map = "0:a?" if has_audio is not False else None
    if has_audio and base_duration is not None:
        graph += (f";[0:a]aresample=48000,apad,"
                  f"atrim=0:{float(base_duration):.3f},"
                  "asetpts=PTS-STARTPTS[aout]")
        audio_map = "[aout]"
    from .core import check_command_length, filter_complex_args
    # Validate the output BEFORE registering a filter script, and
    # unregister it if the length check refuses the command: a
    # refused build must not leak registry entries/graphs.
    safe_output = _safe(output)
    command += [*filter_complex_args(graph), "-map", "[vout]"]
    if audio_map is None:
        command += ["-an"]
    else:
        command += ["-map", audio_map, "-c:a", "aac", "-b:a", "192k"]
        # Unknown base duration: NO -shortest substitute — it
        # truncated the picture whenever the audio track ended
        # first. The video runs its full length; apad/atrim only
        # apply above, when the duration is actually known.
    command += [
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-movflags", "+faststart", safe_output,
    ]
    return check_command_length(command, label="b-roll command")
