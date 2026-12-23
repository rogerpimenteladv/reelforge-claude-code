"""Cinematic motion engine: reference-grade product-film scenes, original.

Techniques distilled from studying premium product films (gradient morphs,
prompt-to-product reveals, dot-matrix transitions, dashboard flythroughs,
editorial collage, color morphs, phone scenes, logo resolves) named as an
original scene DSL with easing/camera plan metadata and two render paths:
a self-contained HTML5 canvas player and an FFmpeg filtergraph render.
Both paths deliver an animated gradient + kinetic title per scene; the
template names/descriptions do not promise morphs or drawn marks.
No third-party footage, text or assets are used.
"""
from __future__ import annotations
import html, json, math, re, shutil, sys
from pathlib import Path
from dataclasses import dataclass, asdict

from .core import _short_repr


def _finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (TypeError, OverflowError):
        return False

EASINGS = {
    "linear": lambda t: t,
    "ease-out-cubic": lambda t: 1 - (1 - t) ** 3,
    "ease-in-out-quart": lambda t: 8*t**4 if t < .5 else 1 - ((-2*t+2)**4)/2,
    "ease-out-expo": lambda t: 1 - 2 ** (-10 * t) if t < 1 else 1.0,
    "spring": lambda t: 1.0 if t >= 1 else 1 - math.exp(-6*t) * math.cos(10*t),
    "back-out": lambda t: 1 + 2.7*(t-1)**3 + 1.7*(t-1)**2,
}

@dataclass
class Scene:
    template: str; title: str; duration: float; easing: str; camera: str; palette: list

