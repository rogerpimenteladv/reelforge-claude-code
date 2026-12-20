"""Studio planner: one transcript in, a full production plan out.

Deterministic heuristics assign every phrase a job — hook, kinetic type,
motion graphic, B-roll, 3D insert, SFX/music cue — so Claude Code (or a
human) reviews a storyboard JSON before rendering anything.
"""

from __future__ import annotations

import re
from typing import Any

from .core import (PRESETS, Word, _collect_words, analyze_transcript,
                   group_words)

# Brazilian grouping first: "R$ 1.234,56" / "1.234.567" must match
# whole -- a single [.,] group truncated the counter card to
# "R$ 1.234", breaking the plan's own number QA.
NUMBER_RE = re.compile(
    r"(R\$\s*)?(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
    r"\s*(%|mil|milhões|milhoes|dias|anos|vezes|x)?", re.I)
RISK_WORDS = {"risco", "perigo", "golpe", "erro", "multa", "dívida", "divida",
              "processo", "bloqueio", "perder", "perde", "cuidado", "nunca"}
PROOF_WORDS = {"prova", "resultado", "antes", "depois", "número", "numero",
               "dados", "pesquisa", "estudo", "cresceu", "caiu"}
CTA_WORDS = {"segue", "comenta", "compartilha", "salva", "clica", "chama",
             "manda", "envia", "link", "bio"}


def _phrase_job(text: str, index: int, start: float) -> dict[str, Any]:
    lower = text.lower()
    tokens = set(re.findall(r"[a-zà-ÿ]+", lower))
    number = NUMBER_RE.search(text)
    if index == 0:
        # First phrase is the hook even when the transcript starts
        # late (trimmed head): explain-first plans had no hook.
        return {"job": "hook", "visual": "kinetic-typography impact + punch-in",
                "sfx": "whoosh + sub hit", "music": "start on beat 1"}
    if start < 3.0 and index == 0:
        return {"job": "hook", "visual": "kinetic-typography impact + punch-in",
                "sfx": "whoosh + sub hit", "music": "start on beat 1"}
    if tokens & CTA_WORDS:
        return {"job": "cta", "visual": "lower-third + progress dots",
                "sfx": "soft pop", "music": "resolve / loop point"}
    if number and (tokens & PROOF_WORDS or "%" in text or "R$" in text):
        return {"job": "proof-number", "visual": f"counter card: {number.group(0).strip()}",
                "sfx": "tick count-up", "music": "duck -3 dB"}
    if tokens & RISK_WORDS:
        return {"job": "risk", "visual": "callout ring + red/gold kinetic word",
                "sfx": "low pulse", "music": "tension swell"}
    if "?" in text:
        return {"job": "question", "visual": "kinetic cascade + beat of silence",
                "sfx": "silence gap", "music": "hold"}
    if index % 4 == 3:
        return {"job": "broll", "visual": "B-roll PiP/fullscreen matched to phrase",
                "sfx": "natural sound under voice", "music": "continue"}
    return {"job": "explain", "visual": "captions + subtle punch-in",
            "sfx": "none", "music": "continue"}


def studio_plan(words: list[Word], *, title: str = "", preset: str = "reels") -> dict[str, Any]:
    """Storyboard + cue sheet + QA checklist for one talking-head video."""
    if not isinstance(title, str) or len(title) > 200:
        raise ValueError(
            f"studio title must be a string up to 200 chars: "
            f"{str(title)[:80]!r}")
    from .core import _require_encodable, strip_c0
    _require_encodable(title, "studio title")
    title = strip_c0(title)
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    words = _collect_words(words)
    if not words:
        raise ValueError("studio plan needs a non-empty transcript")
    from .core import has_visible_text
    if not any(has_visible_text(w.text) for w in words):
        raise ValueError(
            "studio plan needs a transcript with visible text; "
            "whitespace/invisible-only words plan blank scenes")
    phrases = group_words(words, max_words=9, max_chars=64, max_duration=4.5)
    if len(phrases) > 10_000:
        raise ValueError(f"too many studio scenes: {len(phrases)} (cap 10000)")
    scenes = []
    for i, phrase in enumerate(phrases):
        text = " ".join(w.text for w in phrase)
        scenes.append({
            "index": i,
            "start": round(phrase[0].start, 3),
            "end": round(max(w.end for w in phrase), 3),
            "text": text,
            **_phrase_job(text, i, phrase[0].start),
        })
    analysis = analyze_transcript(words)
    return {
        "version": 1,
        "title": title,
        "preset": preset,
        "analysis": analysis,
        "scenes": scenes,
        "layers": {
            "voice": "original or consented clone (reelforge voice)",
            "captions": "word-highlighted ASS, remapped after cuts",
            "kinetic": "impact words only — never every word at full size",
            "motion": "lower-third, counter, chart, callout (reelforge motion)",
            "broll": "license-manifested slots (reelforge broll)",
            "three_d": "optional hero insert (reelforge 3d)",
            "music_sfx": "duck under voice; SFX on job changes only",
        },
        "qa_checklist": [
            "Hook readable with sound off in frame 1",
            "Face never covered by captions, motion or B-roll PiP",
            "Safe zones checked on preview frames (top 12%, bottom 22%)",
            "Every number on screen matches the spoken number",
            "B-roll licenses recorded in the manifest",
            "Synthetic voice/video labeled where the platform requires it",
            "Loudness -14 LUFS, true peak <= -1.5 dBTP",
            "Final probe: duration, resolution, size reported",
        ],
        "render_order": [
            "plan (EDL) -> captions -> kinetic/motion ASS -> base render",
            "broll composite -> music/SFX mix -> loudnorm -> probe + preview QA",
        ],
    }
