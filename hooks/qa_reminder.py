"""PostToolUse hook: after a ReelForge render, remind the agent to QA.

Reads the hook JSON from stdin once and emits hookSpecificOutput
additionalContext so the reminder actually reaches the model.
"""

import json
import os
import re
import sys

# A render only counts in command position (start of the command, or
# after a shell separator / PowerShell call operator), so mentions
# inside `echo reelforge render` or quoted text do not fire. Quoted
# executable paths ("C:\\...\\reelforge.exe" render) and
# `python -m reelforge render|batch` count.
_POSITION = r"(?:^|[;&|\n])\s*(?:[&|]\s*)?(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
_SUBCOMMAND = r"(?:render|batch|(?:broll|mix|tracking|cinema)\s+render)\b"
_EXE = (
    r"(?:\"[^\"]*reelforge(?:\.exe)?\""
    r"|'[^']*reelforge(?:\.exe)?'"
    r"|(?:[^\s\"']*[\\/])?reelforge(?:\.exe)?)")
_PYTHON = (
    r"(?:\"[^\"]*(?:python3?|py)(?:\.exe)?\""
    r"|'[^']*(?:python3?|py)(?:\.exe)?'"
    r"|(?:[^\s\"']*[\\/])?(?:python3?|py)(?:\.exe)?)")
RENDER = re.compile(
    _POSITION + _EXE + r"\s+" + _SUBCOMMAND
    + r"|" + _POSITION + _PYTHON
    + r"\s+(?:-3(?:\.\d+)?\s+)?-m\s+reelforge\s+" + _SUBCOMMAND,
    re.IGNORECASE)


def _message(cwd: str) -> str:
    cited = ("input/source.mp4", "work/edl.json", "work/studio.json")
    if all(os.path.isfile(os.path.join(cwd, path)) for path in cited):
        return (
            "ReelForge: render detected. Before delivering, run "
            "`reelforge approval --source input/source.mp4 --edl work/edl.json "
            "-o work/approval.html`, `reelforge qa --edl work/edl.json "
            "--studio work/studio.json` and `reelforge probe <output>`, "
            "then fix and re-render until QA passes.")
    return (
        "ReelForge: render detected. Before delivering, run "
        "`reelforge approval`, `reelforge qa` and `reelforge probe` "
        "with the actual source, EDL, studio plan and output paths "
        "from this render, then fix and re-render until QA passes.")


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    command = str((data.get("tool_input") or {}).get("command", ""))
    if "--dry-run" in command or not RENDER.search(command):
        return 0
    cwd = str(data.get("cwd") or os.getcwd())
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": _message(cwd),
        }}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
