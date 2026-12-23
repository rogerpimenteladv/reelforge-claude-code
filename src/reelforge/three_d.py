"""3D scene generators: Three.js (browser/WebGL) and Blender (photoreal).

Two honest tiers:
* ``three`` — an HTML scene (Three.js from CDN; needs network on first open) (gold particles, orbiting title,
  product pedestal) you can screen-record or render headlessly. Fast,
  stylized, zero install beyond a browser.
* ``blender`` — a Blender Python script with Cycles, HDRI-ready lighting,
  PBR materials and a cinematic camera move. This is the photoreal tier;
  realism then depends on your models/textures/HDRI and GPU, which the
  generated shot list calls out explicitly instead of promising magic.
"""

from __future__ import annotations

import html
import math
import json
import re
from typing import Any


def _check_title(title: object) -> None:
    from .core import has_visible_text
    if not isinstance(title, str) or not has_visible_text(title) \
            or len(title) > 200:
        raise ValueError(
            "3d title must be a non-empty string up to 200 chars")
    try:
        title.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"3d title must be encodable: {error}")


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False


def three_scene_html(title: str, subtitle: str = "", *, accent: str = "#ffd700",
                     duration: float = 6.0) -> str:
    """Three.js hero scene (import map + module script; loads Three.js

    from the unpkg CDN, so first open needs network — not self-contained)."""
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
            or not _finite(duration) or not 0 < duration <= 3600:
        raise ValueError("3d duration must be finite and within (0, 3600]")
    _check_title(title)
    if not isinstance(subtitle, str) or len(subtitle) > 200:
        raise ValueError("3d subtitle must be a string up to 200 chars")
    try:
        subtitle.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"3d subtitle must be encodable: {error}")
    if not isinstance(accent, str):
        raise ValueError(f"accent must be a #rrggbb colour: {accent!r}")
    def _script_json(text: str) -> str:
        return (json.dumps(text).replace("<", "\\u003c")
                .replace(">", "\\u003e").replace("&", "\\u0026")
                .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))

    from .core import strip_c0
    title, subtitle = strip_c0(title), strip_c0(subtitle)
    safe_title = _script_json(title)
    safe_sub = _script_json(subtitle)
    # Only #rgb / #rrggbb are CSS hex colours here; #12345 (5 digits)
    # is invalid and must not reach the stylesheet.
    if not re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", accent):
        raise ValueError(
            f"accent must be a #rgb or #rrggbb colour: {accent!r}")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<!-- WARNING: this generated page loads Three.js from the unpkg CDN
     (three@0.160.0) when opened: opening it contacts unpkg.com and
     executes that remote JavaScript. It is the one ReelForge
     artifact that is not self-contained; do not open it offline or
     where that network contact is unwanted. -->
<title>{html.escape(title)} — ReelForge 3D</title>
<style>html,body{{margin:0;height:100%;background:#05070d;overflow:hidden}}
#hud{{position:fixed;inset:auto 0 6% 0;text-align:center;color:#fff;
font-family:Arial,sans-serif;pointer-events:none;box-sizing:border-box;
padding:0 5vw;max-height:42vh;overflow:hidden}}
#hud h1{{font-size:clamp(28px,9vw,64px);line-height:1.05;margin:0;
color:{accent};letter-spacing:.04em;text-shadow:0 4px 30px #000;
overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;
-webkit-box-orient:vertical;overflow:hidden;max-height:3.15em}}
#hud p{{font-size:clamp(16px,4vw,26px);line-height:1.2;color:#cfd8ee;
overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;
-webkit-box-orient:vertical;overflow:hidden;max-height:2.4em}}</style>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' https://unpkg.com/three@0.160.0/; style-src 'unsafe-inline'; img-src data:; connect-src https://unpkg.com/three@0.160.0/">
<script type="importmap">{{"imports":{{
"three":"https://unpkg.com/three@0.160.0/build/three.module.js"}},
"integrity":{{"https://unpkg.com/three@0.160.0/build/three.module.js":
"sha384-61S/Nu32S3E5+n+KpCOTb2eRYps6fVKm+9Gz1QBvSePFthb46f063Aa/qe/lykFZ"}}}}</script>
</head><body>
<div id="netwarn" style="position:fixed;inset:0 auto auto 0;z-index:9;background:#3a2b00;color:#ffd700;font-family:Arial,sans-serif;font-size:13px;padding:6px 10px">Aviso: esta página carrega o Three.js da CDN unpkg.com ao abrir (contato de rede + JS remoto). Warning: opening this page loads Three.js from the unpkg CDN.</div>
<div id="hud"><h1 id="t"></h1><p id="s"></p></div>
<script type="module">
import * as THREE from 'three';
document.getElementById('t').textContent = {safe_title};
document.getElementById('s').textContent = {safe_sub};
const DURATION = {duration};
const renderer = new THREE.WebGLRenderer({{antialias:true, preserveDrawingBuffer:true}});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x05070d, 0.045);
const camera = new THREE.PerspectiveCamera(42, innerWidth/innerHeight, .1, 100);
// Pedestal + hero object (swap the torus knot for your GLTF model).
const gold = new THREE.MeshPhysicalMaterial({{color:{json.dumps(accent)},
  metalness:1, roughness:.18, clearcoat:.6}});
const hero = new THREE.Mesh(new THREE.TorusKnotGeometry(1.15,.34,220,36), gold);
hero.position.y = 1.7; scene.add(hero);
const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(1.7,2.0,.5,64),
  new THREE.MeshStandardMaterial({{color:0x0b1020, metalness:.7, roughness:.35}}));
