"""24 one-command editing styles: caption + grade + motion + sound.

Each style is a complete recipe the render pipeline can apply, not a
screenshot: caption style, color grade filter, punch-in cadence, music
level and SFX density. Original names and recipes.
"""

from __future__ import annotations

from .core import _short_repr

GRADES = {
    "none": "",
    "cinematic-gold": "eq=contrast=1.08:saturation=1.12:gamma=0.98,colorbalance=rs=.06:gs=.02:bs=-.06",
    "clean-studio": "eq=contrast=1.04:saturation=1.05:brightness=0.02,unsharp=5:5:0.6",
    "neon-night": "eq=contrast=1.15:saturation=1.35,colorbalance=rs=-.04:bs=.10",
    "warm-paper": "eq=contrast=0.96:saturation=0.88:gamma=1.04,colorbalance=rs=.08:bs=-.08",
    "mono-doc": "hue=s=0,eq=contrast=1.18",
    "vivid-social": "eq=contrast=1.10:saturation=1.28:brightness=0.01",
    "soft-beauty": "eq=contrast=0.98:saturation=1.08:brightness=0.03,gblur=sigma=0.4",
}

_RAW = [
    ("autoridade-ouro", "Autoridade Ouro", "cinematic-gold", "cinematic-gold", 6, 0.30, "sparse"),
    ("clean-os", "Clean OS", "clean-white", "clean-studio", 8, 0.25, "sparse"),
    ("neon-hud", "Neon HUD", "neon-cyan", "neon-night", 4, 0.38, "dense"),
    ("kinetic-doc", "Kinetic Doc", "bold-yellow", "mono-doc", 5, 0.28, "medium"),
    ("papel-tatil", "Papel Tátil", "minimal-mono", "warm-paper", 9, 0.22, "sparse"),
    ("karaoke-pop", "Karaokê Pop", "karaoke-box", "vivid-social", 4, 0.40, "dense"),
    ("tribunal", "Tribunal", "cinematic-gold", "mono-doc", 10, 0.18, "sparse"),
    ("financas-vivas", "Finanças Vivas", "bold-yellow", "vivid-social", 5, 0.34, "medium"),
    ("seoul-list", "Seoul List", "clean-white", "soft-beauty", 6, 0.30, "medium"),
    ("data-story", "Data Story", "neon-cyan", "clean-studio", 6, 0.26, "medium"),
    ("news-package", "News Package", "clean-white", "clean-studio", 7, 0.20, "sparse"),
    ("holograma", "Holograma", "neon-cyan", "neon-night", 5, 0.36, "dense"),
    ("whiteboard", "Whiteboard", "minimal-mono", "warm-paper", 8, 0.22, "medium"),
    ("produto-hero", "Produto Hero", "bold-yellow", "vivid-social", 4, 0.38, "dense"),
    ("depoimento-suave", "Depoimento Suave", "clean-white", "soft-beauty", 12, 0.24, "sparse"),
    ("urgencia-vermelha", "Urgência", "bold-yellow", "cinematic-gold", 3, 0.42, "dense"),
    ("explicador", "Explicador", "clean-white", "clean-studio", 7, 0.27, "medium"),
    ("pov-montage", "POV Montage", "karaoke-box", "vivid-social", 3, 0.44, "dense"),
    ("dossie", "Dossiê", "minimal-mono", "mono-doc", 9, 0.16, "sparse"),
    ("step-deck", "Step Deck", "cinematic-gold", "clean-studio", 6, 0.28, "medium"),
    ("caption-news", "Caption News", "bold-yellow", "clean-studio", 5, 0.30, "medium"),
    ("resultado", "Resultado", "cinematic-gold", "vivid-social", 5, 0.35, "medium"),
    ("noite-criador", "Noite do Criador", "neon-cyan", "neon-night", 6, 0.33, "medium"),
    ("legado", "Legado", "cinematic-gold", "warm-paper", 11, 0.20, "sparse"),
]

STYLES = {
    slug: {"id": slug, "name": name, "caption_style": caption,
           "grade": grade, "grade_filter": GRADES[grade],
           "punch_in_every": punch, "music_volume": music, "sfx_density": sfx}
    for slug, name, caption, grade, punch, music, sfx in _RAW
}


def get_style(slug: str) -> dict:
    if not isinstance(slug, str) or slug not in STYLES:
        raise ValueError(
            f"unknown style {_short_repr(slug)}; "
            "run `reelforge styles list`")
    # Copy: callers mutating the result must not corrupt the registry.
    return dict(STYLES[slug])
