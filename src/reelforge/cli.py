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
    CAPTION_STYLES,
    PRESETS,
    analyze_transcript,
    build_edl,
    dump_json,
    load_words,
    remap_words,
    segments_from_edl,
    slugify,
    to_ass,
    to_srt,
    to_title_ass,
)
from .prompts import get_prompt, list_prompts, search_prompts
from .ffmpeg_tools import (
    ToolMissing,
    build_render_command,
    extract_audio,
    preview_command,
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
        "git": shutil.which("git"),
        "claude": shutil.which("claude"),
    }
    try:
        import faster_whisper  # noqa: F401

        checks["faster_whisper"] = "installed"
    except ImportError:
        checks["faster_whisper"] = None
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
        punch_in=args.punch_in,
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
        overlay_ass=args.title_file,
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


def cmd_analyze(args: argparse.Namespace) -> int:
    _print_json(analyze_transcript(load_words(args.transcript), max_gap=args.max_gap))
    return 0


def cmd_prompts(args: argparse.Namespace) -> int:
    if args.action == "show":
        prompt = get_prompt(args.value)
        print(f"# {prompt['title']}  [{prompt['category']}]")
        print(f"Objetivo: {prompt['goal']}\n")
        print(prompt["prompt"])
        return 0
    if args.action == "search":
        found = search_prompts(args.value)
    else:
        found = list_prompts(args.value)
    for prompt in found:
        print(f"{prompt['id']:24s} [{prompt['category']}] {prompt['title']}")
    print(f"\n{len(found)} prompts. Use: reelforge prompts show <id>")
    return 0


def cmd_title(args: argparse.Namespace) -> int:
    width, height = PRESETS[args.preset]
    content = to_title_ass(
        args.text,
        subtitle=args.subtitle,
        brand=args.brand,
        duration=args.duration,
        width=width,
        height=height,
    )
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        print(f"title card -> {target}")
    else:
        print(content)
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for raw in args.times.split(","):
        at = float(raw)
        output = out_dir / f"frame-{at:07.2f}s.png"
        run_render(preview_command(args.source, output, at_seconds=at,
                                   safe_zones=not args.no_safe_zones))
        print(output)
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise ToolMissing(
            "faster-whisper is not installed. Install the optional extra: "
            'pip install "reelforge-claude-code[transcribe]" '
            "(on Windows, inside .venv: .venv\\Scripts\\python.exe -m pip "
            "install faster-whisper). Transcription then runs 100% locally."
        ) from error
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        run_render(extract_audio(args.source, wav))
        model = WhisperModel(args.model, device="cpu", compute_type="int8")
        segments, info = model.transcribe(
            str(wav), language=args.language, word_timestamps=True
        )
        data = {
            "language": info.language,
            "segments": [
                {
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text.strip(),
                    "words": [
                        {"word": w.word.strip(), "start": w.start, "end": w.end}
                        for w in (segment.words or [])
                    ],
                }
                for segment in segments
            ],
        }
    dump_json(data, args.output)
    words = load_words(args.output)
    print(f"{len(words)} words transcribed locally -> {args.output}")
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    source_dir, output_dir = Path(args.input_dir), Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    videos = sorted(
        path for path in source_dir.iterdir()
        if path.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}
    )
    if not videos:
        raise ValueError(f"no videos found in {source_dir}")
    results = []
    for video in videos:
        output = output_dir / f"{video.stem}-final.mp4"
        info = probe(video)
        command = build_render_command(
            video, output, preset=args.preset, fit=args.fit,
            has_audio=bool(info["has_audio"]),
        )
        if args.dry_run:
            print(subprocess.list2cmdline(command))
            continue
        run_render(command)
        results.append(probe(output))
    if results:
        _print_json(results)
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
    plan.add_argument("--punch-in", action="store_true",
                      help="Alternate a light zoom per segment")
    plan.add_argument("-o", "--output")
    plan.set_defaults(func=cmd_plan)

    captions = sub.add_parser("captions", help="Generate ASS or SRT captions")
    captions.add_argument("transcript")
    captions.add_argument("--edl", help="Remap captions onto the edited timeline")
    captions.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    captions.add_argument(
        "--style",
        choices=CAPTION_STYLES,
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
    render.add_argument("--title-file", help="Title/lower-third ASS from `reelforge title`")
    render.add_argument("--progress-bar", action="store_true")
    render.add_argument("--no-loudnorm", action="store_true")
    render.add_argument("--crf", type=int, default=18)
    render.add_argument("--dry-run", action="store_true")
    render.set_defaults(func=cmd_render)

    analyze = sub.add_parser("analyze", help="Editorial analytics for a transcript")
    analyze.add_argument("transcript")
    analyze.add_argument("--max-gap", type=float, default=0.45)
    analyze.set_defaults(func=cmd_analyze)

    prompts = sub.add_parser("prompts", help="Prompt bank for Claude Code Desktop")
    prompts.add_argument("action", choices=["list", "show", "search"])
    prompts.add_argument("value", nargs="?", default=None,
                         help="Category (list), prompt id (show) or term (search)")
    prompts.set_defaults(func=cmd_prompts)

    title = sub.add_parser("title", help="Generate a title/lower-third ASS card")
    title.add_argument("text")
    title.add_argument("--subtitle", default="")
    title.add_argument("--brand", default="")
    title.add_argument("--duration", type=float, default=3.0)
    title.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    title.add_argument("-o", "--output")
    title.set_defaults(func=cmd_title)

    preview = sub.add_parser("preview", help="Extract frames with safe-zone overlay")
    preview.add_argument("source")
    preview.add_argument("--times", required=True, help="Comma-separated seconds, e.g. 1,5,9")
    preview.add_argument("--out-dir", default="work/preview")
    preview.add_argument("--no-safe-zones", action="store_true")
    preview.set_defaults(func=cmd_preview)

    transcribe = sub.add_parser("transcribe", help="Local transcription (faster-whisper)")
    transcribe.add_argument("source")
    transcribe.add_argument("-o", "--output", default="work/transcript.json")
    transcribe.add_argument("--model", default="small")
    transcribe.add_argument("--language", default="pt")
    transcribe.set_defaults(func=cmd_transcribe)

    batch = sub.add_parser("batch", help="Render every video in a folder")
    batch.add_argument("input_dir")
    batch.add_argument("output_dir")
    batch.add_argument("--preset", choices=sorted(PRESETS), default="reels")
    batch.add_argument("--fit", choices=["cover", "contain", "blur"], default="cover")
    batch.add_argument("--dry-run", action="store_true")
    batch.set_defaults(func=cmd_batch)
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