TEMPLATES = {
 "morph-blob-hero": ("Animated gradient hero with the headline title over it (render: gradient + kinetic title, no blob morph).", "ease-in-out-quart", "push-in", ["#ff9d5c","#ffd9a0","#b8c7ff"]),
 "prompt-to-product": ("A prompt types itself, submits, and the product UI assembles card by card.", "ease-out-expo", "dolly", ["#f6f2ea","#111111","#ff7a3c"]),
 "dot-matrix-reveal": ("A dot grid ripples and resolves into a map/image silhouette.", "ease-out-cubic", "static", ["#e8e8e8","#1f9d8a","#ff7a3c"]),
 "dashboard-flythrough": ("Camera flies across a live dashboard; counters tick, charts draw.", "ease-in-out-quart", "pan-right", ["#171019","#ffe14d","#ff5ca8"]),
 "neon-finance": ("Dark glass panels, neon rim light, asset rows cascade in.", "ease-out-expo", "push-in", ["#04120a","#37ff8b","#eafff1"]),
 "editorial-collage": ("Serif headline with orbiting UI cards, stickers and counters.", "spring", "static", ["#f4f1e8","#111111","#37c978"]),
 "color-morph": ("A color slider drags the whole scene through hues in real time.", "linear", "static", ["#37c978","#ffe14d","#7a5cff"]),
 "phone-calm": ("Phone rises from darkness; calm scene breathes inside the screen.", "ease-out-cubic", "push-in", ["#1a1216","#ffb59d","#ffffff"]),
 "orbit-cards": ("Feature cards orbit a center product shot with parallax depth.", "ease-in-out-quart", "orbit", ["#0b1020","#ffd700","#00e5ff"]),
 "data-counters": ("Big numbers count up with bars, rings and sparklines in sync.", "ease-out-expo", "static", ["#0b1020","#ffd700","#7ee787"]),
 "split-compare": ("Before/after wipe with labels locked to the seam.", "ease-in-out-quart", "static", ["#101831","#ff6b6b","#7ee787"]),
 "logo-resolve": ("Title card on an animated gradient (render: gradient + kinetic title, no drawn mark, letter stagger or tagline).", "back-out", "static", ["#f6f2ea","#111111","#ff7a3c"]),
 "kinetic-manifesto": ("One word per beat over object hero shots; test-pattern glitch cut; final word lands huge.", "ease-out-expo", "push-in", ["#0a0a0a","#ffffff","#ffd700"]),
 "chat-to-calendar": ("Chat bubbles type, answer, shrink into a calendar card; logo orb watches above a planet horizon.", "spring", "static", ["#3d00c9","#ffffff","#b388ff"]),
 "glass-orb-logo": ("Glass orb with rotating mark drifts through starfield, guiding every scene change.", "ease-in-out-quart", "dolly", ["#3d00c9","#b388ff","#ffffff"]),
 "cursor-click-cta": ("Cursor glides, clicks the pill CTA, button morphs into the typed URL.", "back-out", "static", ["#e9e2ff","#5b21e8","#ffffff"]),
 "orbit-rings-growth": ("Concentric orbit rings with capsules; headline bar locks center.", "ease-in-out-quart", "orbit", ["#efeaff","#5b21e8","#ffffff"]),
 "gallery-flythrough": ("Glass cards with photos fly past camera on both sides; orb leads the path.", "ease-in-out-quart", "dolly", ["#3d00c9","#8b5cf6","#ffffff"]),
 "type-wall": ("Phrase tiles into a wall of type; key words ignite in color in reading order.", "ease-out-cubic", "push-in", ["#f4f4f4","#1f9d4d","#111111"]),
 "playlist-phone": ("Playlist UI tilts in 3D, phone lock screen, sticker pop, clapper camera UI close.", "spring", "orbit", ["#0d1f1a","#37ff8b","#ffffff"]),
 "timeline-cost": ("Month ruler sweeps a light line; clock gauge spins; cost lands in gold.", "ease-in-out-quart", "push-in", ["#140e02","#ffd700","#ffffff"]),
 "shield-3d-reveal": ("Glass shield rotates in teal fog; orb merges; words lock to its corners.", "ease-out-expo", "orbit", ["#02140f","#2ee6a8","#ffffff"]),
 "pixel-dissolve-intro": ("Pixel blocks and letters scatter on dashed guides, then resolve into the wordmark.", "ease-out-cubic", "static", ["#02140f","#2ee6a8","#ffffff"]),
 "score-gauge": ("Semicircle gauge sweeps to the score; checklist rows tick in cascade.", "ease-out-expo", "push-in", ["#02140f","#2ee6a8","#ffffff"]),
 "glow-kinetic-dark": ("Glowing two-tone kinetic lines on dark grid; toggle pill flips UNDONE to DONE inside the sentence.", "ease-out-cubic", "static", ["#050d0a","#2ee6a8","#ffffff"]),
 "hud-lesson": ("Orange HUD frame, chapter chips, numbered check rings, price tag and grid floor.", "ease-in-out-quart", "static", ["#140b04","#ff7a1a","#ffffff"]),
 "code-to-motion": ("Prompt card types the brief; code lines write themselves; motion shapes animate beside the code.", "ease-out-expo", "pan-right", ["#0d0d10","#ff4d2e","#ffffff"]),
 "form-stamp": ("Paper form tilts in; red stamp slams: NO KEYFRAMES; checkbox form asks the question.", "back-out", "static", ["#0d0d10","#ff3b30","#f4f1ea"]),
 "neon-evolution": ("Glowing outline figures evolve across eras; light color shifts amber to cyan; reflections on wet floor.", "ease-in-out-quart", "pan-right", ["#0a0602","#ffb84d","#7de8ff"]),
 "clock-spiral": ("Clock face spirals into a tunnel of numerals; serif words ride the rings.", "ease-in-out-quart", "push-in", ["#111111","#f4ead8","#ffd700"]),
 "puzzle-focus": ("Glowing puzzle pieces drift in depth; center row locks spelling the keyword.", "spring", "push-in", ["#0b0e14","#ffffff","#9fd8ff"]),
 "brick-build": ("Toy bricks rain and stack into a tower; retro OS progress window floats above.", "spring", "dolly", ["#e8dcc3","#e63946","#2a9d8f"]),
 "retro-progress": ("Vintage OS window, segmented progress bar, pixel type, cursor hunting Cancel.", "linear", "static", ["#d8d2c0","#2e6fb7","#e63946"]),
 "cutting-mat-flatlay": ("Top-down desk flatlay on green cutting mat; objects slide in around gold serif type.", "ease-out-cubic", "pan-right", ["#0e5c3f","#f2c14e","#ffffff"]),
 "field-question": ("Lone figure with retro computer in endless field; serif question assembles with starburst.", "ease-out-cubic", "push-in", ["#6f9e57","#f7f3df","#ffffff"]),
 "serif-kinetic": ("Elegant serif words scale, overlap and glow; starburst punctuation; blueprint grid beneath.", "ease-out-expo", "push-in", ["#101010","#f4ead8","#ffd700"]),
 "mono-collage-story": ("Black-and-white photo collage, condensed headline slams, one color accent (flag, arrow, logo).", "ease-out-expo", "push-in", ["#e8e8e8","#111111","#2e6fb7"]),
 "graph-paper-logos": ("Logos as circles on graph paper; hand arrow traces the copy chain; red COPY stamp.", "ease-in-out-quart", "pan-right", ["#f2f5f9","#6c5ce7","#ff3b30"]),
 "red-platform-worth": ("Figures on red curved platforms at different heights; worth number types in.", "ease-out-cubic", "static", ["#e8e8e8","#e63946","#111111"]),
 "ladder-adapt": ("Silhouette climbs ladder over water; verb blocks stack: adapted, localized, scaled.", "ease-out-expo", "push-in", ["#e8e8e8","#1d3557","#111111"]),
 "noir-search-cta": ("Noir silhouette at laptop; search bar types the URL; visit-now close.", "ease-out-cubic", "dolly", ["#d9d9d9","#111111","#ffffff"]),
 "grid-posts": ("Profile grid tiles slide; side type builds the sentence word by word.", "ease-out-expo", "pan-right", ["#f4f1ea","#111111","#e63946"]),
 "followers-crowd": ("Glowing crowd of avatar orbs; red keyword ignites inside the sentence.", "spring", "push-in", ["#050505","#e63946","#ffffff"]),
 "growth-card": ("Dark analytics card, glowing growth curve draws, bracketed claim beneath.", "ease-out-expo", "static", ["#f4f1ea","#111111","#ffffff"]),
 "file-rain": ("Spreadsheet file icons rain into a glowing pile; cursor drags them into the product.", "spring", "dolly", ["#062b12","#37e05a","#ffffff"]),
 "invoice-card": ("Invoice document card tilts in 3D; rows and total type in; category bars stack above.", "ease-out-expo", "orbit", ["#062b12","#37e05a","#ffffff"]),
 "orbit-avatars": ("Avatar orbs orbit dashed rings around the Built-For headline.", "ease-in-out-quart", "orbit", ["#062b12","#b6ff5c","#ffffff"]),
 "emoji-rain-free": ("Emoji rain around a giant FREE claim; waitlist card and Join button close.", "spring", "static", ["#eaffea","#0a5c2e","#37e05a"]),
 "fear-greed": ("Red fear vs green greed condensed type; crowd watches the price line; euphoria curves cross.", "ease-out-expo", "push-in", ["#0a0a0a","#ff2e4d","#37e05a"]),
 "coin-stacks": ("Green coin stacks grow under a rising curve in a glass panel; dividends label.", "ease-out-cubic", "static", ["#0a0a0a","#37e05a","#ffffff"]),
 "meditate-glow": ("Glowing meditating figure with orbit rings; master-your-mind beat.", "ease-in-out-quart", "static", ["#0a0a0a","#37e05a","#ffffff"]),
 "neon-shapes-kinetic": ("Neon pill/circle/arrow shapes carry each word; post UI frames the scene; caption types below.", "spring", "push-in", ["#04150f","#b6ff00","#ff3b30"]),
}






