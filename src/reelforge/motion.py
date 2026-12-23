"""Motion graphics and kinetic typography generated as ASS.

ASS is not a toy format here: libass supports vector drawing, clipping,
movement, rotation, scaling, fades and per-word timing, and FFmpeg burns it
deterministically on Windows, macOS and Linux. ReelForge uses it as a
portable motion layer that needs no browser, Node, GPU or timeline GUI.
"""

from __future__ import annotations

import math
import re
from typing import Iterable

from .core import (Word, _ass_time_range, _collect_words, _fit_fs,
                   _grapheme_clusters, _text_units, has_visible_text,
                   strip_c0)


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False

GOLD = "&H0000D7FF"
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"
CYAN = "&H00FFFF00"
DARK = "&H1A101010"


def _require_text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string: {value!r}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{label} must be encodable text: {error}")
    return value


def _fit_or_break(text: str, base: int, avail: float,
                  factor: float = 0.62) -> tuple[list[str], int]:
    """Fit one line; hard-break into raw lines when even fs18
    overflows (the _fit_fs floor otherwise spills off the plate).
    Returns RAW lines: callers escape each and join with \\N, so a
    literal backslash-N in user text stays inert instead of being
    mistaken for the break separator."""
    fs = _fit_fs(text, base, avail, factor=factor)
    if _text_units(text, factor) * fs <= avail:
        return [text], fs
    capacity = max(factor, avail / 18)
    chunks, chunk, chunk_units = [], "", 0.0
    for ch in _grapheme_clusters(text):
        ch_units = _text_units(ch, factor)
        if chunk and chunk_units + ch_units > capacity:
            chunks.append(chunk)
            chunk, chunk_units = "", 0.0
        chunk += ch
        chunk_units += ch_units
    chunks.append(chunk)
    return chunks, 18


def _one_line(text: str, *, strip: bool = True) -> str:
    """Collapse whitespace/newlines to single spaces for one-line fields.

    Lower-third name/role, counter label/prefix/suffix and chart
    labels sit on fixed plates/rows: an embedded newline became an
    ASS ``\\N`` second line spilling off the plate. Prefix/suffix
    keep one leading/trailing space (``"R$ "`` must not glue to the
    number), so they pass ``strip=False``.
    """
    collapsed = re.sub(r"\s+", " ", strip_c0(text))
    return collapsed.strip() if strip else collapsed


def _esc(text: str) -> str:
    # Literal backslash -> U+29F5 (inert, backslash-like): a
    # transcript backslash-N/n/h must not become ASS formatting.
    return (strip_c0(text).replace("\t", " ")
            .replace("\\", "\u29f5").replace("{", "\\{").replace("}", "\\}")
            .replace("\r\n", "\\N").replace("\r", "\\N").replace("\n", "\\N"))


