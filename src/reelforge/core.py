"""Core edit-planning logic for ReelForge.

Everything in this module is deterministic and dependency-free so that an
agent (Claude Code Desktop or Codex Desktop, Windows or Mac) can inspect, diff and
re-run every decision before a single frame is rendered.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import stat
import json
import math
import re
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

PRESETS: dict[str, tuple[int, int]] = {
    "reels": (1080, 1920),
    "tiktok": (1080, 1920),
    "shorts": (1080, 1920),
    "youtube": (1920, 1080),
    "square": (1080, 1080),
    "portrait": (1080, 1350),
}


MAX_TIMELINE_SECONDS = 7 * 24 * 3600  # teto: 7 dias de timeline
MAX_WORDS = 200_000  # teto de coleção: transcrição maior é erro/ataque
MAX_SEGMENTS = 100_000
_PROTOCOL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")
_C0_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f"
                    r"\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
_WINDOWS_RESERVED = (
    {"con", "prn", "aux", "nul"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)


def strip_c0(text: str) -> str:
    """Drop C0/DEL control chars (keep tab/CR/LF for the caller to map).

    A raw control char inside ASS/SRT/motion text can corrupt the event
    line or smuggle terminal escapes into logs; captions never need it.
    """
    return _C0_RE.sub("", str(text))


def validate_local_path(path: str | Path, *, label: str = "path") -> str:
    """Reject network/FFmpeg-protocol inputs (http:, rtsp:, concat:, pipe:).

    ReelForge edits local files; a URL/protocol string reaching FFmpeg is
    an SSRF / local-file-disclosure vector via a crafted plan/EDL JSON.
    A single-letter Windows drive (``C:\\...``) is not a protocol.
    """
    if not isinstance(path, (str, Path)):
        raise ValueError(f"{label} must be a path string: {path!r}")
    text = str(path)
    if not text.strip():
        raise ValueError(f"{label} must not be empty")
    if "\x00" in text:
        raise ValueError(f"{label} must not contain NUL bytes: {text!r}")
    match = _PROTOCOL_RE.match(text)
    if match and len(match.group(1)) > 1:
        raise ValueError(
            f"{label} must be a local file path, not a URL/protocol: {text!r}")
    # UNC, POSIX network path and the mixed-slash variants Windows
    # also treats as UNC.
    if text.startswith(("//", "\\\\", "/\\", "\\/")):
        raise ValueError(
            f"{label} must be a local file path, not a network/UNC path: {text!r}")
    return text


# A local file can still be a playlist/container in disguise: an .m3u8
# (HLS) or ffconcat list named .mp4 makes FFmpeg fetch remote segments
# or read other local files, defeating validate_local_path. Every -i of
# a user file therefore carries a protocol+format whitelist (lavfi and
# the generated voice concat list are internal and exempt).
_LOCAL_FORMATS = ("mov,matroska,webm,avi,mpegts,mpegvideo,asf,mp3,wav,"
                  "flac,ogg,aac,image2,image2pipe,png_pipe,jpeg_pipe,"
                  "webp_pipe,gif,ass,srt")


def local_input_args() -> list[str]:
    """FFmpeg input options restricting a user file to local media."""
    return ["-protocol_whitelist", "file",
            "-format_whitelist", _LOCAL_FORMATS]


def require_regular_file(path: str | Path, *, label: str = "path") -> Path:
    """Existing regular file only: FIFO/device/dir inputs block or lie."""
    text = validate_local_path(path, label=label)
    try:
        info = Path(text).stat()
    except OSError as error:
        raise ValueError(f"{label} not found: {text}") from error
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{label} must be a regular file: {text}")
    return Path(text)


def read_bounded_text(path: str | Path, *, label: str = "file",
                      cap: int = 64 * 1024 * 1024,
                      encoding: str = "utf-8-sig") -> str:
    """Read a regular file with a hard byte cap (stat+read_text races:
    a FIFO blocks forever and a growing file slips past the cap)."""
    target = require_regular_file(path, label=label)
    with target.open("rb") as handle:
        data = handle.read(cap + 1)
    if len(data) > cap:
        raise ValueError(f"{label} too large (>{cap // (1024 * 1024)} MiB): {path}")
    try:
        return data.decode(encoding)
    except UnicodeDecodeError as error:
        raise ValueError(f"{label} is not valid UTF-8: {path} ({error})") from error


def validate_windows_output_path(path: str | Path,
                                 *, label: str = "output") -> str:
    """Reject names Windows cannot create / silently rewrites.

    Reserved device stems (CON.mp4, nul.mov, COM1.mp4) and components
    with a trailing dot/space (``folder./out.mp4``) fail or change
    meaning on Windows; refuse them on every platform so a plan built
    on Mac does not explode when the project opens on Windows.
    """
    text = validate_local_path(path, label=label)
    if re.match(r"^[A-Za-z]:(?![\\/])", text):
        raise ValueError(
            f"{label} {text!r} is drive-relative (C:name), which Windows "
            "resolves against that drive's current directory; use C:\\name")
    for component in re.split(r"[/\\]+", text):
        if component in {"", ".", ".."}:
            continue
        if re.fullmatch(r"[A-Za-z]:", component):
            continue  # Windows drive letter
        bad = sorted(set(component) & set('<>:"|?*'))
        if bad or _C0_RE.search(component) or "\\x00" in component:
            raise ValueError(
                f"{label} component {component!r} contains characters "
                "Windows forbids (<>: \" | ? * or control chars; a colon "
                "also means an NTFS alternate data stream); rename it")
        if len(component.encode("utf-8")) > 255:
            raise ValueError(
                f"{label} component {component!r} exceeds the 255-byte "
                "Windows filename limit; shorten it")
        if component != component.strip() or component.endswith("."):
            raise ValueError(
                f"{label} component {component!r} has a trailing space/dot, "
                "which Windows silently strips; choose another name")
        stem = component.split(".")[0].strip().lower()
        if stem in _WINDOWS_RESERVED:
            raise ValueError(
                f"{label} name {component!r} uses a Windows reserved device "
                f"name ({stem.upper()}); choose another file name")
    return text


# Inline -filter_complex graphs blow the Windows CreateProcess limit
# (32,767 chars) on long EDLs; beyond this size the graph goes to a
# script file. The builder only names the file (dry-run shows the
# path, creates nothing); run_render materializes it before FFmpeg.
FILTER_SCRIPT_THRESHOLD = 24_000
_FILTER_SCRIPTS: dict[str, str] = {}
_MATERIALIZED_SCRIPTS: set[str] = set()


def cleanup_filter_scripts(command: list[str]) -> None:
    """Delete filter-script files materialize_filter_scripts created."""
    for arg in command:
        if str(arg) in _MATERIALIZED_SCRIPTS:
            _MATERIALIZED_SCRIPTS.discard(str(arg))
            try:
                os.unlink(str(arg))
            except OSError:
                pass


def filter_complex_args(graph: str) -> list[str]:
    """``-filter_complex <graph>`` or ``-filter_complex_script <file>``."""
    if not isinstance(graph, str) or not graph:
        raise ValueError(f"filter graph must be a non-empty string: {graph!r}")
    if len(graph) <= FILTER_SCRIPT_THRESHOLD:
        return ["-filter_complex", graph]
    # Random placeholder name: a predictable digest name in the shared
    # tempdir let a pre-planted symlink redirect the write. The real
    # file is created O_EXCL by materialize_filter_scripts.
    if len(_FILTER_SCRIPTS) >= 64:
        _FILTER_SCRIPTS.clear()
    script = str(Path(tempfile.gettempdir())
                 / f"reelforge-filter-{secrets.token_hex(16)}.txt")
    _FILTER_SCRIPTS[script] = graph
    return ["-filter_complex_script", script]


def materialize_filter_scripts(command: list[str]) -> list[str]:
    """Write any registered filter-script files a command references."""
    cmd = [str(arg) for arg in command]
    for index, arg in enumerate(cmd[:-1]):
        if arg != "-filter_complex_script":
            continue
        script = cmd[index + 1]
        graph = _FILTER_SCRIPTS.pop(script, None)
        if graph is not None:
            fd, real = tempfile.mkstemp(prefix="reelforge-filter-",
                                         suffix=".txt")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(graph.encode("utf-8"))
            except BaseException:
                os.unlink(real)
                raise
            _MATERIALIZED_SCRIPTS.add(real)
            cmd[index + 1] = real
        elif not Path(script).is_file():
            raise ValueError(
                f"filter script not found: {script}; rebuild the command "
                "in this process (a copied dry-run line cannot carry a "
                "graph too large for the Windows command line)")
    return cmd


def validate_output_extension(path: str | Path, allowed: set[str],
                              *, label: str = "output") -> str:
    text = validate_windows_output_path(path, label=label)
    suffix = Path(text).suffix.lower()
    if suffix not in allowed:
        raise ValueError(
            f"{label} must end in {'/'.join(sorted(allowed))}: {text!r} "
            "(the container is chosen by extension; a mismatched one "
            "writes the wrong format or fails inside FFmpeg)")
    return text


def _check_canvas(width: int, height: int) -> None:
    for name, value in (("width", width), ("height", height)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not 16 <= value <= 8192:
            raise ValueError(f"{name} must be an integer 16-8192: {value!r}")


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise ValueError(f"word text must be a string: {self!r}")
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in (self.start, self.end)):
            raise ValueError(f"word timings must be numbers (not bool): {self!r}")
        if not (math.isfinite(self.start) and math.isfinite(self.end)):
            raise ValueError(f"word timings must be finite: {self!r}")
        if self.end < self.start:
            raise ValueError(f"word ends before it starts: {self!r}")
        if self.start < 0:
            raise ValueError(f"word starts before zero: {self!r}")
        if self.end > MAX_TIMELINE_SECONDS:
            raise ValueError(f"word timing beyond 7-day cap: {self!r}")


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    zoom: float = 1.0

    def __post_init__(self) -> None:
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in (self.start, self.end, self.zoom)):
            raise ValueError(f"segment values must be numbers (not bool): {self!r}")
        if not all(math.isfinite(v) for v in (self.start, self.end, self.zoom)):
            raise ValueError(f"segment values must be finite: {self!r}")
        if self.start < 0 or self.end <= self.start:
            raise ValueError(f"segment must satisfy 0 <= start < end: {self!r}")
        if self.end > MAX_TIMELINE_SECONDS:
            raise ValueError(f"segment beyond 7-day cap: {self!r}")
        if not 1.0 <= self.zoom <= 4.0:
            raise ValueError(f"segment zoom must be within 1-4: {self!r}")

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


def load_words(path: str | Path) -> list[Word]:
    """Load word timings from common transcript shapes.

    Supported inputs:
    * ``{"words": [{"word"|"text": ..., "start": ..., "end": ...}]}``
    * faster-whisper style ``{"segments": [{"words": [...]}]}``
    * a bare list of word objects
    * segment-level transcripts (``start``/``end``/``text``) as a fallback,
      split evenly across the segment so captioning still works.
    """
    text = read_bounded_text(path, label="transcript")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"invalid JSON in transcript {path}: {error.msg} "
            f"(line {error.lineno}, column {error.colno}); fix the file "
            "and retry") from error
    except RecursionError as error:
        raise ValueError(f"transcript JSON is nested too deeply: {path}") from error
    return words_from_data(data)


def words_from_data(data: Any) -> list[Word]:
    raw: list[dict[str, Any]] = []

    def extend_capped(items: list) -> None:
        # Cumulative cap DURING expansion: checking only after every
        # segment was expanded lets a forged transcript allocate far
        # beyond MAX_WORDS before the error fires.
        if len(raw) + len(items) > MAX_WORDS:
            raise ValueError(
                f"transcript has too many words: >{MAX_WORDS} "
                f"(cap {MAX_WORDS})")
        raw.extend(items)

    if isinstance(data, list):
        extend_capped(data)
    elif isinstance(data, dict):
        if isinstance(data.get("words"), list):
            extend_capped(data["words"])
        elif isinstance(data.get("segments"), list):
            if len(data["segments"]) > MAX_SEGMENTS:
                raise ValueError(
                    f"transcript has too many segments: "
                    f"{len(data['segments'])} (cap {MAX_SEGMENTS})")
            for segment in data["segments"]:
                if not isinstance(segment, dict):
                    continue
                if isinstance(segment.get("words"), list) and segment["words"]:
                    extend_capped(segment["words"])
                elif segment.get("text"):
                    extend_capped(_split_segment(
                        segment, budget=MAX_WORDS - len(raw)))
    words: list[Word] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"transcript word #{index} is not an object: {item!r}")
        raw_text = item.get("word") or item.get("text") or ""
        if not isinstance(raw_text, str):
            raise ValueError(
                f"transcript word #{index} text must be a string: {raw_text!r}")
        text = strip_c0(raw_text).strip()
        if not text:
            continue
        if "start" not in item or "end" not in item:
            raise ValueError(
                f"transcript word #{index} ({text!r}) lacks start/end timings")
        if isinstance(item["start"], bool) or isinstance(item["end"], bool):
            raise ValueError(
                f"transcript word #{index} ({text!r}) has boolean timings")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError(
                f"transcript word #{index} contains unpaired surrogates"
            ) from error
        try:
            start, end = float(item["start"]), float(item["end"])
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"transcript word #{index} ({text!r}) has non-numeric timings"
            ) from error
        words.append(Word(text=text, start=start, end=end))
    words.sort(key=lambda word: (word.start, word.end))
    if not words:
        raise ValueError("no word timings found in transcript")
    return words


def _split_segment(segment: dict[str, Any],
                   budget: int = MAX_WORDS) -> list[dict[str, Any]]:
    if not isinstance(segment.get("text"), str):
        raise ValueError(f"transcript segment text must be a string: {segment!r}")
    cleaned = strip_c0(segment["text"])
    # Count tokens without materializing them: a multi-megabyte segment
    # must hit the cap before split() builds a giant list.
    count = 0
    for _match in re.finditer(r"\S+", cleaned):
        count += 1
        if count > budget:
            raise ValueError(
                f"transcript has too many words: >{MAX_WORDS} "
                f"(cap {MAX_WORDS})")
    tokens = cleaned.split()
    if isinstance(segment.get("start"), bool) or isinstance(segment.get("end"), bool):
        raise ValueError("transcript segment has boolean timings")
    try:
        start, end = float(segment["start"]), float(segment["end"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"transcript segment lacks numeric start/end: {segment!r}") from error
    if not (math.isfinite(start) and math.isfinite(end)):
        raise ValueError(f"transcript segment has non-finite timings: {segment!r}")
    if not tokens or end <= start:
        return []
    step = (end - start) / len(tokens)
    return [
        {"word": token, "start": start + i * step, "end": start + (i + 1) * step}
        for i, token in enumerate(tokens)
    ]


def plan_keep_segments(
    words: Iterable[Word],
    *,
    max_gap: float = 0.45,
    padding: float = 0.08,
    min_segment: float = 0.25,
    duration: float | None = None,
) -> list[Segment]:
    """Keep speech, drop long pauses, never cut inside a word.

    A new segment starts only when the silence between two words exceeds
    ``max_gap``. ``padding`` of breathing room is kept on both sides of
    every cut so speech never sounds clipped.
    """
    ordered = sorted(words, key=lambda word: (word.start, word.end))
    if len(ordered) > MAX_WORDS:
        raise ValueError(f"too many words: {len(ordered)} (cap {MAX_WORDS})")
    if not ordered:
        raise ValueError("cannot plan an edit without words")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           for v in (max_gap, padding, min_segment)):
        raise ValueError("max_gap/padding/min_segment must be numbers, not bool")
    if duration is not None and (isinstance(duration, bool)
                                  or not isinstance(duration, (int, float))):
        raise ValueError("duration must be a number, not bool")
    if not (math.isfinite(max_gap) and math.isfinite(padding)) \
            or not 0 <= max_gap <= 3600 or not 0 <= padding <= 60:
        raise ValueError("max_gap must be 0-3600 and padding 0-60 (finite)")
    if not math.isfinite(min_segment) or not 0 < min_segment <= 60:
        raise ValueError("min_segment must be finite and within (0, 60]")
    if duration is not None and (not math.isfinite(duration)
                                  or not 0 < duration <= MAX_TIMELINE_SECONDS):
        raise ValueError("duration must be finite, > 0 and within 7 days")

    # Overlap-aware: a long word still sounding bridges the gap to the
    # next phrase even when the immediately-previous word already ended.
    groups: list[list[Word]] = [[ordered[0]]]
    group_end = ordered[0].end
    for current in ordered[1:]:
        if current.start - group_end > max_gap:
            groups.append([current])
            group_end = current.end
        else:
            groups[-1].append(current)
            group_end = max(group_end, current.end)

    segments: list[Segment] = []
    for group in groups:
        if duration is not None and group[0].start >= duration:
            continue  # speech after the declared duration: never invent time
        start = max(0.0, group[0].start - padding)
        end = max(w.end for w in group) + padding
        if duration is not None:
            end = min(end, duration)
        if end - start < min_segment:
            end = start + min_segment
            if duration is not None:
                end = min(end, duration)
                start = min(start, max(0.0, end - min_segment))
        if segments and start <= segments[-1].end:
            segments[-1] = Segment(segments[-1].start, max(segments[-1].end, end))
        else:
            segments.append(Segment(round(start, 3), round(end, 3)))
    if not segments:
        raise ValueError("no speech falls inside the declared duration")
    return segments


def build_edl(
    words: list[Word],
    *,
    source: str,
    max_gap: float = 0.45,
    padding: float = 0.08,
    duration: float | None = None,
    punch_in: bool = False,
) -> dict[str, Any]:
    """Build a JSON edit decision list (EDL) an agent can review."""
    if not isinstance(source, str):
        raise ValueError(f"EDL source must be a string: {source!r}")
    if source:
        validate_local_path(source, label="EDL source")
    segments = plan_keep_segments(
        words, max_gap=max_gap, padding=padding, duration=duration
    )
    if punch_in:
        segments = [
            Segment(seg.start, seg.end, zoom=1.0 if i % 2 == 0 else 1.08)
            for i, seg in enumerate(segments)
        ]
    edited_duration = sum(segment.duration for segment in segments)
    source_duration = duration if duration is not None else max(w.end for w in words)
    return {
        "version": 1,
        "source": source,
        "source_duration": round(source_duration, 3),
        "edited_duration": round(edited_duration, 3),
        "removed_duration": round(max(0.0, source_duration - edited_duration), 3),
        "settings": {"max_gap": max_gap, "padding": padding, "punch_in": punch_in},
        "segments": [
            {
                "index": index,
                "start": segment.start,
                "end": segment.end,
                "duration": round(segment.duration, 3),
                "zoom": segment.zoom,
            }
            for index, segment in enumerate(segments)
        ],
    }


def segments_from_edl(edl: dict[str, Any]) -> list[Segment]:
    """Validated segments in EDL order.

    A shuffled JSON array is normalized to chronological order (the
    ``index`` field is never trusted). Overlapping segments are refused:
    they would duplicate footage and make caption remapping ambiguous.
    """
    if not isinstance(edl, dict):
        raise ValueError(f"EDL must be a JSON object: {type(edl).__name__}")
    raw = edl.get("segments")
    if not raw or not isinstance(raw, list):
        raise ValueError("EDL has no segments; refusing to treat it as the whole video")
    if len(raw) > 100_000:
        raise ValueError(f"EDL has too many segments: {len(raw)} (cap 100000)")
    segments = []
    for position, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"EDL segment #{position} is not an object: {item!r}")
        try:
            values = (item["start"], item["end"], item.get("zoom", 1.0))
        except KeyError as error:
            raise ValueError(
                f"EDL segment #{position} lacks start/end: {item!r}") from error
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               for v in values):
            raise ValueError(
                f"EDL segment #{position} has non-numeric timing/zoom: {item!r}")
        # "index" is never trusted (forged indexes are renumbered by
        # callers); chronological order is the edit order.
        segments.append(Segment(float(values[0]), float(values[1]),
                                zoom=float(values[2])))
    segments.sort(key=lambda segment: (segment.start, segment.end))
    for previous, current in zip(segments, segments[1:]):
        if current.start < previous.end:
            raise ValueError(
                f"EDL segments overlap ({previous.start}-{previous.end}s "
                f"and {current.start}-{current.end}s); overlapping cuts "
                "duplicate footage")
    return segments


def remap_time(time: float, segments: list[Segment]) -> float | None:
    """Map a source-timeline timestamp onto the edited timeline.

    Returns ``None`` when the timestamp falls inside a removed pause.
    """
    offset = 0.0
    for segment in segments:
        if segment.start <= time <= segment.end:
            return offset + (time - segment.start)
        offset += segment.duration
    return None


def remap_words(words: Iterable[Word], segments: list[Segment]) -> list[Word]:
    """Move word timings onto the edited timeline, dropping cut words."""
    remapped: list[Word] = []
    for word in words:
        # Clamp at segment edges: a word that starts in kept footage
        # and ends inside a removed pause is still heard (partly), so
        # it keeps its caption clipped to the segment instead of
        # vanishing; same for a word starting inside the pause.
        offset = 0.0
        for segment in segments:
            if word.end > segment.start and word.start < segment.end:
                start = offset + max(0.0, word.start - segment.start)
                end = offset + min(segment.duration,
                                   word.end - segment.start)
                if end > start:
                    remapped.append(Word(word.text, round(start, 3),
                                         round(end, 3)))
                break
            offset += segment.duration
    return remapped


def group_words(
    words: Iterable[Word],
    *,
    max_words: int = 5,
    max_chars: int = 34,
    max_duration: float = 2.4,
) -> list[list[Word]]:
    """Group words into short, readable caption cards."""
    if isinstance(max_words, bool) or not isinstance(max_words, int) \
            or not 1 <= max_words <= 100:
        raise ValueError(f"max_words must be an integer 1-100: {max_words!r}")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) \
            or not 1 <= max_chars <= 1000:
        raise ValueError(f"max_chars must be an integer 1-1000: {max_chars!r}")
    if isinstance(max_duration, bool) \
            or not isinstance(max_duration, (int, float)) \
            or not math.isfinite(max_duration) or not 0 < max_duration <= 60:
        raise ValueError(f"max_duration must be finite within (0, 60]: {max_duration!r}")
    groups: list[list[Word]] = []
    current: list[Word] = []
    count = 0
    for word in words:
        count += 1
        if count > MAX_WORDS:
            raise ValueError(f"too many words: >{MAX_WORDS} (cap {MAX_WORDS})")
        candidate = current + [word]
        text = " ".join(item.text for item in candidate)
        too_long = (
            len(candidate) > max_words
            or len(text) > max_chars
            or max(w.end for w in candidate) - candidate[0].start > max_duration
        )
        sentence_break = bool(current) and current[-1].text.endswith((".", "!", "?", "…"))
        if current and (too_long or sentence_break):
            groups.append(current)
            current = [word]
        else:
            current = candidate
    if current:
        groups.append(current)
    return groups


def _check_seconds(seconds: float) -> float:
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) \
            or not math.isfinite(seconds):
        raise ValueError(f"timestamp must be a finite number: {seconds!r}")
    return max(0.0, float(seconds))


def srt_timestamp(seconds: float) -> str:
    milliseconds = int(round(_check_seconds(seconds) * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def ass_timestamp(seconds: float) -> str:
    centiseconds = int(round(_check_seconds(seconds) * 100))
    hours, centiseconds = divmod(centiseconds, 360_000)
    minutes, centiseconds = divmod(centiseconds, 6_000)
    secs, centiseconds = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"


def _escape_srt(text: str) -> str:
    # SRT players (YouTube included) interpret <b>/<font> markup: a
    # transcript must not smuggle formatting into the caption file.
    cleaned = re.sub(r"[\r\n\t]+", " ", strip_c0(text))
    return (cleaned.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def to_srt(words: Iterable[Word], **grouping: Any) -> str:
    blocks = []
    for index, group in enumerate(group_words(words, **grouping), start=1):
        start = group[0].start
        end = max(max(w.end for w in group), start + 0.001)
        blocks.append(
            f"{index}\n{srt_timestamp(start)} --> "
            f"{srt_timestamp(end)}\n"
            + " ".join(_escape_srt(word.text) for word in group)
        )
    return "\n\n".join(blocks) + "\n"


_ASS_STYLES = {
    # name: (primary, highlight, outline, back, fontsize, bold, alignment, margin_v, border_style)
    # margin_v 460-520 at 1920 tall: above the bottom-22% platform UI zone
    # (422px), offsets between styles preserved.
    "cinematic-gold": ("&H00FFFFFF", "&H0000D7FF", "&H00000000", "&HAA000000", 64, -1, 2, 520, 1),
    "clean-white": ("&H00FFFFFF", "&H0000FFFF", "&H00000000", "&H66000000", 58, -1, 2, 480, 1),
    "bold-yellow": ("&H0000FFFF", "&H00FFFFFF", "&H00000000", "&HAA000000", 66, -1, 2, 500, 1),
    "neon-cyan": ("&H00FFFFFF", "&H00FFFF00", "&H00000000", "&HAA000000", 62, -1, 2, 510, 1),
    "minimal-mono": ("&H00FFFFFF", "&H00FFFFFF", "&H00000000", "&H44000000", 48, 0, 2, 460, 1),
    "karaoke-box": ("&H00FFFFFF", "&H00000000", "&H0000D7FF", "&H0000D7FF", 60, -1, 2, 510, 3),
}

CAPTION_STYLES = sorted(_ASS_STYLES)


def _validate_font(font: str) -> str:
    if not isinstance(font, str) or not re.fullmatch(r"[\w .\-]+", font or ""):
        raise ValueError(
            f"invalid font name {font!r}: use letters, digits, spaces, "
            "dots or hyphens only (no commas or line breaks)")
    return font


def _escape_ass(text: str) -> str:
    return (
        strip_c0(text).replace("\t", " ")
        .replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\r\n", "\\N")
        .replace("\r", "\\N")
        .replace("\n", "\\N")
    )


def to_ass(
    words: Iterable[Word],
    *,
    width: int = 1080,
    height: int = 1920,
    style: str = "cinematic-gold",
    font: str = "Arial",
    highlight: bool = True,
    **grouping: Any,
) -> str:
    """Render word-highlighted ASS captions sized for the target canvas."""
    _check_canvas(width, height)
    if not isinstance(style, str) or style not in _ASS_STYLES:
        raise ValueError(f"unknown caption style {style!r}; choose from {sorted(_ASS_STYLES)}")
    font = _validate_font(font)
    primary, accent, outline, back, size, bold, alignment, margin_v, border = _ASS_STYLES[style]
    # Scale the vertical margin with the canvas so safe zones hold on 16:9 too.
    margin_v = int(margin_v * height / 1920)
    header = f"""[Script Info]