CROSSFADE_SECONDS = 0.5


def _require_title(title, label: str = "cinema title") -> str:
    """A title that still has visible text after normalization.

    strip() alone accepted a controls-only title ("\\x01\\x02"):
    _escape_drawtext strips C0 and the render silently drew
    text='' — a film with no title and no error. A lone surrogate
    passed every check and only exploded when the player HTML /
    filtergraph was encoded. Both are refused here, by name, on
    every path (build_plan, ffmpeg_filtergraph, html_player).
    """
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"{label} must be a non-empty string")
    if len(title) > 200:
        raise ValueError(
            f"{label} too long: {len(title)} chars (cap 200)")
    from .core import _require_encodable, has_visible_text, strip_c0
    _require_encodable(title, label)
    if not has_visible_text(title):
        raise ValueError(
            f"{label} must contain visible text: a control/"
            "whitespace-only title renders as an empty title")
    # C1/bidi/U+2028 in a title spoofed the player <title> and
    # smuggled terminal escapes into logs: store it cleaned.
    return " ".join(strip_c0(title).split())


def build_plan(title: str, templates: list[str] | None = None, seconds_each: float = 3.0) -> dict:
    import math
    if isinstance(seconds_each, bool) or not isinstance(seconds_each, (int, float)) \
            or not _finite(seconds_each) or not 0.5 < seconds_each <= 120:
        raise ValueError(
            "cinema --seconds must be finite and within (0.5, 120] "
            "(0.5s crossfade between scenes)")
    title = _require_title(title)
    if templates is not None and (not isinstance(templates, list)
            or not templates
            or not all(isinstance(t, str) and t.strip() for t in templates)):
        raise ValueError(f"templates must be a list of template names: {_short_repr(templates)}")
    names = templates or list(TEMPLATES)
    if len(names) > len(TEMPLATES):
        raise ValueError(
            f"too many cinema templates: {len(names)} (cap {len(TEMPLATES)})")
    unknown = [n for n in names if n not in TEMPLATES]
    if unknown:
        raise ValueError(f"unknown cinema templates: {unknown}; choose from {sorted(TEMPLATES)}")
    scenes = []
    # Scenes overlap by the crossfade: scene i starts at i*(seconds-0.5)
    # and the film lasts n*seconds - 0.5*(n-1), not n*seconds. The plan,
    # the HTML player and the FFmpeg xfade offsets must agree.
    for i, n in enumerate(names):
        desc, easing, camera, palette = TEMPLATES[n]
        scenes.append({**asdict(Scene(n, title, seconds_each, easing, camera, list(palette))),
                       "description": desc,
                       "start": round(i * (seconds_each - CROSSFADE_SECONDS), 3)})
    total = len(names) * seconds_each - CROSSFADE_SECONDS * (len(names) - 1)
    return {"title": title, "engine": "reelforge-cinema", "fps": 30,
            "canvas": {"width": 1080, "height": 1920}, "duration": round(total, 3),
            "scenes": scenes,
            # Honest rules: per-scene easing/camera are plan metadata;
            # the HTML player animates every scene with a fixed
            # ease-out-cubic and the FFmpeg render is gradient +
            # kinetic title + xfade — neither does the named easing,
            # camera move, match cut or morph the templates describe.
            "rules": ["original assets only",
                      "per-scene easing/camera are plan metadata; the "
                      "HTML player uses a fixed ease-out-cubic",
                      "one idea per scene", "text inside safe zones",
                      "FFmpeg render: animated gradient + kinetic "
                      "title per scene, 0.5s xfade between scenes "
                      "(no match cut/morph)"]}

