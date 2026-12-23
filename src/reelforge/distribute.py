"""Cover generator + distribution SEO pack from the transcript."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .core import (_collect_words, _escape_ass, _fit_fs, _short_repr,
                   _text_units,
                   _wrap_ass_lines, has_visible_text,
                   require_visible_text, strip_c0)

STOP = set("a o e de da do das dos em no na nos nas um uma uns umas que "
           "para com por pelo pela se ao aos à às é são foi ser você "
           "the and of to in is you that it for on are with as be this".split())


def cover_ass(title: str, subtitle: str = "", *, width: int = 1080,
              height: int = 1920, accent: str = "&H0000D7FF") -> str:
    """Scene-in-action cover typography as ASS (burn over any frame)."""
    require_visible_text(title, "cover title")
    if not isinstance(subtitle, str):
        raise ValueError(f"cover subtitle must be a string: {_short_repr(subtitle)}")
    if len(title) > 200 or len(subtitle) > 200:
        raise ValueError("cover title/subtitle too long (cap 200 chars)")
    if not isinstance(accent, str) or not re.fullmatch(r"&H[0-9A-Fa-f]{8}", accent):
        raise ValueError(f"cover accent must be an ASS colour &HXXXXXXXX: {_short_repr(accent)}")
    from .core import _check_canvas
    _check_canvas(width, height)
    try:
        title.encode("utf-8"); subtitle.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"cover text must be encodable: {error}")
    if width < 320:
        raise ValueError(
            f"cover width {width}px is too narrow for cover "
            "typography (min 320); use a portrait/square canvas")
    if height < 480:
        raise ValueError(
            f"cover height {height}px is too short for cover "
            "typography (min 480); use a portrait/square canvas")
    # Scale by height CONTINUOUSLY: the old height<1080 gate made
    # a square 1080x1080 cover jump back to the full 118px title
    # (66px at 1079 tall), and a 4-line title then invaded the
    # subtitle zone. 1920 tall keeps 118/52 exactly.
    _hscale = min(1.0, height / 1920)
    _title_fs = max(24, round(118 * _hscale))
    _sub_fs = max(16, round(52 * _hscale))
    _margin_v = max(20, round(150 * _hscale))
    _sub_margin_v = max(16, round(190 * _hscale))
    words = title.upper().split()
    _line_chars = max(14, int((width - 120) / (0.62 * _title_fs)))
    if any(len(word) > _line_chars for word in words):
        raise ValueError(
            f"cover title has a word longer than {_line_chars} chars "
            f"that cannot wrap inside the {width}px canvas; "
            "shorten it")
    if any(len(word) > 36 for word in subtitle.split()):
        raise ValueError(
            "cover subtitle has a word longer than 36 chars that "
            "cannot wrap inside the canvas; shorten it")
    lines, current = [], ""
    for word in words:
        # +1 for the joining space: without it two words totalling
        # 14 chars produced a 15-char line (15*0.62*118 = 1098px,
        # off the 960px the 60px margins leave on 1080 wide).
        if current and len(current) + 1 + len(word) > _line_chars:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    if len(lines) > 4:
        raise ValueError(
            f"cover title wraps to {len(lines)} lines (max 4 fit the "
            "canvas); shorten it instead of silently dropping words: "
            + " ".join(lines[4:]))
    for line in lines:
        if _text_units(line) * 18 > width - 120:
            raise ValueError(
                f"cover title line too wide for the {width}px "
                f"canvas even at fs18: {_short_repr(line)}; shorten it or "
                "use a wider canvas")
    # Even a legal 14-char line models 14*0.62*118 = 1024px > 960px:
    # shrink each line with its own \fs tag to stay on canvas.
    body = "\\N".join(
        (f"{{\\fs{_fit_fs(line, _title_fs, width - 120)}}}"
         if _fit_fs(line, _title_fs, width - 120) < _title_fs else "")
        + _escape_ass(line) for line in lines[:4])
    # Invisible-only (or empty) subtitle: omit the Sub event
    # instead of emitting an empty Dialogue.
    _sub_body = (
        _wrap_ass_lines(subtitle, max_chars=34, max_lines=3,
                        label="cover subtitle", base_fs=_sub_fs,
                        avail_px=width - 140)
        if has_visible_text(subtitle) else "")
    sub_event = (
        "Dialogue: 0,0:00:00.00,0:00:10.00,Sub,,0,0,0,,"
        + _sub_body + "\n" if _sub_body else "")
    # Geometry guard (line height ~1.2x fontsize): the top-anchored
    # title block must end above where the bottom-anchored
    # subtitle block starts, on every canvas -- not just portrait.
    _title_bottom = _margin_v + len(lines) * _title_fs * 1.2
    _sub_lines = _sub_body.count("\\N") + 1 if _sub_body else 0
    _sub_top = height - _sub_margin_v - _sub_lines * _sub_fs * 1.2
    if _title_bottom > (_sub_top if _sub_lines else height):
        raise ValueError(
            f"cover title ({len(lines)} lines at {_title_fs}px) "
            f"invades the subtitle zone on a {width}x{height} "
            "canvas; shorten the title/subtitle or use a taller "
            "canvas")
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cover,Arial Black,{_title_fs},{accent},&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,3,8,60,60,{_margin_v},1
Style: Sub,Arial,{_sub_fs},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,2,70,70,{_sub_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:10.00,Cover,,0,0,0,,{{\\fad(120,0)}}{body}
{sub_event}"""