pedestal.position.y = .1; scene.add(pedestal);
const floor = new THREE.Mesh(new THREE.CircleGeometry(14,64),
  new THREE.MeshStandardMaterial({{color:0x070b16, metalness:.4, roughness:.6}}));
floor.rotation.x = -Math.PI/2; floor.position.y = -.16; scene.add(floor);
// Gold particle field. Seeded LCG (Math.imul keeps the multiply in
// exact 32-bit integer arithmetic; a plain * loses low bits past
// 2^53 and the sequence degenerates) so every render of the same
// scene has the same particles instead of reshuffling them.
let _seed = 0x2f6e2b1;
const rnd = () => {{ _seed = (Math.imul(_seed, 1664525) + 1013904223) >>> 0;
  return _seed / 4294967296; }};
const N = 1600, pos = new Float32Array(N*3);
for (let i=0;i<N;i++){{const r=3+rnd()*9,a=rnd()*Math.PI*2;
  pos[i*3]=Math.cos(a)*r; pos[i*3+1]=rnd()*6; pos[i*3+2]=Math.sin(a)*r;}}
const geo = new THREE.BufferGeometry();
geo.setAttribute('position', new THREE.BufferAttribute(pos,3));
scene.add(new THREE.Points(geo, new THREE.PointsMaterial(
  {{color:{json.dumps(accent)}, size:.035, transparent:true, opacity:.85}})));
// Cinematic three-point lighting.
const key = new THREE.SpotLight(0xffffff, 220, 40, .5, .45);
key.position.set(6,9,7); scene.add(key);
const rim = new THREE.PointLight(0x00e5ff, 60, 30); rim.position.set(-7,4,-6);
scene.add(rim);
scene.add(new THREE.AmbientLight(0x334466, 1.2));
const clock = new THREE.Clock();
function frame(){{
  const t = clock.getElapsedTime();
  const p = Math.min(t / DURATION, 1);
  const ease = 1 - Math.pow(1-p, 3);
  const angle = -0.9 + ease * 1.8;
  const radius = 11 - ease * 4.2;
  camera.position.set(Math.sin(angle)*radius, 2.4 + ease*1.1, Math.cos(angle)*radius);
  camera.lookAt(0, 1.55, 0);
  hero.rotation.y = t * .55; hero.rotation.x = Math.sin(t*.7)*.18;
  hero.position.y = 1.7 + Math.sin(t*1.4)*.08;
  renderer.render(scene, camera);
  if (p < 1) requestAnimationFrame(frame);
}}
frame();
addEventListener('resize', ()=>{{camera.aspect=innerWidth/innerHeight;
  camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight);}});
</script></body></html>
"""


def _optional_path(label: str, value: str | None) -> str:
    """None means "no asset" exactly like "" — normalized once here
    so MODEL=None / "model": null never leak into outputs; any
    other non-string is a clear type error naming the field."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label} path must be a string: {value!r}")
    if len(value) > 4096:
        raise ValueError(
            f"{label} path too long: {len(value)} chars (cap 4096)")
    from .core import _require_encodable
    _require_encodable(value, f"3d {label} path")
    return value


def _validate_model_extension(model_path: str) -> None:
    """Only formats the Blender script actually imports; anything else
    (.stl, .blend) used to fall into the OBJ importer and fail cryptic."""
    if model_path and not model_path.lower().endswith(
            (".glb", ".gltf", ".fbx", ".obj")):
        raise ValueError(
            f"3d model must be .glb/.gltf/.fbx/.obj: {model_path!r}; "
            "re-export it in one of those formats")


def _validate_hdri_extension(hdri_path: str) -> None:
    """HDRI must be an image Blender can load; a .mp4 used to pass
    and only fail deep inside Blender."""
    if hdri_path and not hdri_path.lower().endswith(
            (".exr", ".hdr", ".png", ".jpg", ".jpeg", ".tif", ".tiff")):
        raise ValueError(
            f"3d hdri must be .exr/.hdr/.png/.jpg/.jpeg/.tif/.tiff: "
            f"{hdri_path!r}")


class _ExternalRefError(ValueError):
    """A checked external reference was refused (vs. unparseable)."""


# MTL texture statements whose value is "[options] filename": the
# filename is the LAST token (e.g. "map_Kd -s 1 1 1 -o 0 0 0 tex.png").
_MTL_MAP_KEYS = frozenset({
    "map_kd", "map_ka", "map_ks", "map_ke", "map_ns", "map_d",
    "map_bump", "bump", "disp", "refl", "decal",
    # Blender's MTL importer also reads these file statements
    # (PBR normal/roughness/metallic/emissive maps): "norm" does
    # not start with map_ and escaped the check entirely.
    "norm", "map_pr", "map_pm", "map_ps", "map_rma", "map_orm",
    "map_aniso", "map_anisor", "map_clearcoat", "map_sheen",
})
# MTL texture options with their argument counts; anything else
# before the filename is refused (fail-closed), so a filename
# with spaces cannot hide traversal in an earlier token while
# the last token looks clean.
_MTL_OPTION_ARGS = {
    "-blendu": 1, "-blendv": 1, "-boost": 1, "-mm": 2,
    "-o": 3, "-s": 3, "-t": 3, "-texres": 1, "-clamp": 1,
    "-bm": 1, "-imfchan": 1, "-type": 1, "-cc": 1,
}