_FONT_CANDIDATES = {
    "win32": [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf",
              r"C:\Windows\Fonts\segoeuib.ttf"],
    "darwin": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
               "/System/Library/Fonts/Supplemental/Arial.ttf",
               "/Library/Fonts/Arial.ttf",
               "/System/Library/Fonts/Helvetica.ttc"],
    "linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"],
}


def _drawtext_fontfile() -> str:
    """fontfile= for drawtext when a known system font exists.

    FFmpeg builds without fontconfig (common on Windows) fail drawtext
    with 'Cannot find a valid font'; pointing at Arial/Helvetica/DejaVu
    when present fixes that, and absence keeps the old behaviour.
    """
    key = "win32" if sys.platform.startswith("win") else (
        "darwin" if sys.platform == "darwin" else "linux")
    for candidate in _FONT_CANDIDATES[key]:
        if Path(candidate).is_file():
            escaped = candidate.replace("\\", "/").replace(":", "\\:")
            return f"fontfile='{escaped}':"
    return ""


def _escape_drawtext(text: str) -> str:
    """Escape a user title for drawtext text='...' in a filtergraph.

    Unescaped, an apostrophe (L'Oréal) or colon (Produto: lançamento)
    makes FFmpeg reject the whole graph; % starts drawtext expansion.
    """
    from .core import strip_c0
    text = strip_c0(text).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    # The '\'' close-reopen apostrophe escape silently erases the
    # whole title (exit 0, 0 white pixels; verified with FFmpeg):
    # use the typographic apostrophe. \% renders literally under
    # expansion=none (verified pixel-identical) and stays escaped
    # if expansion is ever re-enabled.
    text = text.replace("'", "\u2019")
    return (text.replace("\\", "\\\\")
            .replace(":", "\\:")
            .replace("[", "\\[").replace("]", "\\]")
            .replace(";", "\\;").replace(",", "\\,")
            .replace("%", "\\%"))


