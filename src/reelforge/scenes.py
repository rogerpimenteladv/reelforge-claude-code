"""Scene library: 768 original, executable scene prompts.

Inspired by the *shape* of curated awesome-lists (motion graphics,
explainers, 3D scenes, games) but generated from ReelForge's own axes —
category x archetype x technique — so every entry is original, carries
production specs (format, duration, palette, camera, QA) and plugs into
the ReelForge pipeline instead of being a dead link. Deterministic:
same library on every machine, searchable from CLI and dashboard.
"""

from __future__ import annotations

import html
import re
import unicodedata

import hashlib
import json
from typing import Any

from .core import _short_repr

CATEGORIES = [
    ("motion-graphics", "Motion graphics", "animated brand/kinetic piece"),
    ("explainer", "Explainer", "teach one idea visually"),
    ("3d-scene", "3D scene", "spatial hero moment"),
    ("game-interactive", "Game & interactive", "playable micro-experience"),
    ("data-story", "Data story", "numbers become narrative"),
    ("product-promo", "Product promo", "sell the object in seconds"),
    ("legal-authority", "Legal authority", "law as the comeback"),
    ("finance", "Finance", "money mechanics made visible"),
    ("education", "Education", "lesson with a visual hook"),
    ("health", "Health & body", "mechanism inside the body"),
    ("history", "History & timeline", "time compressed into motion"),
    ("science", "Science & space", "scale and wonder"),
]
ARCHETYPES = [
    ("hook-reveal", "Hook reveal", "one impossible image in frame 1, then explain it"),
    ("before-after", "Before / after", "split world transforms on the beat"),
    ("countdown", "Countdown pressure", "timer drives every cut"),
    ("zoom-universe", "Zoom universe", "continuous zoom across scales"),
    ("map-journey", "Map journey", "camera travels a route with milestones"),
    ("assembly", "Assembly", "parts fly in and lock into the whole"),
    ("versus", "Versus duel", "two forces collide, one mechanism wins"),
    ("loop", "Perfect loop", "last frame emends into the first"),
]
TECHNIQUES = [
    ("canvas", "Canvas 2D", "single HTML file, requestAnimationFrame, DPR-aware"),
    ("svg-gsap", "SVG + GSAP", "vector shapes, timeline easing, morphing paths"),
    ("threejs", "Three.js", "WebGL scene, ACES tone mapping, orbiting camera"),
    ("glsl", "GLSL shader", "fragment shader field with uniform-driven story beats"),
    ("css", "CSS animation", "transforms and clip-path only, 60fps budget"),
    ("ass-ffmpeg", "ASS + FFmpeg", "libass vector motion burned deterministically"),
    ("blender", "Blender Cycles", "photoreal tier: PBR, HDRI, denoised render"),
    ("webaudio", "Canvas + Web Audio", "sound-reactive visuals, beat-synced cuts"),
]
PALETTES = [
    "black and gold", "deep navy and cyan", "warm paper and ink",
    "neon magenta on charcoal", "forest green and cream",
    "crimson and bone white", "violet dusk gradient", "monochrome silver",
]
CAMERAS = [
    "slow push-in", "orbit arc", "top-down drift", "handheld micro-shake",
    "dolly zoom", "locked-off with internal motion", "whip-pan transitions",
    "parallax layers",
]