def _check_external_ref(uri: str) -> str | None:
    """Validate one buffer/texture/material reference.

    Returns the decoded relative path (forward slashes), or None
    for an embedded ``data:`` URI. Percent-escapes are decoded
    repeatedly (max 3 rounds, until stable) BEFORE checking, so
    ``%2e%2e%2f``, ``..%5c`` and ``%68%74%74%70%3a//`` cannot
    smuggle traversal or a scheme past the check. Any scheme
    (``http:``, ``file:``, ``ftp:``...) other than a literal
    ``data:`` is refused, as are absolute paths, ``//``/UNC
    prefixes, drive letters (``C:``/``C:/``), any other colon
    (Windows ADS), control chars, and a ``..`` component in ANY
    position (including Windows trailing-dot/space spellings
    like ``.. ``).
    """
    raw = uri.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1].strip()
    if not raw:
        return None
    if len(raw) > 4096:
        raise _ExternalRefError(
            f"3d model references an external file outside "
            f"its folder: {uri[:80]!r}... (reference too long); "
            f"keep buffers/textures beside the model with "
            f"relative paths")
    if raw.lower().startswith("data:"):
        return None
    from urllib.parse import unquote
    decoded = raw
    for _ in range(3):
        nxt = unquote(decoded)
        if nxt == decoded:
            break
        decoded = nxt
    normalized = decoded.replace("\\", "/")
    bad = (
        any(ord(char) < 32 or ord(char) == 127 for char in decoded)
        # Absolute (/x, \x), protocol-relative/UNC (//, \\ after
        # normalization) and rooted paths all start with "/".
        or normalized.startswith("/")
        # Any scheme, drive letter or ADS colon. (data: returned
        # above; an ENCODED data: lands here and is refused.)
        or ":" in normalized
        or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", normalized)
        or any(re.fullmatch(r"\.\.[\s.]*", part.strip())
               for part in normalized.split("/"))
    )
    if bad:
        raise _ExternalRefError(
            f"3d model references an external file outside "
            f"its folder: {uri!r}; keep buffers/textures "
            f"beside the model with relative paths")
    return normalized


def _check_local_ref_file(base, normalized: str, uri: str):
    """Refuse an EXISTING referenced file reached through a
    symlink/junction or that is not a regular file (FIFO/device/
    directory would block or divert Blender's read). A missing
    reference is left for Blender to report. Returns the path."""
    from pathlib import Path as _P
    import stat as _stat
    from .core import symlinked_components
    candidate = _P(base) / normalized
    if symlinked_components(str(candidate)):
        raise _ExternalRefError(
            f"3d model references a symlink/junction, not "
            f"followed: {uri!r}; keep the real file beside "
            f"the model")
    try:
        info = candidate.lstat()
    except OSError:
        return candidate
    if not _stat.S_ISREG(info.st_mode):
        raise _ExternalRefError(
            f"3d model references a non-regular file: {uri!r}; "
            f"keep buffers/textures beside the model as "
            f"regular files")
    return candidate


def _obj_mtl_refs(text: str, *, allow_mtllib: bool):
    """Yield (kind, value) for mtllib / texture-map statements."""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2:
            continue
        key, value = parts[0].lower(), parts[1].strip()
        if allow_mtllib and key == "mtllib":
            # mtllib may name several libraries, space-separated.
            # A quoted name with a space (mtllib "../my lib.mtl")
            # split into tokens with no exact ".." component, so
            # traversal passed and the quoted candidate never
            # existed to be read for texture refs. Validate the
            # whole remainder as one reference too (fail-closed:
            # a space in a legit multi-library line makes the
            # remainder a non-existent path, which the caller
            # only refuses when it carries traversal/absolute/
            # scheme characters -- see _check_external_ref).
            if '"' in value or "'" in value:
                yield "mtllib", value.strip("\"'")
            for token in value.split():
                yield "mtllib", token.strip("\"'")
        elif key in _MTL_MAP_KEYS or key.startswith("map_"):
            tokens = value.split()
            # Consume only known options (with their arguments);
            # the remainder is the filename, spaces included, and
            # is validated whole. An unknown option token stays
            # in the remainder and fails the external-ref check
            # if it carries traversal/absolute/scheme characters.
            index = 0
            while index < len(tokens) \
                    and tokens[index].lower() in _MTL_OPTION_ARGS:
                index += 1 + _MTL_OPTION_ARGS[tokens[index].lower()]
            remainder = " ".join(tokens[index:])
            if remainder:
                yield "map", remainder


# FBX texture paths live in printable strings (binary node
# properties or ASCII text), never in the float/array payload, so
# scan extracted strings only: a raw byte scan for b"\\\\" would
# false-positive on compressed/binary geometry. Conservative
# patterns: drive-absolute, UNC/extended-length, /Users//home
# absolutes, plus ../ traversal, drive-relative, ~/ and other
# Unix roots when they name a texture file.
_FBX_TEXTURE_EXT = rb"(?:png|jpe?g|tga|bmp|tiff?|exr|hdr|dds|psd|webp|ktx2|avif)"
# A separator may be doubled in ASCII FBX ("C:\\Users\\tex.png").
_FBX_SEP = rb"(?:\\\\|[\\/])"
# Bytes >= 0x80 are segment characters: a UTF-8 path segment
# ("sécret", "秘密") is lead/continuation bytes, and UTF-16 runs
# are decoded to UTF-8 below, so both spellings land here. An
# ASCII-only class let every non-ASCII traversal/UNC path pass.
_FBX_SEGMENT = rb"[A-Za-z0-9._~ \-\x80-\xff]{1,128}"
# Bounded segment tail ending in a texture filename: an
# unbounded "[^\\s]*?\\.png" tail backtracks quadratically on
# a run of "../" with no texture extension.
_FBX_TEXTURE_TAIL = (
    rb"(?:" + _FBX_SEGMENT + _FBX_SEP + rb"){0,8}"
    + _FBX_SEGMENT + rb"\." + _FBX_TEXTURE_EXT
    + rb"(?![A-Za-z0-9])")