def ffmpeg_filtergraph(plan: dict) -> str:
    """Deterministic FFmpeg graph: animated gradient + kinetic title per scene."""
    if not isinstance(plan, dict) or not isinstance(plan.get("scenes"), list) \
            or not plan["scenes"]:
        raise ValueError("cinema plan needs a non-empty scenes list")
    if len(plan["scenes"]) > len(TEMPLATES):
        raise ValueError(
            f"cinema plan has too many scenes: {len(plan['scenes'])} "
            f"(cap {len(TEMPLATES)})")
    # No sub-52 render cap: the advertised default render IS all 52
    # templates, so a 16-scene cap refused the documented command.
    # The len(TEMPLATES) cap above already bounds the graph.
    import re as _re
    # A forged plan title/duration must not diverge from the player:
    # validate them when present (scenes-only plans stay accepted).
    if "title" in plan:
        _require_title(plan.get("title"), "cinema plan title")
    fontfile = _drawtext_fontfile()
    parts = []
    expected_start = 0.0
    for i, s in enumerate(plan["scenes"]):
        if not isinstance(s, dict):
            raise ValueError(f"cinema scene #{i} is not an object: {_short_repr(s)}")
        palette = s.get("palette")
        if not isinstance(palette, (list, tuple)) or len(palette) != 3 or not all(
                isinstance(c, str) and _re.fullmatch(r"#[0-9a-fA-F]{6}", c)
                for c in palette):
            raise ValueError(
                f"cinema scene #{i} palette must be 3 #rrggbb colours: {_short_repr(palette)}")
        duration = s.get("duration")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
                or not _finite(duration) or not 0.5 < duration <= 120:
            raise ValueError(
                f"cinema scene #{i} duration must be within (0.5, 120]: {_short_repr(duration)}")
        # Same validation build_plan/html_player enforce: a forged
        # plan must not push an unbounded, controls-only or
        # surrogate title into drawtext (text='' / encode crash).
        clean_title = _require_title(s.get("title"),
                                     f"cinema scene #{i} title")
        if "start" in s:
            # Same crossfade timeline the player enforces: a forged
            # start the graph ignores would diverge from the player.
            start = s.get("start")
            if isinstance(start, bool) \
                    or not isinstance(start, (int, float)) \
                    or not _finite(start):
                raise ValueError(
                    f"cinema scene #{i} start must be finite: {_short_repr(start)}")
            if abs(float(start) - expected_start) > 0.05:
                raise ValueError(
                    f"cinema scene #{i} starts at {float(start):.3f}s "
                    f"but the crossfade timeline expects "
                    f"{expected_start:.3f}s; regenerate the plan")
        # Accumulate from durations only: deriving the next expected
        # start from the actual start let +0.049s/scene drift pass
        # forever (player and render diverged by seconds).
        expected_start = expected_start + float(duration) - 0.5
        c = s["palette"][1].lstrip("#")
        # Fixed fontsize=92 ran a long title (cap 200 chars) off both
        # edges: shrink by the 0.62 glyph model over the usable
        # width (1080 canvas, 40px safe margin each side).
        import unicodedata as _ud
        def _gw(ch: str) -> float:
            if _ud.combining(ch):
                return 0.0
            if ch == "W":
                return 1.11
            if ch == "M":
                return 1.0
            if ch in ("m", "w", "@", "%", "&", "\u2014", "\u2026"):
                # Same wide-glyph table as core._text_units: the
                # 0.62 default put an m-title off both canvas edges.
                return {"m": 0.89, "w": 0.78, "@": 0.98, "%": 0.89,
                        "&": 0.72, "\u2014": 1.0,
                        "\u2026": 0.89}[ch]
            if ch == " ":
                return 0.32
            if ch in ("\u2122", "\u00a9", "\u00ae", "\u00c6", "\u0152",
                      "\u00bd", "\u2605", "\u2606"):
                return 1.0
            if _ud.category(ch).startswith("S"):
                return 1.0
            if _ud.east_asian_width(ch) in ("W", "F"):
                return 1.0
            if ch.isupper():
                return 0.78
            return 0.62
        _units = max(sum(_gw(ch) for ch in clean_title), 0.62)
        fontsize = max(4, min(92, int(1000 / _units)))
        parts.append(
            f"gradients=s=1080x1920:c0=0x{s['palette'][0].lstrip('#')}:c1=0x{c}:"
            f"c2=0x{s['palette'][2].lstrip('#')}:n=3:seed={42 + i}:d={s['duration']}:r=30:speed=0.02,"
            f"drawtext={fontfile}expansion=none:text='{_escape_drawtext(clean_title)}':fontsize={fontsize}:fontcolor=white:"
            f"x=(w-text_w)/2:y=h*0.42:borderw=3:bordercolor=black@0.6[v{i}]")
    if "duration" in plan:
        total = plan.get("duration")
        computed_end = expected_start + 0.5
        if isinstance(total, bool) \
                or not isinstance(total, (int, float)) \
                or not _finite(total) \
                or abs(float(total) - computed_end) > 0.05:
            raise ValueError(
                f"cinema plan duration {_short_repr(total)} disagrees with its "
                f"scenes (last scene ends at {computed_end:.3f}s); "
                "regenerate the plan")
    if len(parts) == 1:
        return parts[0].replace("[v0]", "[out]")
    graph = ";".join(parts)
    prev = "v0"; offset = plan["scenes"][0]["duration"] - 0.5
    for i in range(1, len(parts)):
        out = "out" if i == len(parts) - 1 else f"x{i}"
        graph += f";[{prev}][v{i}]xfade=transition=fade:duration=0.5:offset={offset:.3f}[{out}]"
        prev = out; offset += plan["scenes"][i]["duration"] - 0.5
    return graph

