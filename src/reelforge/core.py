"""Core edit-planning logic for ReelForge.

Everything in this module is deterministic and dependency-free so that an
agent (for example Claude Code Desktop on Windows) can inspect, diff and
re-run every decision before a single frame is rendered.
"""

from __future__ import annotations

import json
import re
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


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"word ends before it starts: {self!r}")
        if self.start < 0:
            raise ValueError(f"word starts before zero: {self!r}")


@dataclass(frozen=True)
class Segment:
    start: float
    end: float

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
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return words_from_data(data)


def words_from_data(data: Any) -> list[Word]:
    raw: list[dict[str, Any]] = []
    if isinstance(data, list):
        raw = [item for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        if isinstance(data.get("words"), list):
            raw = data["words"]
        elif isinstance(data.get("segments"), list):
            for segment in data["segments"]:
                if not isinstance(segment, dict):
                    continue
                if isinstance(segment.get("words"), list) and segment["words"]:
                    raw.extend(segment["words"])
                elif segment.get("text"):
                    raw.extend(_split_segment(segment))
    words: list[Word] = []
    for item in raw:
        text = str(item.get("word") or item.get("text") or "").strip()
        if not text:
            continue
        words.append(
            Word(
                text=text,
                start=float(item["start"]),
                end=float(item["end"]),
            )
        )
    words.sort(key=lambda word: (word.start, word.end))
    if not words:
        raise ValueError("no word timings found in transcript")
    return words


def _split_segment(segment: dict[str, Any]) -> list[dict[str, Any]]:
    tokens = str(segment["text"]).split()
    start, end = float(segment["start"]), float(segment["end"])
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
    if not ordered:
        raise ValueError("cannot plan an edit without words")
    if max_gap < 0 or padding < 0:
        raise ValueError("max_gap and padding must be >= 0")

    groups: list[list[Word]] = [[ordered[0]]]
    for previous, current in zip(ordered, ordered[1:]):
        if current.start - previous.end > max_gap:
            groups.append([current])
        else:
            groups[-1].append(current)

    segments: list[Segment] = []
    for group in groups:
        start = max(0.0, group[0].start - padding)
        end = group[-1].end + padding
        if duration is not None:
            end = min(end, duration)
        if end - start < min_segment:
            end = start + min_segment
            if duration is not None:
                end = min(end, duration)
                start = max(0.0, end - min_segment)
        if segments and start <= segments[-1].end:
            segments[-1] = Segment(segments[-1].start, max(segments[-1].end, end))
        else:
            segments.append(Segment(round(start, 3), round(end, 3)))
    return segments


def build_edl(
    words: list[Word],
    *,
    source: str,
    max_gap: float = 0.45,
    padding: float = 0.08,
    duration: float | None = None,
) -> dict[str, Any]:
    """Build a JSON edit decision list (EDL) an agent can review."""
    segments = plan_keep_segments(
        words, max_gap=max_gap, padding=padding, duration=duration
    )
    edited_duration = sum(segment.duration for segment in segments)
    source_duration = duration if duration is not None else max(w.end for w in words)
    return {
        "version": 1,
        "source": source,
        "source_duration": round(source_duration, 3),
        "edited_duration": round(edited_duration, 3),
        "removed_duration": round(max(0.0, source_duration - edited_duration), 3),
        "settings": {"max_gap": max_gap, "padding": padding},
        "segments": [
            {
                "index": index,
                "start": segment.start,
                "end": segment.end,
                "duration": round(segment.duration, 3),
            }
            for index, segment in enumerate(segments)
        ],
    }


def segments_from_edl(edl: dict[str, Any]) -> list[Segment]:
    return [
        Segment(float(item["start"]), float(item["end"]))
        for item in edl.get("segments", [])
    ]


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
        start = remap_time(word.start, segments)
        end = remap_time(word.end, segments)
        if start is None or end is None or end <= start:
            continue
        remapped.append(Word(word.text, round(start, 3), round(end, 3)))
    return remapped


def group_words(
    words: Iterable[Word],
    *,
    max_words: int = 5,
    max_chars: int = 34,
    max_duration: float = 2.4,
) -> list[list[Word]]:
    """Group words into short, readable caption cards."""
    groups: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        candidate = current + [word]
        text = " ".join(item.text for item in candidate)
        too_long = (
            len(candidate) > max_words
            or len(text) > max_chars
            or candidate[-1].end - candidate[0].start > max_duration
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


def srt_timestamp(seconds: float) -> str:
    milliseconds = int(round(max(0.0, seconds) * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def ass_timestamp(seconds: float) -> str:
    centiseconds = int(round(max(0.0, seconds) * 100))
    hours, centiseconds = divmod(centiseconds, 360_000)
    minutes, centiseconds = divmod(centiseconds, 6_000)
    secs, centiseconds = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"


def to_srt(words: Iterable[Word], **grouping: Any) -> str:
    blocks = []
    for index, group in enumerate(group_words(words, **grouping), start=1):
        blocks.append(
            f"{index}\n{srt_timestamp(group[0].start)} --> "
            f"{srt_timestamp(group[-1].end)}\n"
            + " ".join(word.text for word in group)
        )
    return "\n\n".join(blocks) + "\n"


_ASS_STYLES = {
    # name: (primary, highlight, outline, back, fontsize, bold, alignment, margin_v)
    "cinematic-gold": ("&H00FFFFFF", "&H0000D7FF", "&H00000000", "&HAA000000", 64, -1, 2, 260),
    "clean-white": ("&H00FFFFFF", "&H0000FFFF", "&H00000000", "&H66000000", 58, -1, 2, 220),
    "bold-yellow": ("&H0000FFFF", "&H00FFFFFF", "&H00000000", "&HAA000000", 66, -1, 2, 240),
}


def _escape_ass(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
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
    if style not in _ASS_STYLES:
        raise ValueError(f"unknown caption style {style!r}; choose from {sorted(_ASS_STYLES)}")
    primary, accent, outline, back, size, bold, alignment, margin_v = _ASS_STYLES[style]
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
Style: ReelForge,{font},{size},{primary},{accent},{outline},{back},{bold},0,0,0,100,100,0,0,1,4,1,{alignment},70,70,{margin_v},1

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
                events.append(
                    "Dialogue: 0,"
                    f"{ass_timestamp(active.start)},{ass_timestamp(active.end)},"
                    f"ReelForge,,0,0,0,,{' '.join(parts)}"
                )
        else:
            text = " ".join(_escape_ass(word.text.upper()) for word in group)
            events.append(
                "Dialogue: 0,"
                f"{ass_timestamp(group[0].start)},{ass_timestamp(group[-1].end)},"
                f"ReelForge,,0,0,0,,{text}"
            )
    return header + "\n".join(events) + "\n"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "video-project"


def dump_json(data: Any, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return target


def word_to_dict(word: Word) -> dict[str, Any]:
    return asdict(word)
