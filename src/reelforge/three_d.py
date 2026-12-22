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


def _validate_model_external_refs(model_path: str) -> None:
    """A .gltf/.obj can reference buffers/textures by URI: an
    absolute, scheme or ../ URI would make Blender read outside
    the model folder (or contact the network) without consent."""
    if not model_path:
        return
    from pathlib import Path as _P
    _p = _P(model_path)
    if not _p.is_file():
        return
    _refs: list[str] = []
    try:
        if model_path.lower().endswith(".gltf"):
            import json as _json
            _doc = _json.loads(_p.read_bytes()[:16_000_000]
                               .decode("utf-8"))
            for _section in ("buffers", "images"):
                for _item in _doc.get(_section, []) or []:
                    if isinstance(_item, dict) and _item.get("uri"):
                        _refs.append(str(_item["uri"]))
        elif model_path.lower().endswith(".obj"):
            for _line in _p.read_text(
                    encoding="utf-8", errors="replace"
                    )[:1_000_000].splitlines():
                _parts = _line.strip().split(None, 1)
                if len(_parts) == 2 and _parts[0] in (
                        "mtllib", "map_Kd", "map_Ka", "map_Bump"):
                    _refs.append(_parts[1].strip())
    except (OSError, ValueError, UnicodeDecodeError):
        raise ValueError(
            f"3d model external references could not be checked: "
            f"{model_path!r}; re-export the model and retry")
    for _uri in _refs:
        if _uri.startswith("data:"):
            continue
        _decoded = _uri.replace("\\", "/")
        if ("://" in _decoded or _decoded.startswith("/")
                or _decoded.startswith("../")
                or "/../" in _decoded
                or (len(_decoded) > 1 and _decoded[1] == ":")):
            raise ValueError(
                f"3d model references an external file outside "
                f"its folder: {_uri!r}; keep buffers/textures "
                f"beside the model with relative paths")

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
    _validate_model_external_refs(model_path)
    _validate_hdri_extension(hdri_path)
    # Blender FOLLOWS links when importing: a linked model/hdri
    # (incl. to UNC) must refuse here, not warn "not followed".
    from .core import symlinked_components as _linked_asset
    for _label, _value in (("model", model_path), ("hdri", hdri_path)):
        if _value and _linked_asset(_value):
            raise ValueError(
                f"3d {_label} is a symlink/junction, not followed: "
                f"{_value}; pass the real file")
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
        _attrs = getattr(os.lstat(_frame), "st_file_attributes", 0)
        if os.path.islink(_frame) or _attrs & 0x400:
            raise RuntimeError(_frame + " is a symlink/junction; refusing to render through it")
scene.render.filepath = "output/3d/frame_"
scene.render.image_settings.file_format = "PNG"
if "--render" in sys.argv:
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