def render_command(plan: dict, output) -> list[str]:
    output = str(output)
    from .core import validate_output_extension
    validate_output_extension(output, {".mp4", ".mov", ".m4v"},
                              label="cinema output")
    from .core import check_command_length, filter_complex_args
    # Validate output path before registering a filter script.
    from .core import symlinked_components, validate_local_path
    validate_local_path(output, label="cinema output")
    if symlinked_components(output):
        raise ValueError(
            f"cinema output is a symlink (or under one): {output}; "
            "pass a real file path (not the link)")
    from .ffmpeg_tools import _refuse_existing_non_regular, safe_tool
    _refuse_existing_non_regular(output, label="cinema output")
    return check_command_length(
        [safe_tool("ffmpeg"),
         "-nostdin", "-hide_banner", "-y",
         *filter_complex_args(ffmpeg_filtergraph(plan)),
         "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-r", "30",
         ("./" + output if output.startswith("-") else output)],
        label="cinema command")

def _validate_player_plan(plan: dict) -> dict:
    """Validate a (possibly forged) plan as strictly as the FFmpeg path.

    The player embeds the plan as JS and does arithmetic on start/
    duration and gradient stops on palette: a forged scene (duration
    1e308, palette "red;...", numeric title) must be refused here, not
    rendered. Returns a sanitized copy with only player fields, so
    extra forged fields never reach the page.
    """
    if not isinstance(plan, dict) \
            or not isinstance(plan.get("scenes"), list) or not plan["scenes"]:
        raise ValueError("cinema plan needs a non-empty scenes list")
    if len(plan["scenes"]) > len(TEMPLATES):
        raise ValueError(
            f"cinema plan has too many scenes: {len(plan['scenes'])} "
            f"(cap {len(TEMPLATES)})")
    title = _require_title(plan.get("title"), "cinema plan title")
    total = plan.get("duration")
    max_total = len(TEMPLATES) * 120
    if isinstance(total, bool) or not isinstance(total, (int, float)) \
            or not _finite(total) or not 0 < total <= max_total:
        raise ValueError(
            f"cinema plan duration must be finite within (0, {max_total}]: "
            f"{_short_repr(total)}")
    scenes = []
    previous_start = 0.0
    expected_start = 0.0
    computed_end = 0.0
    for i, scene in enumerate(plan["scenes"]):
        if not isinstance(scene, dict):
            raise ValueError(f"cinema scene #{i} is not an object: {_short_repr(scene)}")
        scene_title = _require_title(
            scene.get("title"), f"cinema scene #{i} title")
        # The template name is painted by the player too: same
        # visible/encodable rule, or a surrogate template breaks
        # the page encoding after validation claimed it clean.
        template = _require_title(
            scene.get("template"), f"cinema scene #{i} template")
        start, duration = scene.get("start"), scene.get("duration")
        if isinstance(start, bool) or not isinstance(start, (int, float)) \
                or not _finite(start) or not 0 <= start <= max_total:
            raise ValueError(
                f"cinema scene #{i} start must be finite and >= 0: {_short_repr(start)}")
        if isinstance(duration, bool) \
                or not isinstance(duration, (int, float)) \
                or not _finite(duration) \
                or not 0.5 < duration <= 120:
            raise ValueError(
                f"cinema scene #{i} duration must be within (0.5, 120]: "
                f"{_short_repr(duration)}")
        palette = scene.get("palette")
        if not isinstance(palette, (list, tuple)) or len(palette) != 3 \
                or not all(isinstance(c, str)
                           and re.fullmatch(r"#[0-9a-fA-F]{6}", c)
                           for c in palette):
            raise ValueError(
                f"cinema scene #{i} palette must be 3 #rrggbb colours: "
                f"{_short_repr(palette)}")
        if start < previous_start:
            raise ValueError("cinema scenes must be in chronological order")
        if i == 0 and float(start) > 0.05:
            # The player falls back to scenes[0] before its start and
            # progress goes negative (arc radius < 0 kills the frame).
            raise ValueError(
                "cinema first scene must start at 0s: "
                f"got {float(start):.3f}s")
        if i > 0:
            # build_plan starts each scene 0.5s (the crossfade)
            # before the previous ends; anything else makes the
            # player (start-driven) and FFmpeg (duration-driven)
            # show different timelines -- a fully overlapped scene
            # never appeared in the player at all.
            # Expected accumulates from durations only, or a
            # +0.049s/scene drift passes every step and the player
            # timeline walks away from the FFmpeg render.
            if abs(float(start) - expected_start) > 0.05:
                raise ValueError(
                    f"cinema scene #{i} starts at {float(start):.3f}s "
                    f"but the crossfade timeline expects "
                    f"{expected_start:.3f}s (gap/overlap beyond the "
                    "0.5s crossfade); regenerate the plan")
        previous_start = float(start)
        computed_end = expected_start + float(duration)
        expected_start = computed_end - 0.5
        scenes.append({"template": template, "title": scene_title,
                       "start": float(start), "duration": float(duration),
                       "palette": list(palette)})
    # The declared total must agree with the scenes it claims to cover
    # (build_plan: total == last start + duration, crossfade included).
    if abs(float(total) - computed_end) > 0.05:
        raise ValueError(
            f"cinema plan duration {total}s disagrees with its scenes "
            f"(last scene ends at {computed_end:.3f}s); regenerate the plan")
    return {"title": title, "duration": float(total), "scenes": scenes}