_FBX_ABS_PATH_RE = re.compile(
    # Drive-absolute needs plausible segments and a second
    # separator (or a texture filename at the root): a bare
    # "X:\\Y" occurs by chance in printable runs of binary
    # geometry data and must not refuse a clean FBX.
    rb"(?<![A-Za-z0-9])[A-Za-z]:" + _FBX_SEP
    + rb"(?:" + _FBX_SEGMENT + _FBX_SEP + rb")+"
    + _FBX_SEGMENT
    + rb"|(?<![A-Za-z0-9])[A-Za-z]:" + _FBX_SEP
    + _FBX_SEGMENT + rb"\." + _FBX_TEXTURE_EXT
    + rb"(?![A-Za-z0-9])"
    rb"|\\\\" + _FBX_SEGMENT + _FBX_SEP + _FBX_SEGMENT
    + rb"|\\\\\?\\"
    rb"|(?<![A-Za-z0-9_-])/(?:Users|home)/"
    + _FBX_SEGMENT + rb"(?:/" + _FBX_SEGMENT + rb")*",
    re.IGNORECASE)
# Traversal / drive-relative / Unix-root / ~/ patterns only
# matter when they name a texture file; gating them on a texture
# extension in the string keeps a run of "../" (no extension)
# from costing seconds of regex backtracking.
_FBX_TEXTURE_PATH_RE = re.compile(
    rb"(?<![A-Za-z0-9.])\.\.[\\/]" + _FBX_TEXTURE_TAIL
    # Drive-relative: "C:tex.png" and "C:seg\tex.png" both resolve
    # against that drive's current directory, outside the model
    # folder; the separator form used to pass.
    + rb"|(?<![A-Za-z0-9])[A-Za-z]:" + _FBX_SEGMENT + rb"\."
    + _FBX_TEXTURE_EXT + rb"(?![A-Za-z0-9])"
    + rb"|(?<![A-Za-z0-9])[A-Za-z]:"
    + rb"(?:" + _FBX_SEGMENT + _FBX_SEP + rb")+"
    + _FBX_SEGMENT + rb"\." + _FBX_TEXTURE_EXT
    + rb"(?![A-Za-z0-9])"
    rb"|(?<![A-Za-z0-9_-])/(?:etc|private|tmp|var|opt|usr|root)"
    rb"/" + _FBX_TEXTURE_TAIL
    + rb"|(?<![A-Za-z0-9_-])~/" + _FBX_TEXTURE_TAIL,
    re.IGNORECASE)
_FBX_TEXTURE_EXTS = (b".png", b".jpg", b".jpeg", b".tga", b".bmp",
                     b".tif", b".tiff", b".exr", b".hdr", b".dds",
                     b".psd", b".webp", b".ktx2", b".avif")


# Every refused UTF-16 path contains one of these anchors: a
# texture extension, a UNC/drive separator, or a Unix home root.
_FBX_UTF16_ANCHORS = tuple(
    ext.decode("ascii") for ext in _FBX_TEXTURE_EXTS) + (
    "\\\\", ":\\", ":/", "/Users/", "/home/")


def _fbx_utf16_anchored_runs(data: bytes) -> list[bytes]:
    """UTF-16 windows around path anchors, decoded to UTF-8.

    A generic wide-run regex cannot be used: a CJK unit's bytes
    look like two ASCII bytes, so a run starting in preceding
    ASCII padding consumes the real string misaligned and the
    path is never extracted. Anchoring on the UTF-16 spelling of
    an extension/separator fixes the alignment; expansion then
    walks whole units while they are plausible path characters.
    """
    runs: list[bytes] = []
    seen: set[bytes] = set()
    _wide = rb"[\x01-\x06\x09\x0e\x10\x11\x30\x34-\xdf]"
    for encoding, unit in (
            ("utf-16le",
             rb"(?:[\x20-\x7e\xa0-\xff]\x00|[\x00-\xff]" + _wide + rb")"),
            ("utf-16be",
             rb"(?:\x00[\x20-\x7e\xa0-\xff]|" + _wide + rb"[\x00-\xff])")):
        anchor_re = re.compile(
            b"|".join(re.escape(anchor.encode(encoding))
                      for anchor in _FBX_UTF16_ANCHORS),
            re.IGNORECASE)
        left_re = re.compile(unit + rb"{1,1280}\Z")
        right_re = re.compile(unit + rb"{1,1280}")
        covered_until = [0, 0]  # per alignment parity
        for match in anchor_re.finditer(data):
            start, end = match.span()
            if start < covered_until[start % 2]:
                continue
            slice_start = start - 2560 if start >= 2560 else start % 2
            left = left_re.search(data[slice_start:start])
            window_start = slice_start + left.start() if left else start
            right = right_re.match(data, end)
            window_end = right.end() if right else end
            covered_until[start % 2] = window_end
            decoded = data[window_start:window_end] \
                .decode(encoding, errors="replace") \
                .encode("utf-8", errors="replace")
            if decoded not in seen:
                seen.add(decoded)
                runs.append(decoded)
    return runs



