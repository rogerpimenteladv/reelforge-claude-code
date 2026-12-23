"""Ecosystem catalog: companion GitHub projects ReelForge can orchestrate.

Nothing here is bundled or auto-installed. The user chooses at first run;
ReelForge records consent, checks each license, and only then clones.
AGPL/NOASSERTION entries are flagged: use as external tools, never copy
code into this MIT repository.
"""
from __future__ import annotations

CATALOG = [
 # name, repo, stars(2026-12-18), license, role, modes, pinned_commit
# pinned_commit: HEAD verified via git ls-remote 2026-12-20; consent
# is to that exact commit, never to a moving HEAD. Check LICENSE at
# the pinned commit before executing anything from a companion.
 ("rea-video","JuneYaooo/rea-video",20095,"Apache-2.0","Reverse-engineer reference shot by shot",[1,2],"951275620a906f2aa16bd071af1c50aecc89be0d"),
 ("hypit","hypit-ai/hypit",33233,"NOASSERTION","Clone viral workflow end to end (check license first)",[1,2],"11ddf34c5a5f20cc17e82e9277fc879d2c371fd3"),
 ("openmotion","nexu-io/openmotion",20271,"Apache-2.0","Reference to editable motion project",[1,2,3],"056d8855a794922838407415eeeec470f2392a02"),
 ("OpenMontage","OpenMontageInc/OpenMontage",89458,"AGPL-3.0","Agent video production system (external tool only)",[1,2,3],"4daa0566053be270ee6109dee0b0c940bcce7301"),
 ("popost","PopostAI/popost",4228,"NOASSERTION","Remake viral videos/posts (check license first)",[1,2],"febd2c6e234ec750cb753cd1b91e9a3fe4ad75b5"),
 ("reelmimic","edenfunf/reelmimic",2086,"MIT","2D animation style cloning",[1,2],"0c3bfa108fbd1eb096756d7e863c85240aec08fa"),
 ("MotionClone","blixvip/MotionClone",749,"MIT","Reference to editable HyperFrames project + match score",[1,2],"5f26258a5eb53cfd6426500dc5ba9468c6622f78"),
 ("capsule-cinema","JuneYaooo/capsule-cinema",483,"Apache-2.0","Video to reusable template recipe",[1,3],"a828355027c44af5a36c127e811ba259309db278"),
 ("BlendClone","blixvip/BlendClone",66,"MIT","Reference to editable Blender project",[1,2],"390514f5e3ab8187fd8e022798c3ea47c61f1206"),
 ("video-remake-kit","TheEvanX/video-remake-kit",5,"MIT","Shot list / first-last frame breakdown",[1,2],"07994eff2c6c65909274ed9667e60947aed841d1"),
 ("VoiceStudio","debpalash/VoiceStudio",129730,"AGPL-3.0","Local voice cloning (external tool only, consent required)",[1],"9a4bdeb85c02bdc60c7f1378c03da728a2177d3e"),
 ("HyperFrames","heygen-com/hyperframes",108040,"Apache-2.0","HTML-to-video rendering engine",[1,2,3],"d80272f2a8d8053245dc0f438dc50d1488ac0523"),
 ("video-shotcraft","vincentwei1021/video-shotcraft",27405,"MIT","Shot recipes and camera language",[1,2,3],"71d8bb7baa8c06a1bf74e2b6b6ce25169f314dc1"),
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
    # Inherited GIT_* environment redirects the consented clone
    # before any pin check (GIT_CONFIG_COUNT injects
    # url.insteadOf/protocol.ext.allow -> command execution,
    # GIT_TEMPLATE_DIR plants hooks/config, GIT_DIR/GIT_WORK_TREE
    # move the checkout): clear the same variables install.sh
    # clears, inside EVERY git command (each may run in its own
    # shell, so a one-time unset would not persist). POSIX wraps
    # in a subshell + exec so && chains keep stop-on-error.
    # GIT_CONFIG_GLOBAL/SYSTEM are NOT unset below: unset lets
    # git fall back to ~/.gitconfig and the system config, whose
    # url.insteadOf/core.sshCommand would redirect the consented
    # clone. They are pointed at the null device instead.
    _git_vars = ("GIT_TRACE2 GIT_TRACE2_EVENT GIT_TRACE2_PERF "
                 "GIT_TRACE2_CONFIG_PARAMS GIT_PAGER PAGER "
                 "GIT_OBJECT_DIRECTORY "
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_INDEX_FILE "
                 "GIT_COMMON_DIR GIT_CONFIG_NOSYSTEM "
                 "GIT_SSL_NO_VERIFY GIT_ALLOW_PROTOCOL "
                 "GIT_EXEC_PATH GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS "
                 "GIT_CONFIG_COUNT "
                 "GIT_CONFIG_PARAMETERS GIT_PROXY_COMMAND GIT_DIR "
                 "GIT_WORK_TREE GIT_TEMPLATE_DIR GIT_SSL_CAINFO "
                 "GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL")
    _posix_git = ("(unset " + _git_vars + "; "
                  "for _rf_i in " + " ".join(str(i) for i in range(64))
                  + "; do unset GIT_CONFIG_KEY_$_rf_i "
                  "GIT_CONFIG_VALUE_$_rf_i; done; "
                  "GIT_CONFIG_GLOBAL=/dev/null "
                  "GIT_CONFIG_SYSTEM=/dev/null "
                  "GIT_TERMINAL_PROMPT=0 exec git ")
    _win_git = ("Remove-Item "
                + ",".join("Env:" + v for v in _git_vars.split())
                + " -ErrorAction SilentlyContinue; "
                "foreach ($rf_i in 0..63) { Remove-Item "
                "\"Env:GIT_CONFIG_KEY_$rf_i\","
                "\"Env:GIT_CONFIG_VALUE_$rf_i\" "
                "-ErrorAction SilentlyContinue }; "
                "$env:GIT_CONFIG_GLOBAL='NUL'; "
                "$env:GIT_CONFIG_SYSTEM='NUL'; "
                "$env:GIT_TERMINAL_PROMPT='0'; git ")
    # core.fsmonitor/core.pager: a planted repo config must not
    # turn clone/checkout into command execution.
    _clone_flags = ("-c protocol.allow=never "
                    "-c protocol.https.allow=always "
                    "-c credential.helper= -c core.hooksPath=/dev/null "
                    "-c core.fsmonitor=false -c core.pager=cat "
                    "clone --no-checkout --template= ")
    rows = [{"name": n, "repo": r, "url": f"https://github.com/{r}",
             "stars": s, "stars_as_of": "2026-12-18",
             "consent_required_before_install": True,
             "license": lic, "role": role, "modes": list(m),
             "pinned_commit": pin, "pinned_as_of": "2026-12-20",
             "install_commands": [
                 # A pre-planted symlink/junction at the parent or
                 # destination makes the clone SUCCEED into the
                 # link target, outside the consented folder: refuse
                 # links before cloning (POSIX form; install_windows
                 # carries the PowerShell equivalent).
                 f"test ! -L ../reelforge-companions && test ! -L ../reelforge-companions/{r.split('/')[1]}",
                 f"{_posix_git}{_clone_flags}https://github.com/{r}.git ../reelforge-companions/{r.split('/')[1]})",
                 f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse {pin}^{{commit}})",
                 f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} -c core.hooksPath=/dev/null "
                 f"-c core.fsmonitor=false -c core.pager=cat "
                 f"-c filter.lfs.smudge= -c filter.lfs.process= "
                 f"checkout {pin})",
                 f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse HEAD)"],
             # Windows PowerShell 5.1 has no && operator: the Windows
             # form chains with $LASTEXITCODE checks instead. Run the
             # three install_commands in order, stopping on any error,
             # on every platform; install_posix is the same sequence
             # joined for POSIX shells only.
             "install_windows": (
                 "if ((Test-Path ../reelforge-companions) -and (Get-Item ../reelforge-companions -Force).LinkType) { throw 'reelforge-companions is a link; refusing to clone through it' }; "
                 f"if ((Test-Path ../reelforge-companions/{r.split('/')[1]}) -and (Get-Item ../reelforge-companions/{r.split('/')[1]} -Force).LinkType) {{ throw 'clone destination is a link; refusing to clone through it' }}; "
                 f"{_win_git}{_clone_flags}https://github.com/{r}.git ../reelforge-companions/{r.split('/')[1]}; "
                 "if ($LASTEXITCODE -ne 0) { throw 'clone failed' }; "
                 f"{_win_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse {pin}^{{commit}}; "
                 "if ($LASTEXITCODE -ne 0) { throw 'pin verify failed' }; "
                 f"{_win_git}-C ../reelforge-companions/{r.split('/')[1]} -c core.hooksPath=/dev/null "
                 f"-c core.fsmonitor=false -c core.pager=cat "
                 f"-c filter.lfs.smudge= -c filter.lfs.process= "
                 f"checkout {pin}; "
                 "if ($LASTEXITCODE -ne 0) { throw 'checkout failed' }; "
                 f"{_win_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse HEAD"),
             "install_posix": (f"test ! -L ../reelforge-companions && test ! -L ../reelforge-companions/{r.split('/')[1]} && "
                         f"{_posix_git}{_clone_flags}https://github.com/{r}.git ../reelforge-companions/{r.split('/')[1]}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse {pin}^{{commit}}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} -c core.hooksPath=/dev/null "
                         f"-c core.fsmonitor=false -c core.pager=cat "
                 f"-c filter.lfs.smudge= -c filter.lfs.process= "
                         f"checkout {pin}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse HEAD)"),
             "install": (f"test ! -L ../reelforge-companions && test ! -L ../reelforge-companions/{r.split('/')[1]} && "
                         f"{_posix_git}{_clone_flags}https://github.com/{r}.git ../reelforge-companions/{r.split('/')[1]}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse {pin}^{{commit}}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} -c core.hooksPath=/dev/null "
                         f"-c core.fsmonitor=false -c core.pager=cat "
                 f"-c filter.lfs.smudge= -c filter.lfs.process= "
                         f"checkout {pin}) && "
                         f"{_posix_git}-C ../reelforge-companions/{r.split('/')[1]} rev-parse HEAD)"),
             "install_note": ("STOP on any error: if the clone "
                              "fails (e.g. the folder already exists), "
                              "do not run the later commands against "
                              "whatever is already there -- a planted "
                              "folder with a post-checkout hook would "
                              "execute on checkout. Consent covers the "
                              "pinned commit only; the first command refuses a "
                              "symlink/junction at ../reelforge-companions or "
                              "the destination, so the clone cannot be "
                              "redirected through a planted link: "
                              "check LICENSE at that commit before "
                              "executing anything from the companion; "
                              "a newer HEAD is a new consent decision. "
                              "Clone lands in ../reelforge-companions/<repo>, outside "
                              "the current repository tree (never nested in "
                              "the MIT tree). Clone uses --no-checkout so the moving "
                              "HEAD is never materialized; every git command clears ""inherited GIT_* environment (config/ssh/template ""redirects) and the clone is https-only with no ""template/hooks/credential helper; verify the "
                              "rev-parse output equals the pinned "
                              "commit before running anything."),
             "warning": ("AGPL/unclear license: run as external tool only, "
                         "never copy code into ReelForge (MIT), verify "
                         "license before commercial use")
             if lic in ("AGPL-3.0", "NOASSERTION") else ""}
            for n, r, s, lic, role, m, pin in CATALOG]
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