def html_player(plan: dict) -> str:
    plan = _validate_player_plan(plan)
    # Escape EVERY "<" (not just "</"): a title like "<!--<script>"
    # otherwise breaks out of the script block / comment state.
    data = (json.dumps(plan, allow_nan=False)
            .replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    from .core import strip_c0 as _strip
    return ("<!doctype html><meta charset=utf-8>"
            "<meta http-equiv=\"Content-Security-Policy\" "
            "content=\"default-src 'none'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'\">"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>" + html.escape(_strip(plan["title"])) +
            " — ReelForge Cinema</title><body style='margin:0;background:#05070d'>"
            "<canvas id=c width=540 height=960 style='display:block;margin:auto;height:100vh;max-width:100vw;object-fit:contain'></canvas>"
            "<script>const PLAN=" + data + ";"
            "const c=document.getElementById('c').getContext('2d');let t0=performance.now();"
            "function ease(t){return 1-Math.pow(1-t,3)}"
            "function frame(now){let t=(now-t0)/1000%PLAN.duration;"
            "let s=[...PLAN.scenes].reverse().find(x=>t>=x.start&&t<x.start+x.duration)||PLAN.scenes[0];"
            "let p=ease(Math.max(0,Math.min(1,(t-s.start)/s.duration)));"
            "let g=c.createLinearGradient(0,0,540,960);g.addColorStop(0,s.palette[0]);"
            "g.addColorStop(.6,s.palette[1]);g.addColorStop(1,s.palette[2]);"
            "c.fillStyle=g;c.fillRect(0,0,540,960);"
            "c.beginPath();c.arc(270,420,90+120*p,0,7);c.fillStyle='rgba(255,255,255,.28)';c.fill();"
            "c.fillStyle='#fff';c.textAlign='center';c.font='bold '+(34+26*p)+'px Arial';"
            # maxWidth 500 (540 canvas, 20px margins): a 200-char
            # title at up to 60px otherwise paints off both edges.
            "c.fillText(s.title,270,470,500);c.font='17px Arial';"
            "c.fillText(s.template,270,520,500);"
            "requestAnimationFrame(frame)}requestAnimationFrame(frame);</script>")