Title: ReelForge captions
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ReelForge,{font},{size},{primary},{accent},{outline},{back},{bold},0,0,0,100,100,0,0,{border},4,1,{alignment},70,70,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for group in group_words(words, **grouping):
        if highlight:
            for index, active in enumerate(group):
                parts = []
                for position, word in enumerate(group):
                    text = _escape_ass(word.text.upper())
                    if position == index:
                        parts.append(f"{{\\c{accent}}}{text}{{\\c{primary}}}")
                    else:
                        parts.append(text)
                # Zero-duration word: ASS would render nothing (and some
                # players drop the event); hold it one centisecond.
                end = max(active.end, active.start + 0.01)
                events.append(
                    "Dialogue: 0,"
                    f"{ass_timestamp(active.start)},{ass_timestamp(end)},"
                    f"ReelForge,,0,0,0,,{' '.join(parts)}"
                )
        else:
            text = " ".join(_escape_ass(word.text.upper()) for word in group)
            end = max(max(w.end for w in group), group[0].start + 0.01)
            events.append(
                "Dialogue: 0,"
                f"{ass_timestamp(group[0].start)},{ass_timestamp(end)},"
                f"ReelForge,,0,0,0,,{text}"
            )
    return header + "\n".join(events) + "\n"


def slugify(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"slugify value must be a string: {value!r}")
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    return slug or "video-project"


