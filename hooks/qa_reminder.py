"""PostToolUse hook: after a ReelForge render, remind the agent to QA.

Reads the hook JSON from stdin once and emits hookSpecificOutput
additionalContext so the reminder actually reaches the model.
"""

import json
import re
import sys

RENDER = re.compile(
    r"reelforge(?:\.exe)?\s+(?:render|batch)\b"
    r"|reelforge(?:\.exe)?\s+(?:broll|mix|tracking|cinema)\s+render\b")


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    command = str((data.get("tool_input") or {}).get("command", ""))
    if "--dry-run" in command or not RENDER.search(command):
        return 0
    message = (
        "ReelForge: render detected. Before delivering, run "
        "`reelforge approval --source input/source.mp4 --edl work/edl.json "
        "-o work/approval.html`, `reelforge qa --edl work/edl.json "
        "--studio work/studio.json` and `reelforge probe <output>`, "
        "then fix and re-render until QA passes.")
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": message,
        }}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
