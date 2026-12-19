"""Cover generator + distribution SEO pack from the transcript."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .core import _escape_ass

STOP = set("a o e de da do das dos em no na nos nas um uma uns umas que "
           "para com por pelo pela se ao aos à às é são foi ser você "
           "the and of to in is you that it for on are with as be this".split())


def cover_ass(title: str, subtitle: str = "", *, width: int = 1080,
              height: int = 1920, accent: str = "&H0000D7FF") -> str:
    """Scene-in-action cover typography as ASS (burn over any frame)."""
    if not title.strip():
        raise ValueError("cover title must not be empty")
    words = title.upper().split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) > 14 and current:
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
    body = "\\N".join(_escape_ass(line) for line in lines[:4])
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cover,Arial Black,118,{accent},&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,3,8,60,60,150,1
Style: Sub,Arial,52,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,2,70,70,190,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:10.00,Cover,,0,0,0,,{{\\fad(120,0)}}{body}
Dialogue: 0,0:00:00.00,0:00:10.00,Sub,,0,0,0,,{_escape_ass(subtitle)}
"""


def seo_pack(words: list[Any], *, niche: str = "") -> dict[str, Any]:
    text = " ".join(w.text for w in words)
    tokens = [t.lower() for t in re.findall(r"[A-Za-zÀ-ÿ]{4,}", text)]
    keywords = [word for word, _ in Counter(
        t for t in tokens if t not in STOP).most_common(12)]
    hook = " ".join(w.text for w in words[:9]).strip()
    hashtags = ["#" + re.sub(r"[^a-zà-ÿ0-9]", "", k) for k in keywords[:5]]
    hashtags = (hashtags + ["#reels", "#video", "#conteudo", "#dica",
                            "#aprenda"])[:5]
    chapters, start = [], 0.0
    for i, word in enumerate(words):
        if i and word.start - start >= 20:
            chapters.append({"at": round(word.start, 1),
                             "label": " ".join(w.text for w in words[i:i + 5])})
            start = word.start
    return {
        "hook_first_line": hook,
        "seo_keywords": keywords,
        "hashtags_exactly_5": hashtags,
        "caption_skeleton": (
            f"{hook}\n\nSalve para revisar e envie para quem precisa "
            f"ouvir isso hoje.\n\n" + " ".join(hashtags[:5])),
        "pinned_comment": "Qual parte mais te surpreendeu? Comenta aqui.",
        "chapters": chapters,
        "niche": niche,
        "note": "Keyword in the first caption line; send/save CTA; no "
                "comment-to-receive automation required.",
    }