def _sanitize_text(text: str, *, cap: int) -> str:
    """One clean line for captions: no control chars/newlines, no
    hashtag/mention/URL injection from transcript or niche text."""
    # strip_c0 covers C1/ZWSP/bidi/U+2028; surrogates become space.
    cleaned = strip_c0(re.sub(r"[\ud800-\udfff]", " ", str(text)))
    cleaned = re.sub(r"https?://\S+|www\.\S+", " ", cleaned)
    cleaned = re.sub(
        r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", " ", cleaned)
    cleaned = re.sub(
        r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:/\S*)?\b",
        " ", cleaned, flags=re.I)
    cleaned = cleaned.replace("＃", "#").replace("＠", "@")
    cleaned = re.sub(r"[@#](?=[\wÀ-ÖØ-öø-ÿ])", "", cleaned)
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > cap:
        cleaned = cleaned[:cap].rsplit(" ", 1)[0].strip() or cleaned[:cap]
    return cleaned


def seo_pack(words: list[Any], *, niche: str = "") -> dict[str, Any]:
    if not isinstance(niche, str):
        raise ValueError(f"seo niche must be a string: {_short_repr(niche)}")
    if len(niche) > 200:
        raise ValueError(
            f"seo niche too long: {len(niche)} chars (cap 200)")
    # Chronological order is the transcript's meaning: hook, chapter
    # cadence and keyword text all assume it, so an out-of-order word
    # list must not produce a hook from the middle of the video.
    words = sorted(_collect_words(words), key=lambda w: w.start)
    if not words:
        raise ValueError("SEO pack needs a non-empty transcript")
    text = re.sub(r"https?://\S+|www\.\S+|@[\wÀ-ÖØ-öø-ÿ]+", " ",
                  " ".join(w.text for w in words))
    tokens = [t.lower() for t in re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]{4,}", text)]
    keywords = [word for word, _ in Counter(
        t for t in tokens if t not in STOP).most_common(12)]
    niche_words = []
    for w in re.findall(r"[a-zà-öø-ÿ]{3,}",
                        _sanitize_text(niche, cap=80).lower()):
        if w not in keywords and w not in niche_words:
            niche_words.append(w)
    keywords = (niche_words + keywords)[:12]
    _hook_words = []
    for _w in words:
        _clean_word = _sanitize_text(_w.text, cap=120)
        if _clean_word and has_visible_text(_clean_word):
            _hook_words.extend(_clean_word.split())
        if len(_hook_words) >= 9:
            break
    hook = _sanitize_text(" ".join(_hook_words[:9]), cap=120)
    if not hook or not has_visible_text(hook):
        # A combining-mark-only hook is a non-empty string that
        # renders blank; the fallback hashtags hid the emptiness.
        raise ValueError(
            "transcript hook has no visible text after sanitization")
    niche_clean = " ".join(dict.fromkeys(
        _sanitize_text(niche, cap=80).split()))
    niche_tag = "#" + re.sub(r"[^a-zà-öø-ÿ0-9]", "", niche_clean.lower())
    hashtags: list[str] = []
    for candidate in ([niche_tag] if len(niche_tag) > 1 else []) \
            + ["#" + re.sub(r"[^a-zà-öø-ÿ0-9]", "", k) for k in keywords] \
            + ["#reels", "#video", "#conteudo", "#dica", "#aprenda"]:
        if candidate != "#" and candidate not in hashtags:
            hashtags.append(candidate)
        if len(hashtags) == 5:
            break
    # YouTube chapters are only honoured when the first starts at
    # 00:00, there are at least 3, and each runs >= 10s; emitting a
    # list that breaks those rules silently does nothing on upload.
    # Build candidates (00:00 hook + ~20s cadence), drop a tail
    # chapter shorter than 10s, and emit only a valid list.
    # Chapters are relative to the first spoken word: a transcript
    # starting at 100s (trimmed/offset export) otherwise emitted a
    # 00:00 chapter labelled with later content plus absolute
    # times that do not match the final video.
    offset = words[0].start
    chapters = [{"at": 0.0, "label": hook}]
    start = 0.0
    for i, word in enumerate(words):
        rel = word.start - offset
        if i and rel - start >= 20:
            label = _sanitize_text(
                " ".join(w.text for w in words[i:i + 5]), cap=80)
            chapters.append({
                "at": round(rel, 1),
                "label": label or f"Parte {len(chapters) + 1}"})
            start = rel
    total_end = max(w.end for w in words) - offset
    while len(chapters) > 1 and total_end - chapters[-1]["at"] < 10:
        chapters.pop()
    chapters_valid = len(chapters) >= 3 and all(
        b["at"] - a["at"] >= 10
        for a, b in zip(chapters, chapters[1:]))
    if not chapters_valid:
        chapters = []
    return {
        "hook_first_line": hook,
        "seo_keywords": keywords,
        "hashtags_exactly_5": hashtags,
        "caption_skeleton": (
            f"{hook}\n\n"
            + (f"Para quem vive de {niche_clean}: " if niche_clean else "")
            + "salve para revisar e envie para quem precisa "
            f"ouvir isso hoje.\n\n" + " ".join(hashtags[:5])),
        "pinned_comment": ("Você salva ou envia para quem precisa? "
                           "Responde em duas palavras: salvo / "
                           "enviei."),
        "chapters": chapters,
        "niche": niche_clean,
        "note": "Keyword in the first caption line; send/save CTA; no "
                "comment-to-receive automation required."
                + ("" if chapters else
                   " Chapters omitted: YouTube needs >=3 chapters "
                   "starting at 00:00, each at least 10s."),
    }