def _header(width: int, height: int, title: str) -> str:
    return f"""[Script Info]
Title: {title}
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Motion,Arial,64,{WHITE},{GOLD},{BLACK},{DARK},-1,0,0,0,100,100,0,0,1,4,2,5,40,40,40,1
Style: MotionSmall,Arial,38,{WHITE},{GOLD},{BLACK},{DARK},-1,0,0,0,100,100,0,0,1,3,1,5,40,40,40,1
Style: Kinetic,Arial,92,{WHITE},{GOLD},{BLACK},{DARK},-1,0,0,0,100,100,0,0,1,6,3,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _timing(start: float, duration: float, width: int, height: int) -> None:
    from .core import _check_canvas
    _check_canvas(width, height)
    if isinstance(start, bool) or isinstance(duration, bool) \
            or not isinstance(start, (int, float)) \
            or not isinstance(duration, (int, float)):
        raise ValueError("start/duration must be numbers, not bool")
    if not _finite(start) or not 0 <= start <= 86400:
        raise ValueError(f"start must be finite and within 0-86400: {start!r}")
    if not _finite(duration) or not 0 < duration <= 3600:
        raise ValueError(f"duration must be finite and within (0, 3600]: {duration!r}")


def _require_canvas_floor(function: str, width: int, height: int,
                          min_width: int, min_height: int) -> None:
    """Per-function canvas floor: _check_canvas accepts 16x16, but
    the card/ring/label geometry below is fixed-pixel (150px plate,
    86px rings, +105px label offset) and rendered entirely
    off-canvas there. Refuse by name instead of emitting an ASS
    whose final coordinates lie outside width x height."""
    if width < min_width or height < min_height:
        raise ValueError(
            f"{function} needs a canvas of at least "
            f"{min_width}x{min_height} (got {width}x{height}); "
            "its fixed-pixel geometry would render off-canvas — "
            "use a larger canvas/preset")


def format_pt_br(value: float, decimals: int = 0) -> str:
    """1234567.89 -> '1.234.567,89' (thousands '.', decimal ',')."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not _finite(value):
        raise ValueError(f"value must be a finite number: {value!r}")
    if isinstance(decimals, bool) or not isinstance(decimals, int) \
            or not 0 <= decimals <= 10:
        raise ValueError(f"decimals must be an integer 0-10: {decimals!r}")
    if round(value, decimals) == 0:
        value = 0.0  # never "-0" / "-0,00" (counter first frame)
    text = f"{value:,.{decimals}f}"  # en-US grouping first
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _event(layer: int, start: float, end: float, style: str, text: str) -> str:
    # ASS centisecond floor: a zero-duration event renders nothing,
    # and round-half-even can collapse start+0.01 onto the start
    # tick (0.015-0.020 both format to .02) — _ass_time_range
    # guarantees the formatted end is at least 1cs after start.
    end = max(float(end), float(start) + 0.01)
    start_text, end_text = _ass_time_range(start, end)
    return f"Dialogue: {layer},{start_text},{end_text},{style},,0,0,0,,{text}"