# Deep/long traversal forms the capped regex tail cannot see:
# more than 8 segments, or a segment over 128 chars, escaped
# _FBX_TEXTURE_TAIL entirely. This scan is anchored on the
# dangerous prefix and walks segment by segment (deterministic:
# segment chars exclude separators), with visited segment starts
# memoized so repeated "../" runs stay linear, and it only
# refuses when the walk actually lands on a texture filename.
_FBX_DEEP_ANCHOR_RE = re.compile(
    rb"(?<![A-Za-z0-9.])\.\.[\\/]"
    rb"|(?<![A-Za-z0-9])[A-Za-z]:(?![\\/])"
    rb"|(?<![A-Za-z0-9_-])/(?:etc|private|tmp|var|opt|usr|root)/"
    rb"|(?<![A-Za-z0-9_-])~/",
    re.IGNORECASE)
_FBX_SEGMENT_RUN_RE = re.compile(rb"[A-Za-z0-9._~ \-\x80-\xff]+")


def _fbx_deep_texture_path(run: bytes) -> bool:
    visited: set[int] = set()
    for anchor in _FBX_DEEP_ANCHOR_RE.finditer(run):
        pos = anchor.end()
        starts = []
        while pos not in visited:
            starts.append(pos)
            segment = _FBX_SEGMENT_RUN_RE.match(run, pos)
            if segment is None:
                break
            name = segment.group().strip().lower()
            if any(name.endswith(ext) and len(name) > len(ext)
                   for ext in _FBX_TEXTURE_EXTS):
                return True
            pos = segment.end()
            # One separator, or the doubled ASCII-FBX spelling.
            if run[pos:pos + 2] == b"\\\\":
                pos += 2
            elif run[pos:pos + 1] in (b"/", b"\\"):
                pos += 1
            else:
                break
        visited.update(starts)
    return False


def _fbx_embedded_absolute_path(data: bytes) -> bool:
    # UTF-8/ASCII runs: valid multi-byte sequences stay in the run
    # so a non-ASCII segment does not split the path into harmless
    # pieces, while stray high bytes in binary geometry break the
    # run instead of posing as segment characters (a raw
    # [\x80-\xff] class made random data match "Y:/<garbage>/...").
    runs = [match.group() for match in re.finditer(
        rb"(?:[\x20-\x7e]"
        rb"|[\xc2-\xdf][\x80-\xbf]"
        rb"|\xe0[\xa0-\xbf][\x80-\xbf]"
        rb"|[\xe1-\xec][\x80-\xbf]{2}"
        rb"|\xed[\x80-\x9f][\x80-\xbf]"
        rb"|[\xee-\xef][\x80-\xbf]{2}"
        rb"|\xf0[\x90-\xbf][\x80-\xbf]{2}"
        rb"|[\xf1-\xf3][\x80-\xbf]{3}"
        rb"|\xf4[\x80-\x8f][\x80-\xbf]{2}){4,}", data)]
    # Some exporters store wide strings: scan UTF-16LE/BE too,
    # decoding to UTF-8 (not ASCII-with-replacement, which turned
    # "sérver" into "s?rver" and broke the segment match).
    for pattern, encoding in (
            (rb"(?:[\x20-\x7e\xa0-\xff]\x00){4,}", "utf-16le"),
            (rb"(?:\x00[\x20-\x7e\xa0-\xff]){4,}", "utf-16be")):
        for match in re.finditer(pattern, data):
            runs.append(match.group()
                        .decode(encoding, errors="replace")
                        .encode("utf-8", errors="replace"))
    runs.extend(_fbx_utf16_anchored_runs(data))
    for run in runs:
        if _FBX_ABS_PATH_RE.search(run):
            return True
        lowered = run.lower()
        if any(ext in lowered for ext in _FBX_TEXTURE_EXTS) \
                and (_FBX_TEXTURE_PATH_RE.search(run)
                     or _fbx_deep_texture_path(run)):
            return True
    return False


_OBJ_TEXT_CAP = 8_000_000


def _read_text_fail_closed(path, cap: int = _OBJ_TEXT_CAP) -> str:
    """Read a whole text model file or refuse: validating only a
    prefix is fail-open because Blender imports the whole file."""
    with path.open(encoding="utf-8", errors="replace") as handle:
        text = handle.read(cap + 1)
    if len(text) > cap:
        raise _ExternalRefError(
            f"3d model file {str(path)!r} is too large to check "
            f"for external references (over {cap} characters); "
            "split or re-export it smaller so every mtllib/map "
            "reference can be validated")
    return text


def _check_gltf_doc_refs(parent, doc) -> None:
    if not isinstance(doc, dict):
        raise ValueError("glTF root is not an object")
    for section in ("buffers", "images"):
        for item in doc.get(section, []) or []:
            if isinstance(item, dict) and item.get("uri"):
                uri = str(item["uri"])
                rel = _check_external_ref(uri)
                if rel is not None:
                    _check_local_ref_file(parent, rel, uri)


