"""ReelForge command line interface.

Designed to be driven by a human in PowerShell or by Claude Code Desktop:
every step reads and writes plain JSON/text files inside the project folder,
so the whole edit is reviewable in Git.
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__
from .core import (
    PRESETS,
    build_edl,
    dump_json,
    load_words,
    remap_words,
    segments_from_edl,
    slugify,
    to_ass,
    to_srt,
)
from .ffmpeg_tools import (
    ToolMissing,
    build_render_command,
    extract_audio,
    probe,
    run_render,
)

PROJECT_TEMPLATE = {
    "version": 1,
    "name": "my-video",
    "source": "input/source.mp4",
    "transcript": "work/transcript.json",
    "preset": "reels",
    "fit": "cover",
    "fps": 30,
    "caption_style": "cinematic-gold",
    "max_gap": 0.45,
    "padding": 0.08,
    "progress_bar": True,
    "loudnorm": True,
    "output": "output/final.mp4",
}

CLAUDE_PROJECT_NOTES = """# Video project instructions for Claude Code

You are editing a real video in this folder, 100% through code.

1. Run `reelforge doctor` and `reelforge probe <source>` before editing.
2. Never cut inside a word. Pause cuts come from word timings
   (`reelforge plan`), and the EDL JSON is the reviewable source of truth.
3. Captions must be remapped onto the edited timeline
   (`reelforge captions --edl work/edl.json`).
4. Keep text out of platform safe zones; preview frames before the
   final render and check that faces are never covered.
5. Render with `reelforge render`, then probe the output and report
   duration, resolution and file size. Never promise virality or views.
6. Do not upload, publish or send the video anywhere without the
   owner's explicit approval in this session.
