"""Public benchmark matrix: feature checklist vs. adoption, kept separate.

Scores count only verifiable shipped capabilities on a fixed checklist.
Stars/community are reported as their own column and never blended into
the feature score — that separation is the honest core of the benchmark.
"""

from __future__ import annotations

from typing import Any

CHECKLIST = [
    "talking-head pause cuts from word timings",
    "word-highlighted captions remapped after cuts",
    "storyboard/studio planner",
    "kinetic typography",
    "motion graphics (lower-third/counter/chart/callout)",
    "B-roll plan + license manifest + composite",
    "voice-clone workflow with consent + QA",
    "3D scene generation (web + photoreal tier)",
    "face tracking / auto-reframe",
    "retake detection",
    "music ducking + SFX cue mix",
    "prompt/scene library (counted)",
    "interactive dashboard",
    "Claude Code + Codex Desktop workflow (Windows/Mac)",
    "zero-dependency core + tests/CI",
    "Portuguese-first",
    "MCP server for any agent",
    "one-command style recipes (20+)",
    "approval sheet + self-check QA",
    "timeline export (Premiere/DaVinci)",
]

# True = shipped and verifiable in the public repo on 2026-12-16.
# Competitor cells are conservative: only what their README/description
# advertises. Unknown counts as False here and is labeled as such.
PROJECTS: dict[str, dict[str, Any]] = {
    "ReelForge": {
        "stars": 0, "stars_approx": True, "prompt_library": 868,
        "features": [True] * 20,
    },
    "HyperFrames": {
        "stars": 108040, "prompt_library": None,
        "features": [True, False, True, True, True, True, False, True,
                     False, False, True, False, True, False, False, False,
                     True, True, False, False],
    },
    "video-shotcraft": {
        "stars": 27405, "prompt_library": 124,
        "features": [False, False, True, True, True, True, False, False,
                     False, False, True, True, True, False, False, False,
                     False, False, False, False],
    },
    "OpenMotion": {
        "stars": 20271, "prompt_library": 300,
        "features": [False, False, True, True, True, True, False, True,
                     False, False, True, True, True, False, False, False,
                     True, False, False, False],
    },
    "OpenFilm": {
        "stars": 10821, "stars_approx": True, "prompt_library": None,
        "features": [True, True, True, True, True, True, False, True,
                     False, False, True, False, True, False, False, False,
                     True, False, False, False],
    },
    "ghost-editor": {
        "stars": 1403, "stars_approx": True, "prompt_library": None,
        "features": [True, True, True, True, True, True, False, False,
                     False, True, True, False, True, False, False, False,
                     False, True, True, False],
    },
    "Pireel": {
        "stars": 1581, "stars_approx": True, "prompt_library": None,
        "features": [True, True, True, False, True, True, False, False,
                     False, False, False, False, True, False, False, False,
                     True, False, False, True],
    },
    "awesome-opus5-5-videos": {
        "stars": None, "prompt_library": 703,
        "features": [False, False, False, True, True, False, False, True,
                     False, False, False, True, True, False, False, False,
                     False, False, False, False],
    },
}


def benchmark_report() -> dict[str, Any]:
    rows = []
    for name, data in PROJECTS.items():
        if len(data["features"]) != len(CHECKLIST) or not all(
                isinstance(f, bool) for f in data["features"]):
            raise ValueError(
                f"benchmark row {name!r} has "
                f"{len(data['features'])} feature cells for a "
                f"{len(CHECKLIST)}-item checklist; update the row "
                "and CHECKLIST together")
        score = sum(data["features"])
        rows.append({
            "project": name, "stars": data["stars"],
            "stars_approx": bool(data.get("stars_approx")),
            "prompt_library": data["prompt_library"],
            "checklist_score": f"{score}/{len(CHECKLIST)}",
            "checklist_percent": round(score / len(CHECKLIST) * 100),
            "missing": [CHECKLIST[i] for i, ok in enumerate(data["features"])
                        if not ok],
        })
    rows.sort(key=lambda r: -r["checklist_percent"])
    return {
        "checked": "2026-12-16",
        "checklist": list(CHECKLIST),
        "rows": rows,
        "method": (
            "Feature cells = shipped + verifiable in the public repo/README "
            "on the check date; competitor unknowns count as missing and "
            "may understate them. Stars/adoption reported separately and "
            "never blended into the feature score. ReelForge leads this "
            "specific 20-item talking-head checklist; it does not lead adoption, "
            "community or ecosystem, and no blended 'best in the world' "
            "claim is made."
        ),
    }


def benchmark_markdown() -> str:
    report = benchmark_report()
    lines = [
        "# ReelForge benchmark — feature checklist vs. adoption",
        "",
        f"Checked {report['checked']}; star counts for HyperFrames, "
        "video-shotcraft and OpenMotion refreshed 2026-12-18 to match "
        "the ecosystem catalog snapshot (the other counts remain the "
        f"2026-12-16 approximations). {report['method']}",
        "",
        "| Project | Checklist | Prompt/scene library | Stars (adoption) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in report["rows"]:
        stars = (("~" if row.get("stars_approx") else "")
                 + f"{row['stars']:,}") \
            if isinstance(row["stars"], int) else "n/a"
        library = (row["prompt_library"]
                   if row["prompt_library"] is not None else "n/a")
        lines.append(
            f"| {row['project']} | {row['checklist_score']} "
            f"({row['checklist_percent']}%) | {library} | {stars} |")
    lines += ["", "## Checklist", ""]
    _qualified = {
        7: ("voice-clone workflow with consent + QA (consent enforced by\n"
            "   the CLI: `voice plan` requires `--consent <manifest.json>`\n"
            "   validated against the sample/scope before a plan for an\n"
            "   external clone provider is emitted; the manifest is a record,\n"
            "   not a cryptographic proof)"),
        8: ("3D scene generation (web + photoreal tier; photoreal output depends\n"
            "   on user-supplied assets/HDRI and suitable GPU/render setup — those\n"
            "   assets and hardware are not shipped or guaranteed)"),
        15: ("zero-dependency core + tests/CI (CI matrix Windows/macOS/Ubuntu with "
             "hardened workflows (pinned actions, least-privilege "
             "permissions); render smoke passes — see README "
             "honest status)"),
    }
    lines += [f"{i + 1}. {_qualified.get(i + 1, item)}"
              for i, item in enumerate(CHECKLIST)]
    lines += ["", "## What this does and does not prove", "",
              "- Proves: on this fixed talking-head production checklist, "
              "ReelForge ships every item, including a counted library of "
              "868 prompts/scenes (100 curated briefs + 768 generated "
              "original scenes), face tracking, retake detection and "
              "ducked music/SFX mixing.",
              "- Does not prove: superiority in community, ecosystem, "
              "render quality of every competitor scene, or adoption. "
              "HyperFrames/OpenMotion/video-shotcraft remain far ahead "
              "there, and awesome-opus5-5-videos remains a curated wall "
              "of real viral videos with 418 live remakes — a different "
              "asset class from a generated library.",
              ""]
    return "\n".join(lines)