def _scene(index: int, category, archetype, technique) -> dict[str, Any]:
    cat_id, cat_name, cat_goal = category
    arch_id, arch_name, arch_goal = archetype
    tech_id, tech_name, tech_spec = technique
    palette = PALETTES[index % len(PALETTES)]
    camera = CAMERAS[(index // 3) % len(CAMERAS)]
    duration = (6, 8, 10, 12, 15)[index % 5]
    fmt = ("9:16 1080x1920", "16:9 1920x1080", "1:1 1080x1080")[index % 3]
    scene_id = f"{cat_id}-{arch_id}-{tech_id}"
    title = f"{cat_name}: {arch_name} ({tech_name})"
    prompt = (
        f"Create a {duration}s {cat_goal} as a {arch_name.lower()} piece using "
        f"{tech_name} ({tech_spec}). Format {fmt}, palette {palette}, camera: "
        f"{camera}. Structure: frame 1 must stop the scroll with the core image; "
        f"one idea per beat; {arch_goal}; end on a clean hold or loop point. "
        f"Deliver runnable code only, no external assets unless licensed and "
        f"listed, text legible with sound off, safe zones respected, and a "
        f"one-line QA note proving duration, resolution and frame rate."
    )
    return {
        "id": scene_id, "index": index, "category": cat_name,
        "archetype": arch_name, "technique": tech_name,
        "title": title, "duration": duration, "format": fmt,
        "palette": palette, "camera": camera, "prompt": prompt,
        "seed": hashlib.sha1(scene_id.encode("utf-8")).hexdigest()[:8],
        "pipeline": "reelforge studio -> scene -> render -> probe/QA",
    }


def scene_library() -> list[dict[str, Any]]:
    scenes, index = [], 0
    for category in CATEGORIES:
        for archetype in ARCHETYPES:
            for technique in TECHNIQUES:
                scenes.append(_scene(index, category, archetype, technique))
                index += 1
    return scenes


def _fold(text: str) -> str:
    """Casefold + strip accents (NFKD): "câmera" and "camera" must
    find each other in scene search."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed
                   if not unicodedata.combining(c))


def search_scenes(term: str) -> list[dict[str, Any]]:
    if not isinstance(term, str) or not term.strip():
        raise ValueError(
            f"scene search term must be a non-empty string: "
            f"{_short_repr(term)}")
    if len(term) > 200:
        raise ValueError(
            f"scene search term too long: {len(term)} chars (cap 200)")
    needle = _fold(term.strip())
    if not needle.strip():
        # A term of only combining marks folds to "" and "" in
        # anything is True: it returned the whole library.
        raise ValueError(
            "scene search term has no searchable characters: "
            f"{_short_repr(term)}")
    return [s for s in scene_library()
            if needle in _fold("\n".join(
                (s["id"], s["title"], s["category"],
                 s["technique"], s["prompt"])))]


def get_scene(scene_id: str) -> dict[str, Any]:
    if not isinstance(scene_id, str):
        raise ValueError(f"scene id must be a string: {_short_repr(scene_id)}")
    for scene in scene_library():
        if scene["id"] == scene_id:
            return scene
    raise ValueError(f"unknown scene {_short_repr(scene_id)}; run `reelforge scenes list`")


def library_stats() -> dict[str, Any]:
    scenes = scene_library()
    return {
        "scenes": len(scenes),
        "categories": len({s["category"] for s in scenes}),
        "archetypes": len({s["archetype"] for s in scenes}),
        "techniques": len({s["technique"] for s in scenes}),
        "original": True,
        "note": "Generated from ReelForge axes; no third-party prompts copied.",
    }


def scene_preview_html(scene: dict[str, Any]) -> str:
    """Executable canvas preview for any library scene (seeded, original)."""
    if not isinstance(scene, dict):
        raise ValueError(
            f"scene must be an object: {_short_repr(scene)}")
    for key in ("title", "palette", "camera", "seed", "duration"):
        if key not in scene:
            raise ValueError(
                f"scene lacks {_short_repr(key)}: {_short_repr(scene)}")
    if isinstance(scene["duration"], bool) \
            or not isinstance(scene["duration"], (int, float)) \
            or not 0 < scene["duration"] <= 3600:
        raise ValueError(f"scene duration invalid: {_short_repr(scene['duration'])}")
    for key, cap in (("title", 200), ("palette", 100), ("camera", 100)):
        if not isinstance(scene[key], str) or len(scene[key]) > cap:
            raise ValueError(
                f"scene {key} must be a string up to {cap} chars")
    for _k in ("title", "palette", "camera"):
        try:
            scene[_k].encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError(f"scene {_k} must be encodable: {error}")
    from .core import require_visible_text, strip_c0
    for _k in ("title", "palette", "camera"):
        require_visible_text(scene[_k], f"scene {_k}")
    title = html.escape(strip_c0(str(scene["title"])))
    palette = html.escape(strip_c0(str(scene["palette"])))
    camera = html.escape(strip_c0(str(scene["camera"])))
    # Seed is interpolated into JS as a number: only 1-16 hex digits
    # (library seeds are 8). int(...,16) alone accepts "-1", "+1",
    # " 1 " and arbitrarily huge values that break the LCG/page.
    # The LCG state is mod 2^31, so reduce in Python: a 16-hex
    # seed interpolated raw loses integer precision in JS and the
    # HUD showed a different seed than the page ran.
    if not isinstance(scene["seed"], str) \
            or not re.fullmatch(r"[0-9a-fA-F]{1,16}", scene["seed"]):
        raise ValueError(
            f"scene seed must be 1-16 hex digits: "
            f"{_short_repr(scene['seed'])}")
    seed = int(scene["seed"], 16) % 2147483648
    # Floor at 1ms: a sub-microsecond duration formatted as
    # 0.000000 in the JS (t/0.000000 -> p=1 instantly, HUD 0.000s).
    duration = max(float(scene["duration"]), 0.001)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>{title} — ReelForge scene preview</title>
<style>html,body{{margin:0;height:100%;background:#05070d;overflow:hidden}}
#hud{{position:fixed;inset:auto 0 5% 0;text-align:center;color:#fff;
font-family:Arial,sans-serif}}#hud b{{color:#ffd700;font-size:30px}}
#hud p{{color:#9fb0d0}}</style></head><body>
<canvas id="c"></canvas>
<div id="hud"><b>{title}</b><p>{palette} · {camera} · {duration:.3f}s · seed {seed:x}</p></div>
<script>
const cv=document.getElementById('c'),ctx=cv.getContext('2d');
let W,H;const DPR=Math.min(devicePixelRatio||1,2);
function rs(){{W=innerWidth;H=innerHeight;cv.width=W*DPR;cv.height=H*DPR;cv.style.width=W+'px';cv.style.height=H+'px';ctx.setTransform(DPR,0,0,DPR,0,0);if(done)frame(performance.now())}}
let seed={seed};
const rnd=()=>{{seed=(seed*1103515245+12345)%2147483648;return seed/2147483648}};
const pts=Array.from({{length:140}},()=>({{x:rnd(),y:rnd(),r:1+rnd()*3,s:.2+rnd()}}));
const t0=performance.now();let done=false;rs();addEventListener('resize',rs);
function frame(now){{
  const t=(now-t0)/1000,p=Math.min(t/{duration:.6f},1);
  ctx.fillStyle='#05070d';ctx.fillRect(0,0,W,H);
  const cx=W/2,cy=H*0.42,R=Math.min(W,H)*(0.10+0.20*(1-Math.pow(1-p,3)));
  const g=ctx.createRadialGradient(cx,cy,0,cx,cy,R*2.2);
  g.addColorStop(0,'rgba(255,215,0,.95)');g.addColorStop(.45,'rgba(255,157,0,.35)');
  g.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=g;
  ctx.beginPath();ctx.arc(cx,cy,R*2.2,0,7);ctx.fill();
  ctx.strokeStyle='#ffd700';ctx.lineWidth=3;
  ctx.beginPath();ctx.arc(cx,cy,R,t*.7,t*.7+4.4);ctx.stroke();
  ctx.strokeStyle='#00e5ff';ctx.beginPath();ctx.arc(cx,cy,R*1.35,-t*.5,-t*.5+3.4);ctx.stroke();
  for(const q of pts){{const y=((q.y+t*0.02*q.s)%1)*H;
    ctx.fillStyle='rgba(255,215,0,.8)';ctx.beginPath();
    ctx.arc(q.x*W,y,q.r,0,7);ctx.fill();}}
  ctx.fillStyle='#ffd700';ctx.fillRect(0,H-6,W*p,6);
  if(p<1)requestAnimationFrame(frame);else done=true;
}}
requestAnimationFrame(frame);
</script></body></html>
"""


def export_library(path: str) -> int:
    if not path:
        raise ValueError("scenes export needs -o/--output")
    from .core import atomic_write_text, validate_output_extension
    validate_output_extension(path, {".json"}, label="scenes export output")
    scenes = scene_library()
    atomic_write_text(
        json.dumps({"stats": library_stats(), "scenes": scenes},
                   ensure_ascii=False, allow_nan=False) + "\n", path)
    return len(scenes)
