"""Ecosystem catalog: companion GitHub projects ReelForge can orchestrate.

Nothing here is bundled or auto-installed. The user chooses at first run;
ReelForge records consent, checks each license, and only then clones.
AGPL/NOASSERTION entries are flagged: use as external tools, never copy
code into this MIT repository.
"""
from __future__ import annotations

CATALOG = [
 # name, repo, stars(2026-12-18), license, role, modes
 ("rea-video","JuneYaooo/rea-video",20095,"Apache-2.0","Reverse-engineer reference shot by shot",[1,2]),
 ("hypit","hypit-ai/hypit",33233,"NOASSERTION","Clone viral workflow end to end (check license first)",[1,2]),
 ("openmotion","nexu-io/openmotion",20271,"Apache-2.0","Reference to editable motion project",[1,2,3]),
 ("OpenMontage","OpenMontageInc/OpenMontage",89458,"AGPL-3.0","Agent video production system (external tool only)",[1,2,3]),
 ("popost","PopostAI/popost",4228,"NOASSERTION","Remake viral videos/posts (check license first)",[1,2]),
 ("reelmimic","edenfunf/reelmimic",2086,"MIT","2D animation style cloning",[1,2]),
 ("MotionClone","blixvip/MotionClone",749,"MIT","Reference to editable HyperFrames project + match score",[1,2]),
 ("capsule-cinema","JuneYaooo/capsule-cinema",483,"Apache-2.0","Video to reusable template recipe",[1,3]),
 ("BlendClone","blixvip/BlendClone",66,"MIT","Reference to editable Blender project",[1,2]),
 ("video-remake-kit","TheEvanX/video-remake-kit",5,"MIT","Shot list / first-last frame breakdown",[1,2]),
 ("VoiceStudio","debpalash/VoiceStudio",129730,"AGPL-3.0","Local voice cloning (external tool only, consent required)",[1]),
 ("HyperFrames","heygen-com/hyperframes",108040,"Apache-2.0","HTML-to-video rendering engine",[1,2,3]),
 ("video-shotcraft","vincentwei1021/video-shotcraft",27405,"MIT","Shot recipes and camera language",[1,2,3]),
]

MODES = {
 1: {"name": "reference-plus-narration",
     "ask": ["reference videos (1 or more)", "narration text",
             "voice sample to clone (with consent)"],
     "flow": ["analyze references shot by shot", "clone voice",
              "storyboard surpassing each reference technique",
              "render motion + captions + mix", "QA loop until pass, max iterations reached, or user stops"]},
 2: {"name": "edit-with-reference",
     "ask": ["reference videos (1 or more)", "raw video to edit"],
     "flow": ["analyze references", "probe + transcribe raw video",
              "plan cuts/captions/motion surpassing references",
              "render", "QA loop until pass, max iterations reached, or user stops"]},
 3: {"name": "edit-from-scratch",
     "ask": ["raw video", "editing style choice (24 styles, 52 cinema templates, 768 scenes)"],
     "flow": ["probe + transcribe", "plan", "captions", "motion/cinema",
              "mix", "render", "QA loop until pass, max iterations reached, or user stops"]},
}

def catalog(mode: int | None = None) -> list[dict]:
    if mode is not None and (isinstance(mode, bool)
                             or not isinstance(mode, int)
                             or mode not in (1, 2, 3)):
        from .core import _short_repr
        raise ValueError(
            f"mode must be 1, 2, 3 or None: {_short_repr(mode)}")
    rows = [{"name": n, "repo": r, "url": f"https://github.com/{r}",
             "stars": s, "stars_as_of": "2026-12-18",
             "consent_required_before_install": True,
             "license": lic, "role": role, "modes": list(m),
             "install": f"git clone https://github.com/{r}.git",
             "warning": ("AGPL/unclear license: run as external tool only, "
                         "never copy code into ReelForge (MIT), verify "
                         "license before commercial use")
             if lic in ("AGPL-3.0", "NOASSERTION") else ""}
            for n, r, s, lic, role, m in CATALOG]
    return [x for x in rows if mode is None or mode in x["modes"]]

def onboard_plan(mode: int) -> dict:
    if isinstance(mode, bool) or not isinstance(mode, int) or mode not in MODES:
        raise ValueError("mode must be 1, 2 or 3")
    plan = MODES[mode]
    return {"mode": mode, "name": plan["name"],
            "ask": list(plan["ask"]), "flow": list(plan["flow"]),
            "companions_offered": catalog(mode),
            "consent_required_before_install": True,
            "loop": "render -> QA (approval sheet, safe zones, caption sync, "
                    "loudness, reference-match) -> fix -> re-render, "
                    "until QA passes, max iterations are reached, or user stops"}