def lower_third_ass(name: str, role: str = "", *, start: float = 0.0, duration: float = 4.0,
                    width: int = 1080, height: int = 1920) -> str:
    """Animated name/role card sliding in from the left, safe-zone aware."""
    _require_text(name, "lower-third name")
    _require_text(role, "lower-third role")
    name, role = _one_line(name), _one_line(role)
    if role and not has_visible_text(role):
        role = ""  # combining-mark-only role renders invisibly
    if not has_visible_text(name):
        raise ValueError("lower-third name must not be empty")
    _timing(start, duration, width, height)
    # 150px plate + name/role lines: below 320x240 the plate and
    # its text cannot stay inside the canvas/safe zone.
    _require_canvas_floor("lower_third_ass", width, height, 320, 240)
    if len(name) > 60 or len(role) > 80:
        raise ValueError("lower-third name/role too long for the plate (60/80 chars)")
    x = int(width * 0.08)
    # Plate scales with canvas width: fixed 720px ran off-canvas
    # on small widths (360px canvas: x=28 + 720 > 360).
    plate_w = max(80, min(720, width - x - int(width * 0.04)))
    slant = min(30, plate_w // 10)
    slide = plate_w + 20
    text_avail = max(40, plate_w - 80)
    # Plate is 150px tall: at 0.68h it ends at 0.68h+150, inside
    # the bottom-22% platform UI zone on square/youtube heights
    # (1080: ends 884 > 842 = 0.78h). Anchor so the plate bottom
    # never crosses 0.78h; tall canvases keep the 0.68h position.
    y = max(0, int(min(height * 0.68, height * 0.78 - 150)))
    end = start + duration
    lines = [_header(width, height, "ReelForge lower third")]
    # Gold rule + dark plate as vector drawings, moved with \move.
    plate = (r"{\an7\p1\c" + DARK + r"\bord0\shad0"
             rf"\move({x-slide},{y},{x},{y},0,{max(1, min(450, int(duration * 400)))})}}"
             rf"m 0 0 l {plate_w} 0 l {plate_w-slant} 150 l 0 150")
    rule = (r"{\an7\p1\c" + GOLD + r"\bord0\shad0"
            rf"\move({x-slide},{y},{x},{y},0,{max(1, min(450, int(duration * 400)))})}}"
            r"m 0 0 l 14 0 l 14 150 l 0 150")
    lines.append(_event(1, start, end, "Motion", plate))
    lines.append(_event(2, start, end, "Motion", rule))
    _anim = max(1, min(450, int(duration * 400)))
    _fade = max(1, min(250, int(duration * 200)))
    name_disp, name_fs = _fit_or_break(name.upper(), 64, text_avail)
    _max_lines = 2 if role else 5
    if len(name_disp) > _max_lines:
        raise ValueError(
            f"lower-third name wraps to {len(name_disp)} lines on a "
            f"{width}x{height} canvas (max {_max_lines} fit the "
            "150px plate"
            + (" without overlapping the role" if role else "")
            + "); shorten it or use a wider canvas")
    lines.append(_event(3, start, end, "Motion",
                        rf"{{\an7\move({x+40-slide},{y+18},{x+40},{y+18},0,{_anim})\fad({_fade},{_fade})\fs{name_fs}}}"
                        + "\\N".join(_esc(p) for p in name_disp)))
    if role:
        role_disp, role_fs = _fit_or_break(role, 38, text_avail,
                                           factor=0.55)
        if len(role_disp) > 2:
            raise ValueError(
                f"lower-third role wraps to {len(role_disp)} lines "
                f"on a {width}x{height} canvas (max 2 fit the "
                "150px plate); shorten it or use a wider canvas")
        lines.append(_event(3, start, end, "MotionSmall",
                            rf"{{\an7\move({x+40-slide},{y+92},{x+40},{y+92},0,{_anim})\fad({_fade},{_fade})\c{GOLD}\fs{role_fs}}}"
                            + "\\N".join(_esc(p) for p in role_disp)))
    return "\n".join(lines) + "\n"


def counter_ass(label: str, target: float, *, start: float = 0.0, duration: float = 3.0,
                prefix: str = "", suffix: str = "", decimals: int = 0,
                width: int = 1080, height: int = 1920) -> str:
    """Count-up number card (money, percent, days) with easing steps."""
    _require_text(label, "counter label")
    _require_text(prefix, "counter prefix")
    _require_text(suffix, "counter suffix")
    label = _one_line(label)
    if not has_visible_text(label):
        raise ValueError("counter label must contain visible text")
    prefix, suffix = _one_line(prefix, strip=False), _one_line(suffix, strip=False)
    if prefix.strip() and not has_visible_text(prefix):
        prefix = ""
    if suffix.strip() and not has_visible_text(suffix):
        suffix = ""
    _timing(start, duration, width, height)
    # Number at fs<=92 with 118% pop + label 105px below centre:
    # below 480x320 even the fs18 floor spills off the edges.
    _require_canvas_floor("counter_ass", width, height, 480, 320)
    if isinstance(target, bool) or not isinstance(target, (int, float)) \
            or not _finite(target) or abs(target) > 1e15:
        raise ValueError(f"counter target must be finite within +-1e15: {target!r}")
    if isinstance(decimals, bool) or not isinstance(decimals, int) \
            or not 0 <= decimals <= 4:
        raise ValueError(f"decimals must be an integer 0-4: {decimals!r}")
    if not label.strip():
        raise ValueError("counter label must not be empty")
    if len(label) > 80 or len(prefix) > 16 or len(suffix) > 16:
        raise ValueError(
            "counter label/prefix/suffix too long for the card "
            "(80/16/16 chars)")
    cx, cy = width // 2, int(height * 0.30)
    # ASS centisecond floor: 31 steps in <0.3s stacked simultaneous
    # numbers at one position; adapt steps to the duration.
    # Below 2cs the centisecond floor stacks step 0 and the final
    # hold at the same timestamp: one event with the final value.
    steps = 0 if duration < 0.02 else max(1, min(30, int(duration * 100)))
    lines = [_header(width, height, "ReelForge counter")]
    for i in range(steps + 1):
        t0 = start if steps == 0 else start + duration * i / steps
        t1 = (start + duration * (i + 1) / steps if i < steps
              else start + duration + 1.2)
        progress = 1.0 if steps == 0 else 1 - (1 - i / steps) ** 3
        value = target * progress
        text = f"{prefix}{format_pt_br(value, decimals)}{suffix}"
        scale = 100 if steps == 0 else 100 + int(
            18 * math.sin(math.pi * i / steps))
        # Fixed Kinetic fs92 cut a long prefix/number/suffix off the
        # canvas; shrink per event (118% pop scale included).
        if _text_units(text) * 18 * 1.18 > width - 80:
            raise ValueError(
                "counter number/prefix/suffix too wide for the "
                f"{width}px canvas even at fs18: {text[:60]!r}; "
                "shorten prefix/suffix or use a wider canvas")
        number_fs = _fit_fs(text, 92, (width - 80) / 1.18)
        lines.append(_event(4, t0, t1, "Kinetic",
                            rf"{{\an5\pos({cx},{cy})\fs{number_fs}\fscx{scale}\fscy{scale}\c{GOLD}}}" + _esc(text)))
    label_disp, label_fs = _fit_or_break(label.upper(), 38,
                                         width - 80, factor=0.55)
    _label_block_h = len(label_disp) * label_fs * 1.2
    if cy + 105 + _label_block_h / 2 > height * 0.78:
        raise ValueError(
            f"counter label wraps to {len(label_disp)} lines and "
            f"would invade the bottom safe zone of a {height}px "
            "canvas; shorten the label or use a taller canvas")
    lines.append(_event(4, start, start + duration + 1.2, "MotionSmall",
                        rf"{{\an5\pos({cx},{cy + 105})\fad(300,300)\fs{label_fs}}}"
                        + "\\N".join(_esc(p) for p in label_disp)))
    return "\n".join(lines) + "\n"


def bar_chart_ass(title: str, items: list[tuple[str, float]], *, start: float = 0.0,
                  duration: float = 5.0, width: int = 1080, height: int = 1920) -> str:
    """Animated horizontal bar chart drawn with ASS vector shapes."""
    _require_text(title, "chart title")
    title = _one_line(title)
    if not has_visible_text(title):
        raise ValueError("chart title must not be empty")
    if len(title) > 60:
        raise ValueError("chart title too long for the plate (60 chars)")
    if not isinstance(items, (list, tuple)):
        raise ValueError(f"bar chart items must be a list: {items!r}")
    if not items:
        raise ValueError("bar chart needs at least one item")
    _timing(start, duration, width, height)
    _require_canvas_floor("bar_chart_ass", width, height, 480, 480)
    # Rows are 92px from 30% height: cap so bars never run into the
    # bottom-22% platform UI zone.
    max_rows = max(1, int((height * 0.78 - height * 0.30) // 92))
    if len(items) > max_rows:
        raise ValueError(
            f"bar chart has {len(items)} items; at most {max_rows} rows "
            "fit above the bottom safe zone")
    normalized_items: list[tuple[str, float]] = []
    for item in items:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError(f"bar chart item must be (label, value): {item!r}")
        label, value = item
        if not isinstance(label, str):
            raise ValueError(f"bar chart label must be a string up to 80 chars: {label!r}")
        label = _one_line(label)
        if len(label) > 80:
            raise ValueError(f"bar chart label must be a string up to 80 chars: {label!r}")
        if not has_visible_text(label):
            raise ValueError(
                "bar chart labels must contain visible text")
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not _finite(value) or abs(value) > 1e15:
            raise ValueError(f"bar chart value must be finite within +-1e15: {value!r}")
        if value < 0:
            raise ValueError(
                f"bar chart values must be >= 0 (negative bars "
                f"need a signed baseline): {label}={value}")
        normalized_items.append((label, value))
    items = normalized_items
    max_value = max(abs(v) for _, v in items) or 1.0
    left, top = int(width * 0.10), int(height * 0.30)
    chart_w = int(width * 0.80)
    row_h = 92
    lines = [_header(width, height, "ReelForge chart")]
    title_disp, title_fs = _fit_or_break(title.upper(), 64,
                                         width - left - 40)
    if len(title_disp) > 2:
        raise ValueError(
            f"bar chart title wraps to {len(title_disp)} lines on "
            f"a {width}x{height} canvas (max 2 fit above the "
            "rows); shorten it or use a wider canvas")
    _dur_ms = int(duration * 1000)
    _title_fade = min(250, _dur_ms // 3)
    lines.append(_event(4, start, start + duration, "Motion",
                        rf"{{\an7\pos({left},{max(0, top - 110)})\fad({_title_fade},{_title_fade})\c{GOLD}\fs{title_fs}}}"
                        + "\\N".join(_esc(p) for p in title_disp)))
    # Scale the stagger into the event: fixed 220ms steps meant a
    # 0.1s chart's last bar animated at 1980ms, after the event
    # ended — it never appeared, with rc success.
    _step = (min(220, max(0, (_dur_ms - 650) // max(1, len(items) - 1)))
             if len(items) > 1 else 0)
    for i, (label, value) in enumerate(items):
        y = top + i * row_h
        bar_w = int(chart_w * abs(value) / max_value)
        if value != 0 and bar_w < 2:
            bar_w = 2  # a positive value must not draw invisible
        delay = i * _step
        _anim_end = min(_dur_ms, delay + 650)
        if _anim_end <= delay:
            _anim_end = delay + 1
        bar = (r"{\an7\p1\c" + (GOLD if i == 0 else CYAN) + r"\bord0\shad0"
               rf"\pos({left},{y})\clip({left},{y},{left},{y+44})"
               rf"\t({delay},{_anim_end},\clip({left},{y},{left + bar_w},{y+44}))}}"
               rf"m 0 0 l {bar_w} 0 l {bar_w} 44 l 0 44")
        lines.append(_event(3, start, start + duration, "Motion", bar))
        row_text = f"{label}  {format_pt_br(value, 2).rstrip('0').rstrip(',')}"
        # _fit_fs alone floors at fs18: an 80-char label + a 1e15
        # value modeled wider than the canvas and leaked off the
        # right edge. _fit_or_break hard-breaks instead.
        row_disp, row_fs = _fit_or_break(row_text, 38, width - left - 40,
                                         factor=0.55)
        row_lines = len(row_disp)
        row_y = y + 50
        text_h = math.ceil(row_lines * row_fs * 1.2)
        if row_lines > 1:
            # Keep the broken lines inside this row when they fit:
            # pull the block up under the bar instead of spilling
            # into the next row.
            row_y = max(y + 46, min(row_y, y + row_h - text_h))
        if row_lines > 2 and i + 1 < len(items):
            raise ValueError(
                f"bar chart label {label!r} wraps to {row_lines} "
                f"lines on a {width}x{height} canvas (max 2 fit "
                "the 92px row without overlapping the next bar); "
                "shorten it or use a wider canvas")
        if row_lines > 2 and row_y + text_h > height * 0.78:
            # Last row was exempt from the cap and its block ran
            # into the bottom safe zone.
            raise ValueError(
                f"bar chart label {label!r} wraps to {row_lines} "
                f"lines and its block ends at {row_y + text_h}px, "
                f"inside the bottom safe zone of a {height}px "
                "canvas; shorten it or use a taller canvas")
        lines.append(_event(4, start, start + duration, "MotionSmall",
                            rf"{{\an7\pos({left},{row_y})\fad({min(delay + 200, max(0, _dur_ms - min(250, _dur_ms // 3)))},{min(250, _dur_ms // 3)})\fs{row_fs}}}"
                            + "\\N".join(_esc(p) for p in row_disp)))
    return "\n".join(lines) + "\n"


def callout_ass(text: str, *, x: float = 0.72, y: float = 0.34, start: float = 0.0,
                duration: float = 3.0, width: int = 1080, height: int = 1920) -> str:
    """Pulsing callout ring + label pointing at a screen position (0..1)."""
    _require_text(text, "callout text")
    text = _one_line(text)
    if not has_visible_text(text):
        raise ValueError("callout text must not be empty")
    if len(text) > 80:
        raise ValueError("callout text too long for the label (80 chars)")
    _timing(start, duration, width, height)
    # 86px rings + clamped label: below 320x240 neither fits.
    _require_canvas_floor("callout_ass", width, height, 320, 240)
    if isinstance(x, bool) or isinstance(y, bool) \
            or not isinstance(x, (int, float)) \
            or not isinstance(y, (int, float)) \
            or not (_finite(x) and _finite(y)) or not 0 <= x <= 1 \
            or not 0 <= y <= 1:
        raise ValueError(f"callout x/y must be within 0-1: x={x!r} y={y!r}")
    cx, cy = int(width * x), int(height * y)
    # Clamp the ring centre so the widest ring (r=86) stays fully
    # on-canvas even for anchors at x/y = 0 or 1; the label below
    # is already clamped the same way.
    # +5 for the \bord5 outline, which paints outside r=86.
    ring_cx = min(max(cx, 91), width - 91)
    ring_cy = min(max(cy, 91), height - 91)
    lines = [_header(width, height, "ReelForge callout")]
    # Scale fades to the duration like lower-third/bar-chart: fixed
    # 180ms-stagger/300ms-out fades on a 50ms callout meant rings
    # 2-3 and the label never became visible at all.
    _dur_ms = max(1, int(duration * 1000))
    _fade_out = min(300, _dur_ms // 3)
    for i, radius in enumerate((46, 66, 86)):
        _fade_in = min(i * 180, max(0, _dur_ms - _fade_out) // 2)
        ring = (r"{\an5\p1\c" + GOLD + r"\bord5\shad0\alpha&H40&"
                rf"\pos({ring_cx},{ring_cy})\fad({_fade_in},{_fade_out})}}"
                + _circle_path(radius))
        lines.append(_event(3, start, start + duration, "Motion", ring))
    # Word-wrap the RAW text (max 28 chars/line, 3 lines), then
    # hard-break raw lines that cannot fit even at fs18, and only
    # then escape: slicing already-escaped text could split a
    # \{ escape and leave a raw "{" opening an override block.
    raw_lines, current = [], ""
    for word in strip_c0(text.upper()).split():
        if len(current) + len(word) + 1 > 28 and current:
            raw_lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        raw_lines.append(current)
    if len(raw_lines) > 3:
        raise ValueError(
            f"callout text wraps to {len(raw_lines)} lines (max 3 "
            "fit the canvas); shorten it instead of rendering "
            "off-canvas text")
    # Longest wrapped line drives the fit; shrink to usable width,
    # then CLAMP the label centre inside the canvas: at x=0/1 or y
    # near the bottom a label centred on the anchor rendered half
    # off-canvas / inside the platform UI zone.
    avail = max(40.0, width - 40)
    # Break by rendered units, not chars: 28 W glyphs at fs18 model
    # 496px on a 320 canvas (char cap assumed average glyphs).
    _broken: list[str] = []
    for line in raw_lines:
        _parts, _fs = _fit_or_break(line, 38, avail, factor=0.55)
        _broken.extend(_parts)
    raw_lines = _broken
    if len(raw_lines) > 6:
        raise ValueError(
            f"callout text wraps to {len(raw_lines)} lines on a "
            f"{width}x{height} canvas; shorten it")
    callout_text = "\\N".join(_esc(line) for line in raw_lines)
    longest_line = max(raw_lines,
                       key=lambda line: _text_units(line, 0.55))
    callout_fs = _fit_fs(longest_line, 38, avail, factor=0.55)
    label_w = _text_units(longest_line, 0.55) * callout_fs
    if label_w > width - 20:
        # Even fs18 cannot fit: centre it (hard-break already
        # bounded lines by wrap) instead of clamping off-canvas.
        label_x = width // 2
    else:
        label_x = int(min(max(cx, label_w / 2 + 10),
                          width - label_w / 2 - 10))
    _block_h = len(raw_lines) * callout_fs * 1.2
    _half = _block_h / 2
    # Safe zone, not just canvas: the old test/clamp used the
    # label CENTRE against the canvas, so a centre above 0.78h
    # still let the block's lower half invade the bottom-22%
    # platform UI zone. Test and clamp with the half-block
    # included, against 0.78h as the ceiling.
    _safe_bottom = height * 0.78
    if _block_h > _safe_bottom - 20:
        raise ValueError(
            f"callout label block ({_block_h:.0f}px) does not fit "
            f"above the bottom safe zone of a {height}px canvas; "
            "shorten the text or use a taller canvas")
    label_y = cy + 130
    if label_y + _half > _safe_bottom:
        label_y = cy - 130
    label_y = int(min(max(label_y, _half + 10),
                      _safe_bottom - _half))
    lines.append(_event(4, start, start + duration, "MotionSmall",
                        rf"{{\an5\pos({label_x},{label_y})\fad({min(250, _dur_ms // 3)},{min(250, _dur_ms // 3)})\bord3\fs{callout_fs}}}" + callout_text))
    return "\n".join(lines) + "\n"


def _circle_path(radius: int) -> str:
    k = int(radius * 0.5523)
    r = radius
    return (f"m {-r} 0 b {-r} {-k} {-k} {-r} 0 {-r} b {k} {-r} {r} {-k} {r} 0 "
            f"b {r} {k} {k} {r} 0 {r} b {-k} {r} {-r} {k} {-r} 0")


EMPHASIS = {
    "não", "nunca", "agora", "hoje", "dinheiro", "risco", "erro", "perigo",
    "grátis", "gratis", "segredo", "verdade", "pare", "cuidado", "urgente",
    "never", "now", "money", "risk", "stop", "secret", "free", "danger",
}


def kinetic_typography_ass(words: Iterable[Word], *, width: int = 1080, height: int = 1920,
                           style: str = "impact") -> str:
    """Word-by-word kinetic type: scale pops, rotation, drift and emphasis.

    Styles: ``impact`` (center pops), ``cascade`` (words fall into place),
    ``orbit`` (words arc around center), ``minimal`` (quiet fades).
    """
    if not isinstance(style, str) \
            or style not in {"impact", "cascade", "orbit", "minimal"}:
        raise ValueError("kinetic style must be impact, cascade, orbit or minimal")
    from .core import _check_canvas
    _check_canvas(width, height)
    _require_canvas_floor("kinetic_typography_ass", width, height,
                          320, 240)
    cx, cy = width // 2, int(height * 0.42)
    lines = [_header(width, height, "ReelForge kinetic typography")]
    # Same materialization guard as every other words API: rejects
    # None/str/dict/non-Word items naming the field, caps while
    # collecting (the hand-rolled loop leaked AttributeError on
    # duck-typed items and accepted non-Word objects).
    words = [w for w in sorted(_collect_words(words),
                               key=lambda w: (w.start, w.end))
             if has_visible_text(w.text)]
    if not words or not any(has_visible_text(w.text) for w in words):
        raise ValueError("kinetic typography needs at least one word")
    for i, word in enumerate(words):
        # Collapse internal breaks: "a\n"*100 became 101 \N lines
        # the height cap never counted.
        clean = " ".join(word.text.split())
        if not clean:
            continue
        emphatic = clean.lower().strip(".,!?…") in EMPHASIS or bool(re.search(r"\d", clean))
        color = GOLD if emphatic else WHITE
        base_size = 118 if emphatic else 92
        # Fixed fs92/118 cut a long word off both canvas edges
        # (WrapStyle 2 never wraps): shrink this event to the width
        # its style actually leaves (pop scale / centre offset), and
        # hard-break a word that cannot fit even at the floor.
        if style == "impact":
            avail = (width - 80) / 1.12  # pop scale reaches 112%
        elif style == "cascade":
            avail = width - 80 - 2 * int(width * 0.16)
        elif style == "orbit":
            avail = width - 80 - 2 * int(width * 0.24)
        else:
            avail = width - 80
        display = clean.upper()
        size = _fit_fs(display, base_size, avail)
        if _text_units(display) * size > avail:
            capacity = max(0.62, avail / 18)
            chunks, chunk, chunk_units = [], "", 0.0
            for ch in _grapheme_clusters(display):
                ch_units = _text_units(ch)
                if chunk and chunk_units + ch_units > capacity:
                    chunks.append(chunk)
                    chunk, chunk_units = "", 0.0
                chunk += ch
                chunk_units += ch_units
            chunks.append(chunk)
            if len(chunks) * 18 * 1.2 > 2 * min(cy, int(height * 0.78) - cy):
                raise ValueError(
                    f"kinetic word wraps to {len(chunks)} lines on "
                    f"a {width}x{height} canvas and would render "
                    "off-canvas; shorten the word or use a taller "
                    "canvas")
            display = "\\N".join(_esc(c) for c in chunks)
            size = 18
        else:
            display = _esc(display)
        def _fad(fade_in: int, fade_out: int) -> str:
            # A word clamped to the next start (10ms floor) with
            # fixed 160+180ms fades never reached full opacity.
            _event_ms = max(1, int((end - word.start) * 1000))
            if fade_in + fade_out > _event_ms:
                fade_in = _event_ms * fade_in // (fade_in + fade_out)
                fade_out = _event_ms - fade_in
            return rf"\fad({fade_in},{fade_out})"

        end = min(max(word.end, word.start + 0.28),
                  word.start + 1.5)
        if i + 1 < len(words):
            # Simultaneous starts included: two centre events up at
            # once overlap; clamp to the next start (0.01 floor).
            end = min(end, max(words[i + 1].start, word.start + 0.01))
        _event_ms = max(1, int((end - word.start) * 1000))
        if style == "impact":
            angle = (-4, 3, -2, 4)[i % 4] if emphatic else 0
            _t1 = max(1, min(140, _event_ms * 140 // 260))
            _t2 = max(_t1 + 1, min(260, _event_ms))
            tags = (rf"\an5\pos({cx},{cy})\fs{size}\c{color}\frz{angle}"
                    rf"\fscx55\fscy55\t(0,{_t1},\fscx112\fscy112)\t({_t1},{_t2},\fscx100\fscy100)"
                    + _fad(40, 90))
        elif style == "cascade":
            x = cx + ((i % 3) - 1) * int(width * 0.16)
            tags = (rf"\an5\move({x},{cy - 260},{x},{cy},0,{min(300, _event_ms)})\fs{size}\c{color}"
                    + _fad(60, 120))
        elif style == "orbit":
            theta = (i % 8) / 8 * 2 * math.pi
            x = cx + int(math.cos(theta) * width * 0.24)
            y = cy + int(math.sin(theta) * height * 0.10)
            tags = (rf"\an5\move({cx},{cy},{x},{y},0,{min(320, _event_ms)})\fs{size}\c{color}"
                    rf"\frz{int(math.degrees(theta) / 6)}" + _fad(60, 140))
        else:
            tags = rf"\an5\pos({cx},{cy})\fs{size}\c{color}" + _fad(160, 180)
        lines.append(_event(5, word.start, end, "Kinetic", "{" + tags + "}" + display))
    return "\n".join(lines) + "\n"


def progress_ring_ass(*, duration: float, width: int = 1080, height: int = 1920) -> str:
    """Segmented progress dots that fill as the video advances."""
    _timing(0.0, duration, width, height)
    _require_canvas_floor("progress_ring_ass", width, height, 320, 240)
    total = 12
    lines = [_header(width, height, "ReelForge progress")]
    # Centre above the bottom-22% zone INCLUDING the 13px radius:
    # at the 240px floor, 0.75h+13 crossed into the zone.
    y = min(int(height * 0.75), int(height * 0.78) - 13)
    # ASS times are centiseconds: a sub-centisecond duration
    # (0.004s) made _event push every end to start+0.01, leaking
    # past the video end. Floor the span to whole centiseconds
    # (one tick minimum -- the format cannot express less) and
    # compress the starts inside it, ending exactly on the tick.
    _span_cs = max(1, int(duration * 100))
    _end = _span_cs / 100
    for i in range(total):
        x = int(width * (0.14 + 0.72 * i / (total - 1)))
        start = min(_span_cs * i // total, _span_cs - 1) / 100
        dot = (r"{\an5\p1\c" + GOLD + r"\bord0\shad0" rf"\pos({x},{y})}}" + _circle_path(13))
        lines.append(_event(2, start, _end, "Motion", dot))
    return "\n".join(lines) + "\n"