def atomic_write_text(content: str, path: str | Path) -> Path:
    """Encode first, write to a sibling temp, os.replace: a surrogate or
    crash mid-write can never truncate the previous good file."""
    import os
    import tempfile
    if not isinstance(content, str):
        raise ValueError(f"content to write must be a string: {content!r}")
    data = content.encode("utf-8")  # raises before touching the target
    validate_windows_output_path(path, label="output")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp creates 0600: preserve the previous file's mode (or a sane
    # 0644 for new files) instead of silently tightening permissions.
    try:
        # 0o777 only: never propagate setuid/setgid/sticky bits.
        mode = target.stat().st_mode & 0o777
    except OSError:
        # New file: respect the umask (a fixed 0644 exposed private
        # transcripts under umask 077).
        current_umask = os.umask(0)
        os.umask(current_umask)
        mode = 0o666 & ~current_umask
    # Short fixed prefix: target.name can be near the 255-byte filename
    # limit, and prefixing it makes mkstemp fail with ENAMETOOLONG.
    fd, tmp = tempfile.mkstemp(dir=str(target.parent),
                               prefix=".rf-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())  # durable before the rename
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass  # Windows ACLs: mode bits are best-effort there
        os.replace(tmp, target)
        try:  # make the rename itself durable (POSIX; no-op on Windows)
            dir_fd = os.open(str(target.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return target


def dump_json(data: Any, path: str | Path) -> Path:
    return atomic_write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        path)


def word_to_dict(word: Word) -> dict[str, Any]:
    return asdict(word)


FILLER_WORDS = {
    "né", "tipo", "ah", "eh", "ãh", "hum", "então", "assim",
    "um", "uh", "like", "you know", "actually", "basically",
}


def analyze_transcript(words: list[Word], *, max_gap: float = 0.45) -> dict[str, Any]:
    """Editorial analytics an agent can act on before cutting anything."""
    if not words:
        raise ValueError("cannot analyze an empty transcript")
    if len(words) > MAX_WORDS:
        raise ValueError(f"too many words: {len(words)} (cap {MAX_WORDS})")
    if isinstance(max_gap, bool) or not isinstance(max_gap, (int, float)):
        raise ValueError("max_gap must be a number, not bool")
    duration = max(word.end for word in words)
    if duration <= 0:
        raise ValueError(
            "transcript has no positive duration (word timings are all "
            "0-0); re-transcribe with real word timestamps")
    if not math.isfinite(max_gap) or not 0 <= max_gap <= 3600:
        raise ValueError("max_gap must be finite and within 0-3600")
    ordered = sorted(words, key=lambda w: (w.start, w.end))
    # Union of speech intervals: overlapping words must not double-count
    # speaking time or invent a pause inside a still-sounding word.
    speaking = 0.0
    union_start = union_end = None
    for word in ordered:
        if union_end is None or word.start > union_end:
            if union_end is not None:
                speaking += union_end - union_start
            union_start, union_end = word.start, word.end
        else:
            union_end = max(union_end, word.end)
    if union_end is not None:
        speaking += union_end - union_start
    pauses = []
    running_end, running_word = ordered[0].end, ordered[0]
    for current in ordered[1:]:
        if current.start - running_end > max_gap:
            pauses.append({
                "after": running_word.text,
                "start": round(running_end, 3),
                "end": round(current.start, 3),
                "duration": round(current.start - running_end, 3),
            })
        if current.end > running_end:
            running_end, running_word = current.end, current
    fillers: dict[str, int] = {}
    for word in words:
        token = word.text.lower().strip(".,!?…")
        if token in FILLER_WORDS:
            fillers[token] = fillers.get(token, 0) + 1
    segments = plan_keep_segments(words, max_gap=max_gap, duration=duration)
    return {
        "words": len(words),
        "duration": round(duration, 3),
        "speaking_time": round(speaking, 3),
        "words_per_minute": round(len(words) / duration * 60, 1) if duration else 0,
        "hook_first_3s": " ".join(w.text for w in words if w.start < 3.0),
        "pauses_over_threshold": len(pauses),
        "longest_pauses": sorted(pauses, key=lambda p: -p["duration"])[:5],
        "filler_words": fillers,
        "estimated_edited_duration": round(
            sum(segment.duration for segment in segments), 3
        ),
    }


def to_title_ass(
    title: str,
    *,
    subtitle: str = "",
    brand: str = "",
    duration: float = 3.0,
    width: int = 1080,
    height: int = 1920,
    font: str = "Arial",
) -> str:
    """Title card + optional lower-third brand, outside platform safe zones."""
    if not isinstance(title, str) or not strip_c0(title).strip():
        raise ValueError("title text must not be empty")
    if not isinstance(subtitle, str) or not isinstance(brand, str):
        raise ValueError("title subtitle/brand must be strings")
    font = _validate_font(font)
    _check_canvas(width, height)
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
            or not math.isfinite(duration) or not 0 < duration <= 3600:
        raise ValueError("title duration must be finite and within (0, 3600]")
    duration = max(float(duration), 0.01)  # ASS centisecond floor
    title_y = int(height * 0.16)
    # Wrap long titles so they never overflow the canvas.
    words, lines_wrapped, current = title.upper().split(), [], ""
    for word in words:
        if len(current) + len(word) + 1 > 20 and current:
            lines_wrapped.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines_wrapped.append(current)
    title_text = "\\N".join(_escape_ass(line) for line in lines_wrapped)
    # Brand sits above the bottom-22% platform UI zone: MarginV >= 460
    # at 1920 tall (scaled with the canvas), never inside the UI band.
    brand_margin_v = max(int(height * 0.22) + 1, int(460 * height / 1920))
    lines = [
        "[Script Info]",
        "Title: ReelForge title",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Title,{font},84,&H0000D7FF,&H00FFFFFF,&H00000000,&HAA000000,"
        f"-1,0,0,0,100,100,0,0,1,5,2,8,60,60,{title_y},1",
        f"Style: Subtitle,{font},44,&H00FFFFFF,&H00FFFFFF,&H00000000,&HAA000000,"
        f"-1,0,0,0,100,100,0,0,1,3,1,8,60,60,{title_y + 120},1",
        f"Style: Brand,{font},36,&H0000D7FF,&H00FFFFFF,&H00000000,&H88000000,"
        f"-1,0,0,0,100,100,0,0,1,2,1,2,60,60,{brand_margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 0,{ass_timestamp(0)},{ass_timestamp(duration)},Title,,0,0,0,,"
        + title_text,
    ]
    if subtitle:
        lines.append(
            f"Dialogue: 0,{ass_timestamp(0)},{ass_timestamp(duration)},"
            "Subtitle,,0,0,0,," + _escape_ass(subtitle)
        )
    if brand:
        lines.append(
            f"Dialogue: 0,{ass_timestamp(0)},{ass_timestamp(duration)},"
            "Brand,,0,0,0,," + _escape_ass(brand.upper())
        )
    return "\n".join(lines) + "\n"
