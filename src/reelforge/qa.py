"""Self-check QA + approval contact sheet + timeline export.

Approval sheet: one frame at every cut, as an HTML page a human can
approve before render. Self-check: pauses, loudness target, caption
size, B-roll budget and face-occlusion rules as pass/fail evidence.
Export: CMX3600 EDL and FCPXML so the same edit opens in Premiere Pro
and DaVinci Resolve.
"""

from __future__ import annotations

import html
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import quote
from typing import Any
from xml.sax.saxutils import escape as _xml_escape_raw

_QUOTE = {'"': "&quot;"}
_XML_INVALID = re.compile(
    r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def xml_escape(text, entities=None):
    """Escape for XML 1.0: also drop control chars XML forbids outright
    (\x01 etc. make the whole FCPXML not well-formed)."""
    return _xml_escape_raw(_XML_INVALID.sub("", str(text)), entities or {})

from .core import (_short_repr, finite_float, has_visible_text,
                   segments_from_edl, strip_c0)


def self_check(*, edl: dict[str, Any] | None = None,
               analysis: dict[str, Any] | None = None,
               studio: dict[str, Any] | None = None,
               caption_font_size: int = 64,
               captions_ass: str | None = None,
               target_lufs: float = -14.0) -> dict[str, Any]:
    checks = []

    def add(name, ok, detail):
        # Detail is evidence, not a dump: a forged analysis hook of
        # megabytes must not echo whole into the QA report/JSON.
        detail = strip_c0(str(detail))
        if len(detail) > 500:
            detail = detail[:500].rstrip() + " …[truncated]"
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    if edl is not None:
        segments = segments_from_edl(edl)  # normalized; never trust totals
        kept = sum(s.duration for s in segments)
        # An explicit source_duration=0 is forged data to reject
        # below, not a falsy value to silently replace with kept/1;
        # only a genuinely absent field falls back.
        source = edl["source_duration"] if "source_duration" in edl \
            else max(kept, max((s.end for s in segments), default=0),
                     1)
        if isinstance(source, bool) or not isinstance(source, (int, float)):
            raise ValueError(f"EDL source_duration must be finite and > 0: {source!r}")
        source = finite_float(source, field="EDL source_duration")
        if source <= 0:
            raise ValueError(f"EDL source_duration must be finite and > 0: {source!r}")
        _max_end = max((s.end for s in segments), default=0)
        if source < _max_end:
            raise ValueError(
                f"EDL source_duration {source}s is shorter than "
                f"the last segment end {_max_end}s")
        add("pause-cut ratio sane", 0.3 <= kept / source <= 1.0,
            f"kept {kept:.1f}s of {source:.1f}s ({kept / source:.0%})")
        longest = max((s.duration for s in segments), default=0)
        add("no dead segment > 12s", longest <= 12, f"longest segment {longest:.1f}s")
    if analysis is not None:
        if not isinstance(analysis, dict):
            raise ValueError("analysis must be a JSON object")
        hook = analysis.get("hook_first_3s", "")
        if not isinstance(hook, str) or len(hook) > 10_000:
            raise ValueError(
                "analysis hook_first_3s must be a string up to "
                "10000 chars")
        add("hook in first 3s", has_visible_text(hook),
            f'"{strip_c0(hook)}"')
        wpm = analysis.get("words_per_minute", 0)
        if isinstance(wpm, bool) or not isinstance(wpm, (int, float)):
            raise ValueError(f"analysis words_per_minute must be a number: {wpm!r}")
        wpm = finite_float(wpm, field="analysis words_per_minute")
        add("speaking pace", 110 <= wpm <= 210, f"{wpm} wpm")
        if "filler_words" not in analysis:
            # Absent is not zero: a vacuous filler pass hid that
            # fillers were never counted.
            add("filler budget", False,
                "analysis has no filler_words count; fillers were "
                "NOT checked (run `reelforge analyze`)")
            filler_map = {}
        else:
            filler_map = analysis.get("filler_words", {})
        if not isinstance(filler_map, dict) or len(filler_map) > 10_000:
            raise ValueError(
                "analysis filler_words must map words to counts "
                "(cap 10000 entries)")
        fillers = 0.0
        for filler_word, filler_count in filler_map.items():
            if not isinstance(filler_word, str) \
                    or isinstance(filler_count, bool) \
                    or not isinstance(filler_count, int):
                raise ValueError(
                    "analysis filler_words must map words to counts")
            count = finite_float(
                filler_count,
                field=f"analysis filler_words[{_short_repr(filler_word)}]")
            if count < 0:
                raise ValueError(
                    "analysis filler_words must map words to counts")
            fillers += count
        fillers = finite_float(fillers, field="analysis filler_words total")
        if "filler_words" in analysis:
            add("filler budget", fillers <= 6, f"{fillers} fillers")
    if isinstance(caption_font_size, bool) \
            or not isinstance(caption_font_size, int) \
            or not 1 <= caption_font_size <= 512:
        raise ValueError(
            f"caption_font_size must be an integer 1-512: {caption_font_size!r}")
    if isinstance(target_lufs, bool) or not isinstance(target_lufs, (int, float)):
        raise ValueError(f"target_lufs must be finite within -70..0: {target_lufs!r}")
    target_lufs = finite_float(target_lufs, field="target_lufs")
    if not -70 <= target_lufs <= 0:
        raise ValueError(f"target_lufs must be finite within -70..0: {target_lufs!r}")
    if captions_ass is not None:
        # Measure the GENERATED file, not the parameter: uniform
        # shrink once delivered 39px captions while QA approved
        # the 64px default it was handed.
        if not isinstance(captions_ass, str) \
                or len(captions_ass) > 16_000_000:
            raise ValueError("captions_ass must be ASS text (cap 16MB)")
        # Section-scoped parse: a forged PlayResX before
        # [Script Info] (or a Style outside [V4+ Styles]) is not
        # what libass renders, so it must not scale the verdict.
        _section = ""
        _playres_x_values = []
        _playres_y_values = []
        _style_rows = []
        _format_fields = None
        _format_bad = False
        _has_script_info = "[script info]" in captions_ass.lower()
        _has_styles = "[v4+ styles]" in captions_ass.lower()
        for _line in captions_ass.splitlines():
            _stripped = _line.strip()
            if _stripped.startswith("[") and _stripped.endswith("]"):
                _section = _stripped.lower()
                continue
            if _section == "[script info]" or not _has_script_info:
                _m = re.match(r"(?i)PlayRes([XY]):\s*(\d+(?:\.\d+)?)",
                              _stripped)
                if _m:
                    (_playres_x_values if _m.group(1).upper() == "X"
                     else _playres_y_values).append(float(_m.group(2)))
            if _section == "[v4+ styles]" or not _has_styles:
                if _stripped.lower().startswith("format:"):
                    _fields = [f.strip().lower() for f in
                               _stripped.split(":", 1)[1].split(",")]
                    # The [Events] Format has no Fontsize; only a
                    # styles Format (in-section, or naming Fontsize
                    # in a sectionless snippet) defines Style rows.
                    if _section == "[v4+ styles]" \
                            or "fontsize" in _fields:
                        if _format_fields is not None:
                            _format_bad = True  # duplicated Format
                        _format_fields = _fields
                elif _stripped.lower().startswith("style:"):
                    _style_rows.append(
                        _stripped.split(":", 1)[1].split(","))
        # Fontsize is wherever Format: says it is -- a reordered
        # Format made the old fixed third-field read measure the
        # wrong column. A Format without Fontsize, or with it
        # twice, cannot be measured: fail, never guess. No Format
        # at all (legacy snippet) keeps the standard index 2.
        _fontsize_index = 2
        if _format_fields is not None:
            if _format_fields.count("fontsize") != 1:
                _format_bad = True
            else:
                _fontsize_index = _format_fields.index("fontsize")
        _style_sizes = []
        for _row in _style_rows:
            if _fontsize_index >= len(_row):
                _format_bad = True
                continue
            try:
                _style_sizes.append(
                    float(_row[_fontsize_index].strip()))
            except ValueError:
                _format_bad = True
        _dup_playres = len(_playres_x_values) > 1 \
            or len(_playres_y_values) > 1
        _playres_x = _playres_x_values[0] if _playres_x_values else None
        _playres_y = _playres_y_values[0] if _playres_y_values else None
        # A forged PlayResX (0.0000001) or a 400-digit fontsize
        # must not scale into an infinite/absurd "legible" pass.
        _plausible = not _dup_playres and not _format_bad and all(
            _v is None or 16 <= _v <= 16384
            for _v in (_playres_x, _playres_y))
        # ASS fontsize lives in PlayRes units and libass scales it
        # by the frame HEIGHT: PlayResY is the honest axis (a
        # 1080x7680 file at fs64 renders 16px-tall captions on a
        # 1920 frame, which the X-only scale approved). Take the
        # SMALLER of the X/Y scales so a mismatched aspect can
        # never inflate the verdict either way.
        _scales = []
        if _playres_x:
            _scales.append(1080.0 / _playres_x)
        if _playres_y:
            _scales.append(1920.0 / _playres_y)
        _scale = min(_scales) if _plausible and _scales else 1.0
        _raw_sizes = list(_style_sizes)
        # \fs only inside Dialogue events: a comment line
        # mentioning \fs12 is not a rendered caption size.
        for _line in captions_ass.splitlines():
            if _line.startswith("Dialogue:"):
                _raw_sizes += [float(m) for m in
                               re.findall(r"\\fs(\d+(?:\.\d+)?)", _line)]
        if not _plausible or any(
                _s != _s or _s in (float('inf'), float('-inf'))
                or _s > 512
                for _s in _raw_sizes):
            _sizes = []
            _forged = True
        else:
            _sizes = [_s * _scale for _s in _raw_sizes]
            _forged = False
        if _forged:
            add("caption size legible", False,
                "captions file has an implausible PlayResX/PlayResY, "
                "fontsize (non-finite or >512); regenerate it "
                "with `reelforge captions`")
        elif not _sizes:
            add("caption size legible", False,
                "captions file has no Style/fontsize to measure")
        else:
            _real = min(_sizes)
            _shown = int(_real) if float(_real).is_integer() else round(_real, 1)
            add("caption size legible", _real >= 48,
                f"measured font size {_shown} in captions file "
                f"(floor 48 at 1080 wide)")
    else:
        add("caption size legible", caption_font_size >= 48,
            f"font size {caption_font_size} at 1080 wide "
            "(parameter check; pass --captions to measure the file)")
    add("loudness target set", -16 <= target_lufs <= -12,
        f"{target_lufs} LUFS (Reels/TikTok/Shorts band)")
    if studio is not None:
        if not isinstance(studio, dict) or not isinstance(studio.get("scenes", []), list):
            raise ValueError("studio plan must be an object with a scenes list")
        scenes = studio.get("scenes", [])
        if len(scenes) > 10_000:
            raise ValueError(f"studio plan has too many scenes: {len(scenes)} (cap 10000)")
        if not all(isinstance(scene, dict) for scene in scenes):
            raise ValueError("studio scenes must be objects")
        if not scenes:
            # Vacuous truth is not a pass: an empty studio plan has
            # no B-roll ratio, no jobs and no CTA to approve.
            add("studio plan has scenes", False,
                "studio plan is empty (0 scenes); plan scenes before QA")
        else:
            _KNOWN_JOBS = {"hook", "explain", "broll", "cta",
                           "proof-number", "risk", "question",
                           "kinetic", "motion", "three_d", "3d"}
            for s in scenes:
                if not isinstance(s.get("job"), str) \
                        or s.get("job") not in _KNOWN_JOBS:
                    raise ValueError(
                        f"studio scene job must be one of "
                        f"{sorted(_KNOWN_JOBS)}: "
                        f"{_short_repr(s.get('job'))}")
            broll = [s for s in scenes if s.get("job") == "broll"]
            ratio = len(broll) / len(scenes)
            add("B-roll budget <= 40% of scenes", ratio <= 0.4,
                f"{len(broll)}/{len(scenes)} scenes are B-roll")
            add("every scene has a job", all(s.get("job") for s in scenes),
                f"{len(scenes)} scenes planned")
            add("every scene has content",
                all(has_visible_text(s.get("text"))
                    or has_visible_text(s.get("visual"))
                    for s in scenes),
                "scenes need visible text or a visual description; "
                "a bare job label proves nothing")
            add("CTA present", any(s.get("job") == "cta" for s in scenes),
                "send/save CTA scene required")
    warnings = []
    if edl is None and analysis is None and studio is None:
        add("at least one input provided", False,
            "pass --edl, --analysis or --studio; defaults alone prove nothing")
    # Honest verdict: caption size + loudness defaults alone can never
    # prove "ready". Without an analysis (hook/pace/fillers unchecked)
    # the verdict is at best "review", with the gap named as a warning.
    if analysis is None:
        warnings.append(
            "no transcript analysis provided: hook, speaking pace and "
            "fillers were NOT checked (run `reelforge analyze` and pass "
            "--analysis); verdict cannot be 'ready' without it")
    if edl is None:
        warnings.append(
            "no EDL provided: pause-cut ratio and dead segments were NOT checked")
    if captions_ass is None:
        warnings.append(
            "no captions file provided: caption size was checked "
            "from the parameter default, not measured in a generated "
            "file (pass --captions); verdict cannot be 'ready' "
            "without it")
    if studio is None:
        warnings.append(
            "no studio plan provided: scene jobs, B-roll budget and "
            "CTA were NOT checked (pass --studio); verdict cannot "
            "be 'ready' without it")
    passed = sum(c["pass"] for c in checks)
    ready = (passed == len(checks) and analysis is not None
             and edl is not None and captions_ass is not None
             and studio is not None)
    return {"checks": checks, "passed": passed, "total": len(checks),
            "warnings": warnings,
            "verdict": "ready" if ready else "review"}


def _with_timeline(edl):
    """Normalize via segments_from_edl: validated segments, recomputed
    edited_duration and timeline — forged totals/indexes never pass."""
    cursor = 0.0
    segments = []
    for index, segment in enumerate(segments_from_edl(edl)):
        if round(segment.end, 3) <= round(segment.start, 3) \
                or segment.duration < 0.001:
            raise ValueError(
                f"segment #{index} {segment.start}-{segment.end}s "
                "is below the 1ms timeline resolution")
        segments.append({
            "index": index, "start": segment.start, "end": segment.end,
            "duration": round(segment.duration, 3), "zoom": segment.zoom,
            "timeline_start": cursor,
            "timeline_end": cursor + segment.duration})
        cursor += segment.duration
    if isinstance(edl, dict) and "source_duration" in edl:
        _sd = edl["source_duration"]
        if isinstance(_sd, bool) or not isinstance(_sd, (int, float)):
            raise ValueError(
                "EDL source_duration must be finite and > 0: "
                f"{_short_repr(_sd)}")
        _sd = finite_float(_sd, field="EDL source_duration")
        _last_end = max((s["end"] for s in segments), default=0.0)
        if _sd <= 0 or _sd < _last_end:
            raise ValueError(
                f"EDL source_duration {_sd}s must be > 0 and at "
                f"least the last segment end {_last_end}s")
    return {**edl, "segments": segments,
            "edited_duration": round(cursor, 3)}


def approval_sheet_html(edl: dict[str, Any], frames: list[str],
                        title: str = "Approval sheet") -> str:
    try:
        title.encode("utf-8")
        for _fr in frames if isinstance(frames, list) else []:
            if isinstance(_fr, str):
                _fr.encode("utf-8")
    except (UnicodeEncodeError, AttributeError) as error:
        raise ValueError(
            f"approval title/frames must be encodable text: {error}")
    # html.escape does not remove C0: an ESC in the title went raw
    # into <title> (terminal escape in the file). Strip like every
    # other HTML surface, and refuse an invisible-only title.
    if isinstance(title, str):
        title = strip_c0(title)
    if not isinstance(title, str) or len(title) > 200 \
            or not has_visible_text(title):
        raise ValueError(
            f"approval title must be a string up to 200 chars: "
            f"{str(title)[:80]!r}")
    if not isinstance(frames, list) or not all(
            isinstance(frame, str) for frame in frames):
        raise ValueError("approval frames must be a list of path strings")
    if any(len(frame) > 4096 for frame in frames):
        raise ValueError(
            "approval frame path too long (cap 4096 chars)")
    edl = _with_timeline(edl)
    if len(frames) != len(edl.get("segments", [])):
        raise ValueError(
            f"approval sheet needs one frame per segment: "
            f"{len(frames)} frames for {len(edl.get('segments', []))} segments")
    cards = []
    for segment, frame in zip(edl.get("segments", []), frames):
        # Frames are local relative paths only: a scheme (https:, data:,
        # file:), a protocol-relative //host, or backslashes would turn
        # the approval sheet into an external/tracking load.
        if not frame.strip() or "\\" in frame or frame.startswith("/") \
                or ".." in frame.split("/") \
                or any(part in ("", ".") for part in frame.split("/")) \
                or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", frame) \
                or any(ord(c) < 0x20 for c in frame):
            raise ValueError(
                f"approval frame must be a local relative path: {frame!r}")
        # URL-quote per path segment (spaces, #, ? in folder names)
        # before the HTML attribute escape: html.escape alone leaves
        # '#' starting a fragment and the frame silently 404s.
        src = html.escape(
            "/".join(quote(segment_part, safe="")
                     for segment_part in frame.split("/")), quote=True)
        cards.append(
            f'<figure><img src="{src}" alt="">'
            f"<figcaption>#{html.escape(str(segment.get('index', '')))} · source "
            f"{segment['start']:.1f}s–{segment['end']:.1f}s · timeline "
            f"{segment['timeline_start']:.1f}s</figcaption></figure>")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: file:; style-src 'unsafe-inline'"><title>{html.escape(title)}</title>
<style>body{{background:#05070d;color:#eef2ff;font-family:Arial,sans-serif;margin:32px}}
h1 b{{color:#ffd700}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px}}
figure{{margin:0;background:#0b1020;border:1px solid #233;border-radius:14px;padding:10px}}
img{{width:100%;border-radius:9px}}figcaption{{color:#9fb0d0;font-size:13px;margin-top:8px}}</style></head>
<body><h1>ReelForge <b>approval sheet</b></h1>
<h2>{html.escape(title)}</h2>
<p>One frame at every cut — approve the edit before the final render.
{len(cards)} segments · edited duration {edl.get('edited_duration', 0):.1f}s.</p>
<div class="grid">{''.join(cards)}</div></body></html>
"""


def _tc(seconds: float, fps: int = 30) -> str:
    frames = int(round(seconds * fps))
    f, s = frames % fps, frames // fps
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def _validated_source(edl: dict[str, Any]) -> str:
    raw = edl.get("source", "source.mp4")
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 4096:
        raise ValueError(f"EDL source must be a non-empty local path: {raw!r}")
    from .core import _require_encodable, validate_local_path
    _require_encodable(raw, "EDL source")
    validate_local_path(raw, label="EDL source")
    _base = raw.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    if raw.rstrip().endswith(("/", "\\")) or _base in ("", ".", ".."):
        raise ValueError(
            f"EDL source must name a media file, not a directory: "
            f"{raw!r}")
    return raw


def export_cmx3600(edl: dict[str, Any], title: str = "ReelForge edit") -> str:
    if not isinstance(title, str) or len(title) > 200:
        raise ValueError(
            f"export title must be a string up to 200 chars: "
            f"{str(title)[:80]!r}")
    from .core import _require_encodable, require_visible_text
    _require_encodable(title, "export title")
    # An invisible-only title emitted an empty TITLE: line.
    require_visible_text(title, "export title")
    edl = _with_timeline(edl)
    _validated_source(edl)
    if any(round(float(seg[key]) * 30) >= 24 * 3600 * 30
           for seg in edl.get("segments", [])
           for key in ("start", "end", "timeline_start",
                       "timeline_end")):
        # 86399.999s rounds to the unrepresentable 24:00:00:00.
        raise ValueError(
            "CMX3600 timecode cannot represent 24h or more; "
            "export FCPXML instead")
    if len(edl.get("segments", [])) > 999:
        # CMX3600 event numbers are a fixed 3-digit field; a
        # 4-digit event corrupts every downstream parser.
        raise ValueError(
            f"CMX3600 supports at most 999 events, this EDL has "
            f"{len(edl['segments'])} segments; export FCPXML instead")
    # strip_c0 first (ESC/NUL/etc. smuggle terminal escapes and
    # corrupt the EDL), then CR/LF — strip_c0 keeps those for the
    # caller to map, and a raw newline would forge EDL lines.
    clean = lambda text: re.sub(r"[\r\n]+", " ", strip_c0(str(text)))
    lines = [f"TITLE: {clean(title)}", "FCM: NON-DROP FRAME", ""]
    for segment in edl.get("segments", []):
        if _tc(segment["start"]) == _tc(segment["end"]) \
                or _tc(segment["timeline_start"]) \
                == _tc(segment["timeline_end"]):
            # A sub-frame segment can pass the source pair yet
            # quantize to record in == out (zero-duration event).
            raise ValueError(
                "CMX3600 segment shorter than one frame at 30fps: "
                f"{segment['start']}-{segment['end']}s")
        _src_frames = round(float(segment["end"]) * 30) - round(float(segment["start"]) * 30)
        _rec_frames = round(float(segment["timeline_end"]) * 30) - round(float(segment["timeline_start"]) * 30)
        if _src_frames != _rec_frames:
            raise ValueError(
                "CMX3600 source/record frame counts differ "
                f"({_src_frames} vs {_rec_frames} frames) for segment "
                f"{segment['start']}-{segment['end']}s; export FCPXML instead")
        n = int(segment.get("index", 0)) + 1
        lines.append(
            f"{n:03d}  AX       V     C        "
            f"{_tc(segment['start'])} {_tc(segment['end'])} "
            f"{_tc(segment['timeline_start'])} {_tc(segment['timeline_end'])}")
        _src_name = str(edl.get('source', 'source.mp4')).replace(
            "\\", "/").rstrip("/").rsplit("/", 1)[-1] or "source.mp4"
        lines.append(f"* FROM CLIP NAME: {clean(_src_name)}")
        _zoom = float(segment.get("zoom", 1.0))
        if _zoom != 1.0:
            # CMX3600 has no transform: name the punch-in instead
            # of silently exporting a plain cut as "the same edit".
            lines.append(
                f"* REELFORGE ZOOM: {_zoom:g}x punch-in on this "
                "segment (apply scale in your editor; CMX3600 "
                "cannot carry it)")
    return "\n".join(lines) + "\n"


def export_fcpxml(edl: dict[str, Any], *, width: int = 1080,
                  height: int = 1920, fps: int = 30) -> str:
    # width/height/fps are interpolated into XML attributes: a forged
    # dict/str value must never break out of the attribute.
    for name, value, low, high in (("width", width, 16, 8192),
                                   ("height", height, 16, 8192),
                                   ("fps", fps, 1, 240)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not low <= value <= high:
            raise ValueError(f"{name} must be an integer {low}-{high}: {value!r}")
    edl = _with_timeline(edl)
    # Quantize every time to whole frames (frameDuration=1/fps):
    # independent ms rounding put clip ends past the sequence end.
    def _frames(seconds: float) -> int:
        return int(round(float(seconds) * fps))
    def _ftime(seconds: float) -> str:
        frames = _frames(seconds)
        return f"{frames}/{fps}s" if frames else "0s"
    clips = []
    cursor_frames = 0
    max_clip_end_frames = 0
    for segment in edl.get("segments", []):
        start_frames = _frames(segment["start"])
        duration_frames = _frames(segment["end"]) - start_frames
        if duration_frames <= 0:
            raise ValueError(
                f"FCPXML segment {segment['start']}-{segment['end']}s "
                f"quantizes to zero frames at {fps}fps; use a higher "
                "fps or longer segments")
        _zoom = float(segment.get("zoom", 1.0))
        _clip_open = (
            f'          <asset-clip ref="r2" '
            f'offset="{cursor_frames}/{fps}s" '
            f'name="segment-{xml_escape(str(segment.get("index", "")), _QUOTE)}" '
            f'start="{start_frames}/{fps}s" '
            f'duration="{duration_frames}/{fps}s"')
        if _zoom != 1.0:
            # Carry the punch-in as an adjust-transform scale so
            # the export is the same edit, not a plain cut.
            clips.append(
                _clip_open + ">\n"
                f'            <adjust-transform '
                f'scale="{_zoom:g} {_zoom:g}"/>\n'
                "          </asset-clip>")
        else:
            clips.append(_clip_open + "/>")
        cursor_frames += duration_frames
        max_clip_end_frames = max(
            max_clip_end_frames, start_frames + duration_frames)
    total_frames = cursor_frames
    source_duration = edl.get(
        "source_duration",
        max(total_frames / fps, max((float(s["end"])
                        for s in edl.get("segments", [])), default=0)))
    if isinstance(source_duration, bool) \
            or not isinstance(source_duration, (int, float)):
        raise ValueError(
            f"EDL source_duration must be finite and > 0: {source_duration!r}")
    source_duration = finite_float(
        source_duration, field="EDL source_duration")
    if source_duration <= 0:
        raise ValueError(
            f"EDL source_duration must be finite and > 0: {source_duration!r}")
    last_end = max((float(seg["end"]) for seg in edl.get("segments", [])),
                   default=0.0)
    if source_duration < last_end:
        raise ValueError(
            f"EDL source_duration {source_duration}s is shorter than the "
            f"last segment end {last_end}s; the FCPXML asset would not "
            "contain its own clips")
    raw_source = _validated_source(edl)
    # Never leak the absolute path (or a symlink target) into an
    # exported file — in the asset name either: the name is the
    # basename, relative sources keep their relative URI, and
    # absolute ones reduce to their file name for relinking.
    # PureWindowsPath too: on POSIX, Path(r"C:\Users\...\a.mp4")
    # is a single relative component, so is_absolute()/name both
    # missed it and the whole Windows path leaked verbatim.
    _win_path = PureWindowsPath(raw_source)
    _posix_path = PurePosixPath(raw_source)
    _basename = (_win_path.name if "\\" in raw_source or _win_path.drive
                 else _posix_path.name) or "source"
    _is_absolute = bool(
        _win_path.is_absolute() or _win_path.root or _win_path.drive
        or _posix_path.is_absolute())
    source = xml_escape(_basename, _QUOTE)
    # Relative URI kept for relinking, except a ../ traversal,
    # which would export a reference outside the project.
    _traverses = ".." in re.split(r"[/\\]", raw_source)
    source_uri = quote(
        _basename if _is_absolute or _traverses
        else raw_source.replace("\\", "/"))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<fcpxml version="1.10">
  <resources>
    <format id="r1" name="FFVideoFormat{width}x{height}p{fps}" frameDuration="1/{fps}s" width="{width}" height="{height}"/>
    <asset id="r2" name="{source}" start="0s" duration="{max(_frames(source_duration), max_clip_end_frames)}/{fps}s" hasVideo="1" hasAudio="1" format="r1">
      <media-rep kind="original-media" src="{xml_escape(source_uri, _QUOTE)}"/>
    </asset>
  </resources>
  <library><event name="ReelForge"><project name="ReelForge edit">
    <sequence format="r1" duration="{total_frames}/{fps}s" tcStart="0s" tcFormat="NDF">
      <spine>
{chr(10).join(clips)}
      </spine>
    </sequence>
  </project></event></library>
</fcpxml>
"""