def _validate_model_external_refs(model_path: str) -> None:
    """A .gltf/.obj can reference buffers/textures by URI: an
    absolute, scheme or ../ URI would make Blender read outside
    the model folder (or contact the network) without consent.
    An .obj's local .mtl is read and its texture maps checked the
    same way; OBJ/MTL files too large to check whole (>8MB of
    text) are refused rather than prefix-validated (Blender reads
    the whole file, so a reference past a prefix cap would slip
    through unchecked). A .glb's JSON chunk is parsed and its
    buffer/image URIs checked like a .gltf's; a malformed GLB
    header/chunk is refused (fail-closed). An .fbx embeds texture paths as
    strings: the whole file is scanned in chunks (UTF-8 and
    UTF-16 strings only) and absolute/UNC/traversal
    texture paths refused. That FBX scan is a conservative
    heuristic, not a full FBX parse: compressed or obfuscated
    strings are not proven absent, and a clean scan is not a
    guarantee the FBX references nothing external.
    A missing model is allowed (script generation); Blender
    reports it at import time."""
    if not model_path:
        return
    # Refuse links BEFORE is_file()/any read: stat-ing or reading
    # through a symlink/junction (incl. to UNC) is the escape.
    from .core import symlinked_components
    if symlinked_components(model_path):
        raise ValueError(
            f"3d model is a symlink/junction, not followed: "
            f"{model_path}; pass the real file")
    from pathlib import Path as _P
    import stat as _stat
    _p = _P(model_path)
    try:
        _info = _p.lstat()
    except OSError:
        return
    if not _stat.S_ISREG(_info.st_mode):
        raise ValueError(
            f"3d model is not a regular file: {model_path!r}; "
            f"pass the real model file")
    _lower = model_path.lower()
    try:
        if _lower.endswith(".gltf"):
            import json as _json
            with _p.open("rb") as _handle:
                _doc = _json.loads(
                    _handle.read(16_000_000).decode("utf-8"))
            _check_gltf_doc_refs(_p.parent, _doc)
        elif _lower.endswith(".glb"):
            # GLB = 12-byte header (magic glTF, version, length)
            # + chunks; the first chunk must be JSON. Its
            # buffers/images may still carry external URIs that
            # Blender resolves, so check them like a .gltf.
            # Anything malformed refuses (fail-closed).
            import json as _json
            import struct as _struct
            with _p.open("rb") as _handle:
                _header = _handle.read(20)
                if len(_header) < 20 or _header[:4] != b"glTF":
                    raise ValueError("GLB header is malformed")
                _version, _total, _chunk_len = _struct.unpack(
                    "<III", _header[4:16])
                if _version != 2 or _header[16:20] != b"JSON" \
                        or _chunk_len > 16_000_000 \
                        or _total < 20 + _chunk_len:
                    raise ValueError("GLB JSON chunk is malformed")
                _raw = _handle.read(_chunk_len)
            if len(_raw) != _chunk_len:
                raise ValueError("GLB JSON chunk is truncated")
            _doc = _json.loads(_raw.decode("utf-8"))
            _check_gltf_doc_refs(_p.parent, _doc)
        elif _lower.endswith(".obj"):
            _text = _read_text_fail_closed(_p)
            for _kind, _value in _obj_mtl_refs(
                    _text, allow_mtllib=True):
                _rel = _check_external_ref(_value)
                if _rel is None:
                    continue
                _candidate = _check_local_ref_file(
                    _p.parent, _rel, _value)
                if _kind != "mtllib":
                    continue
                # Simple relative .mtl that exists: read it
                # (bounded) and check every texture map inside.
                # Link/non-regular already refused above; an
                # unreadable existing .mtl refuses here instead
                # of letting Blender read it unchecked.
                try:
                    _exists = _candidate.lstat()
                except OSError:
                    continue
                if not _stat.S_ISREG(_exists.st_mode):
                    continue
                try:
                    _mtl_text = _read_text_fail_closed(_candidate)
                except _ExternalRefError:
                    raise
                except OSError as _error:
                    raise _ExternalRefError(
                        f"3d model material library could not "
                        f"be checked: {_value!r} ({_error}); "
                        f"keep a readable .mtl beside the model")
                for _map_kind, _map_value in _obj_mtl_refs(
                        _mtl_text, allow_mtllib=False):
                    _map_rel = _check_external_ref(_map_value)
                    if _map_rel is not None:
                        _check_local_ref_file(
                            _candidate.parent, _map_rel, _map_value)
        elif _lower.endswith(".fbx"):
            # Scan the WHOLE file in chunks with overlap: a 16MB
            # prefix scan let padding push an absolute texture
            # path past the cap (fail-open, same class as the OBJ
            # prefix fix). Overlap covers a path split across
            # chunk boundaries.
            _found = False
            _tail = b""
            with _p.open("rb") as _handle:
                while True:
                    _chunk = _handle.read(4_000_000)
                    if not _chunk:
                        break
                    if _fbx_embedded_absolute_path(_tail + _chunk):
                        _found = True
                        break
                    _tail = _chunk[-65536:]
            if _found:
                raise _ExternalRefError(
                    f"3d model references an external file "
                    f"outside its folder: {model_path!r} embeds "
                    f"an absolute/UNC texture path; re-export "
                    f"the FBX with relative texture paths and "
                    f"keep textures beside the model")
    except _ExternalRefError:
        raise
    except (OSError, ValueError, UnicodeDecodeError,
            RecursionError):
        raise ValueError(
            f"3d model external references could not be checked: "
            f"{model_path!r}; re-export the model and retry")