"""


def _print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_doctor(_args: argparse.Namespace) -> int:
    checks = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "reelforge": __version__,
    }
    for tool in ("ffmpeg", "ffprobe"):
        if checks[tool]:
            out = subprocess.run(
                [str(checks[tool]), "-version"], capture_output=True, text=True
            )
            checks[f"{tool}_version"] = out.stdout.splitlines()[0] if out.stdout else None
    _print_json(checks)
    return 0 if checks["ffmpeg"] and checks["ffprobe"] else 1


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.directory)
    for folder in ("input", "work", "output", "assets"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / ".gitkeep").touch(exist_ok=True)
    project = dict(PROJECT_TEMPLATE, name=slugify(root.name))
    dump_json(project, root / "project.json")
    (root / "CLAUDE.md").write_text(CLAUDE_PROJECT_NOTES, encoding="utf-8")
    (root / ".gitignore").write_text(
        "input/*\noutput/*\nwork/*\n!*/.gitkeep\n*.mp4\n*.mov\n*.wav\n",
        encoding="utf-8",
    )
    print(f"Project created at {root.resolve()}")
    print("Next: put your video in input/, then ask Claude Code to edit it,")
    print("or run: reelforge probe input/source.mp4")
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    _print_json(probe(args.source))
    return 0


def cmd_extract_audio(args: argparse.Namespace) -> int:
    command = extract_audio(args.source, args.output)
    if args.dry_run:
        print(subprocess.list2cmdline(command))
        return 0
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    run_render(command)
    print(args.output)
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    words = load_words(args.transcript)
    duration = args.duration
    if duration is None and args.source:
        duration = probe(args.source)["duration"]
    edl = build_edl(
        words,
        source=args.source or "",
        max_gap=args.max_gap,
        padding=args.padding,
        duration=duration,
    )
    if args.output:
        dump_json(edl, args.output)
        print(
            f"{len(edl['segments'])} segments, "
            f"{edl['source_duration']}s -> {edl['edited_duration']}s "
            f"({edl['removed_duration']}s of pauses removed) -> {args.output}"
        )
    else:
        _print_json(edl)
    return 0


def cmd_captions(args: argparse.Namespace) -> int:
    words = load_words(args.transcript)
    if args.edl:
        edl = json.loads(Path(args.edl).read_text(encoding="utf-8"))
        words = remap_words(words, segments_from_edl(edl))
        if not words:
            raise ValueError("no words survive the EDL; check the plan")
    width, height = PRESETS[args.preset]
    if args.format == "srt":
        content = to_srt(words)
    else:
        content = to_ass(
            words,
            width=width,
            height=height,
            style=args.style,
            font=args.font,
            highlight=not args.no_highlight,
        )
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        print(f"{len(words)} words captioned -> {target}")
    else:
        print(content)
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    info = probe(args.source)
    segments = None
    edited_duration = info["duration"]
    if args.edl:
        edl = json.loads(Path(args.edl).read_text(encoding="utf-8"))
        segments = segments_from_edl(edl)
        edited_duration = float(edl.get("edited_duration") or edited_duration)
    command = build_render_command(
        args.source,
        args.output,
        preset=args.preset,
        fit=args.fit,
        fps=args.fps,
        segments=segments,
        captions=args.captions,
        progress_bar=args.progress_bar,
        edited_duration=edited_duration,
        has_audio=bool(info["has_audio"]),
        loudnorm=not args.no_loudnorm,
        crf=args.crf,
    )
    if args.dry_run:
        print(subprocess.list2cmdline(command))
        return 0
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    run_render(command)
    _print_json(probe(args.output))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelforge",
        description="Code-only video editing for Claude Code Desktop (Windows-first).",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Check Python, FFmpeg and FFprobe").set_defaults(
        func=cmd_doctor
    )

    init = sub.add_parser("init", help="Create a video project folder")
    init.add_argument("directory")
    init.set_defaults(func=cmd_init)

    probe_cmd = sub.add_parser("probe", help="Inspect a media file as JSON")
    probe_cmd.add_argument("source")
    probe_cmd.set_defaults(func=cmd_probe)

    audio = sub.add_parser("extract-audio", help="Extract 16 kHz mono WAV for transcription")
    audio.add_argument("source")
    audio.add_argument("output")
    audio.add_argument("--dry-run", action="store_true")
    audio.set_defaults(func=cmd_extract_audio)

    plan = sub.add_parser("plan", help="Build an EDL that removes long pauses")
    plan.add_argument("transcript", help="Word-timing JSON (faster-whisper style)")
    plan.add_argument("--source", help="Source video, used for exact duration")
    plan.add_argument("--duration", type=float)
    plan.add_argument("--max-gap", type=float, default=0.45)
    plan.add_argument("--padding", type=float, default=0.08)
    plan.add_argument("-o", "--output")
    plan.set_defaults(func=cmd_plan)

    captions = sub.add_parser("captions", help="Generate ASS or SRT captions")
    captions.add_argument("transcript")
    captions.add_argument("--edl", help="Remap captions onto the edited timeline")
    captions.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    captions.add_argument(
        "--style",
        choices=["cinematic-gold", "clean-white", "bold-yellow"],
        default="cinematic-gold",
    )
    captions.add_argument("--font", default="Arial")
    captions.add_argument("--format", choices=["ass", "srt"], default="ass")
    captions.add_argument("--no-highlight", action="store_true")
    captions.add_argument("-o", "--output")
    captions.set_defaults(func=cmd_captions)

    render = sub.add_parser("render", help="Render the final video with FFmpeg")
    render.add_argument("source")
    render.add_argument("output")
    render.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    render.add_argument("--fit", choices=["cover", "contain", "blur"], default="cover")
    render.add_argument("--fps", type=int, default=30)
    render.add_argument("--edl")
    render.add_argument("--captions", help="ASS caption file to burn in")
    render.add_argument("--progress-bar", action="store_true")
    render.add_argument("--no-loudnorm", action="store_true")
    render.add_argument("--crf", type=int, default=18)
    render.add_argument("--dry-run", action="store_true")
    render.set_defaults(func=cmd_render)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ToolMissing, ValueError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