def blender_script(title: str, *, model_path: str | None = "",
                   hdri_path: str | None = "",
                   frames: int = 180, fps: int = 30,
                   width: int = 1080, height: int = 1920) -> str:
    """Blender Python: Cycles product/hero shot with cinematic camera."""
    _check_title(title)
    from .core import strip_c0
    title = strip_c0(title)
    model_path = _optional_path("model", model_path)
    hdri_path = _optional_path("hdri", hdri_path)
    for label, value in (("model", model_path), ("hdri", hdri_path)):
        if value:
            from .core import validate_local_path
            validate_local_path(value, label=f"3d {label}")
    _validate_model_extension(model_path)
    _validate_hdri_extension(hdri_path)
    # Blender FOLLOWS links when importing: a linked model/hdri
    # (incl. to UNC) must refuse here, BEFORE the external-refs
    # check stats/reads through the link, not warn "not followed".
    from .core import symlinked_components as _linked_asset
    for _label, _value in (("model", model_path), ("hdri", hdri_path)):
        if _value and _linked_asset(_value):
            raise ValueError(
                f"3d {_label} is a symlink/junction, not followed: "
                f"{_value}; pass the real file")
    _validate_model_external_refs(model_path)
    for name, value, low, high in (("frames", frames, 2, 1_000_000),
                                   ("fps", fps, 1, 240),
                                   ("width", width, 16, 8192),
                                   ("height", height, 16, 8192)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or not low <= value <= high:
            raise ValueError(f"{name} must be an integer {low}-{high}: {value!r}")
    return f'''"""ReelForge Blender hero shot.

Run headless (Windows or Mac):
  blender -b -P blender_scene.py -- --render
Photoreal tier: supply a real model (GLTF/FBX/OBJ), PBR textures and an
HDRI for reflections. Without them you get the gold placeholder hero.
"""
import bpy, math, os, sys
import stat
from mathutils import Vector

TITLE = {title!r}
MODEL = {model_path!r}      # e.g. "assets/product.glb"
HDRI = {hdri_path!r}        # e.g. "assets/studio.exr"
FRAMES, FPS = {frames}, {fps}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 256
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = {width}, {height}
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, FRAMES
scene.view_settings.view_transform = "Filmic"

# World / HDRI lighting
world = bpy.data.worlds.new("World"); scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[1].default_value = 0.6
if HDRI:
    tex = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    tex.image = bpy.data.images.load(HDRI)
    world.node_tree.links.new(tex.outputs["Color"], bg.inputs["Color"])

def material(name, color, metallic=0.0, roughness=0.35):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat

gold = material("ReelForgeGold", (1.0, 0.72, 0.05), metallic=1.0, roughness=0.18)
dark = material("ReelForgeDark", (0.015, 0.02, 0.04), metallic=0.6, roughness=0.4)

if MODEL:
    if MODEL.lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=MODEL)
    elif MODEL.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=MODEL)
    else:
        # Blender 4.0 removed import_scene.obj; wm.obj_import is
        # the current operator (fallback keeps 3.x working).
        # bpy.ops is dynamic: getattr returns a truthy wrapper even
        # for missing operators, so branch on the Blender version.
        if bpy.app.version >= (4, 0, 0):
            bpy.ops.wm.obj_import(filepath=MODEL)
        else:
            bpy.ops.import_scene.obj(filepath=MODEL)
    if not bpy.context.selected_objects:
        raise RuntimeError(
            "model import produced no selected objects: " + MODEL
            + "; check the model file (empty scene or unsupported "
            "format) and re-export it")
    # Parent EVERY imported root to one Empty and animate the Empty:
    # animating selected_objects[0] alone moved one part of a
    # multi-object model (body without head, wheels without car)
    # and left the rest behind at the origin.
    hero = bpy.data.objects.new("ReelForgeHero", None)
    hero.empty_display_type = "PLAIN_AXES"
    scene.collection.objects.link(hero)
    for _obj in list(bpy.context.selected_objects):
        if _obj.parent is None:
            _obj.parent = hero
            # Hero is still at the identity transform here, so this
            # preserves each root's imported world transform.
            _obj.matrix_parent_inverse = hero.matrix_world.inverted()
else:
    bpy.ops.mesh.primitive_torus_knot_add(major_radius=1.1, minor_radius=0.34)
    hero = bpy.context.object
    hero.data.materials.append(gold)
hero.location = (0, 0, 1.6)
hero.rotation_euler.z = 0
hero.keyframe_insert("rotation_euler", frame=1)
hero.rotation_euler.z = math.radians(300)
hero.keyframe_insert("rotation_euler", frame=FRAMES)

bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.45, location=(0, 0, 0.1))
bpy.context.object.data.materials.append(dark)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.14))
bpy.context.object.data.materials.append(dark)

def light(name, kind, location, energy, color=(1, 1, 1)):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy; data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    scene.collection.objects.link(obj)
    return obj

light("Key", "AREA", (5, -6, 8), 900)
light("Rim", "POINT", (-6, 5, 4), 500, color=(0.2, 0.8, 1.0))
light("Fill", "AREA", (-5, -4, 3), 250, color=(1.0, 0.85, 0.6))

cam_data = bpy.data.cameras.new("Camera"); cam_data.lens = 50
camera = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(camera); scene.camera = camera
target = Vector((0, 0, 1.5))
for frame, angle, radius, height_z in ((1, -50, 11, 2.6), (FRAMES, 50, 7, 3.6)):
    scene.frame_set(frame)
    camera.location = (math.sin(math.radians(angle)) * radius,
                       -math.cos(math.radians(angle)) * radius, height_z)
    direction = target - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.keyframe_insert("location", frame=frame)
    camera.keyframe_insert("rotation_euler", frame=frame)

for _part in ("output", "output/3d"):
    _linked = os.path.islink(_part)
    if not _linked and os.path.lexists(_part):
        # islink() is False for a Windows junction: check the
        # reparse-point attribute too, like the rest of ReelForge.
        _attrs = getattr(os.lstat(_part), "st_file_attributes", 0)
        _linked = bool(_attrs & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT
    if _linked:
        raise RuntimeError(_part + " is a symlink/junction; refusing to render through it")
os.makedirs("output/3d", exist_ok=True)
for _name in os.listdir("output/3d"):
    if _name.startswith("frame_") and _name.endswith(".png"):
        _frame = os.path.join("output/3d", _name)
        _frame_stat = os.lstat(_frame)
        _attrs = getattr(_frame_stat, "st_file_attributes", 0)
        if os.path.islink(_frame) or _attrs & 0x400:
            raise RuntimeError(_frame + " is a symlink/junction; refusing to render through it")
        # A pre-existing FIFO/device/directory would block or
        # divert the render write; a hardlink (st_nlink > 1)
        # would overwrite another file sharing the inode.
        if not stat.S_ISREG(_frame_stat.st_mode) or _frame_stat.st_nlink != 1:
            raise RuntimeError(_frame + " is not a regular file with a single link (FIFO/device/directory/hardlink); refusing to render through it")
scene.render.filepath = "output/3d/frame_"
scene.render.image_settings.file_format = "PNG"
if "--render" in sys.argv:
    # Remove stale canonical frames from an earlier, longer render
    # (frame_0011.png+ when FRAMES is now 10) before rendering:
    # left behind, they read as part of this animation. Only
    # Blender's own frame_<digits>.png names are removed, after
    # the same symlink/FIFO/hardlink refusals as the check above
    # (re-checked here so a swap since that loop cannot divert
    # the unlink).
    for _name in os.listdir("output/3d"):
        _digits = _name[6:-4] if _name.startswith("frame_") \
            and _name.endswith(".png") else ""
        if len(_digits) < 4 or not all(
                _c in "0123456789" for _c in _digits):
            continue
        _frame = os.path.join("output/3d", _name)
        _frame_stat = os.lstat(_frame)
        _attrs = getattr(_frame_stat, "st_file_attributes", 0)
        if os.path.islink(_frame) or _attrs & 0x400:
            raise RuntimeError(_frame + " is a symlink/junction; refusing to render through it")
        if not stat.S_ISREG(_frame_stat.st_mode) or _frame_stat.st_nlink != 1:
            raise RuntimeError(_frame + " is not a regular file with a single link (FIFO/device/directory/hardlink); refusing to render through it")
        os.unlink(_frame)
    bpy.ops.render.render(animation=True)
print("ReelForge Blender scene ready:", {title!r})
'''


def shot_list(title: str, *, duration: float = 6.0,
              model_path: str | None = "",
              hdri_path: str | None = "") -> dict[str, Any]:
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
            or not _finite(duration) or not 0.3 <= duration <= 3600:
        # Below 0.3s the three shots (0 / 40% / 75%, rounded to
        # centiseconds) collapsed onto the same 0.0 timestamp.
        raise ValueError("3d duration must be finite and within [0.3, 3600]")
    _check_title(title)
    from .core import strip_c0
    title = strip_c0(title)
    model_path = _optional_path("model", model_path)
    hdri_path = _optional_path("hdri", hdri_path)
    for _label, _value in (("model", model_path), ("hdri", hdri_path)):
        if _value:
            from .core import validate_local_path
            validate_local_path(_value, label=f"3d {_label}")
    _validate_model_extension(model_path)
    _validate_hdri_extension(hdri_path)
    """Cinematic shot plan + realism requirements, stated plainly."""
    from pathlib import Path as _Path
    from .core import symlinked_components as _linked
    def _exists(value):
        # Never stat through a symlink/junction: a link to a UNC
        # share would trigger an SMB lookup before any refusal.
        return bool(value) and not _linked(value) and _Path(value).is_file()
    warnings = []
    for label, value in (("model", model_path), ("hdri", hdri_path)):
        if value and _linked(value):
            warnings.append(f"3d {label} is a symlink/junction, not "
                            f"followed: {value}")
        elif value and not _Path(value).is_file():
            warnings.append(f"3d {label} not found yet: {value}")
    return {
        "title": title,
        "duration": duration,
        "model": model_path, "model_exists": _exists(model_path),
        "hdri": hdri_path, "hdri_exists": _exists(hdri_path),
        "warnings": warnings,
        "shots": [
            {"at": 0.0, "shot": "wide orbit-in", "lens_mm": 35,
             "move": "arc -50°→-15°, radius 11→9", "purpose": "establish hero + title"},
            {"at": round(duration * 0.4, 2), "shot": "medium push", "lens_mm": 50,
             "move": "dolly 9→7, slight rise", "purpose": "material/detail reveal"},
            {"at": round(duration * 0.75, 2), "shot": "hero lock-off", "lens_mm": 65,
             "move": "settle, particles drift", "purpose": "logo/CTA hold"},
        ],
        "photoreal_requirements": [
            "A real 3D model (GLTF/FBX) or sculpted asset — primitives stay stylized.",
            "PBR texture set (base color, roughness, normal) at 2K+.",
            "HDRI environment for believable reflections.",
            "Cycles samples 256+ with denoising; GPU strongly recommended.",
            "Color management Filmic/ACES; composite grain + vignette in FFmpeg.",
        ],
        "tiers": {
            "three_js": "stylized, instant, browser-rendered",
            "blender_cycles": "photoreal-capable with real assets + GPU time",
        },
    }
