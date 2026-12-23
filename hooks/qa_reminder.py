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
# Command-position prefixes that still execute what follows: env
# assignments (quoted values included -- _mask_quoted blanks them to
# FOO="" first), sudo with its options (only -u/-g/-h/-p/-C/-D/-T/-U
# and the long forms consume an argument; a bare -E must not swallow
# the executable), and time/command/exec/nice/env/timeout wrappers,
# including their separate-argument options (timeout -k 5 / -s KILL,
# env --unset=FOO / -C dir / --chdir=dir, sudo --preserve-env=PATH,
# nice --adjustment 5 --, timeout 10 --). `command -v` is a lookup,
# not an execution, so it is not a prefix.
_ASSIGN = r"[A-Za-z_][A-Za-z0-9_]*=(?:\"[^\"]*\"|'[^']*'|\S*)\s+"
_PREFIX = (
    r"(?:sudo(?:\s+(?:--(?:user|group|host|prompt|chdir|close-from"
    r"|command-timeout)(?:=\S+|\s+\S+)|--[\w-]+(?:=\S+)?"
    r"|-[ugChpDTU](?:\s+\S+|\S+)|-[A-Za-z]+|--))*\s+"
    r"|time(?:\s+(?:-p|--))?\s+"
    r"|command(?:\s+(?:-p|--))?\s+"
    r"|exec(?:\s+(?:-[cl]|--|-a\s+\S+))*\s+"
    r"|nice(?:\s+(?:-n\s+-?\d+|-n-?\d+|--adjustment(?:=|\s+)-?\d+"
    r"|-\d+|--))*\s+"
    r"|env(?:\s+(?:-i|-0|-v|--ignore-environment|--null|--debug"
    r"|--list-signal-handling"
    r"|--(?:block|default|ignore)-signal(?:=\S+)?"
    r"|-[uC](?:\s+\S+|\S+)|--(?:unset|chdir)(?:=\S+|\s+\S+)"
    r"|--|-))*\s+"
    r"|timeout(?:\s+(?:--(?:signal|kill-after)(?:=\S+|\s+\S+)"
    r"|--(?:foreground|preserve-status|verbose)"
    r"|-[ks](?:\s+\S+|\S+)|-v|--))*\s+\S+(?:\s+--)?\s+"
    r"|caffeinate(?:\s+-\w+(?:\s+\d+)?)*\s+"
    r"|stdbuf(?:\s+(?:-[ioe](?:\s+\S+|\S+)"
    r"|--(?:input|output|error)(?:=\S+|\s+\S+)))*\s+"
    r"|setsid(?:\s+(?:-[cw]|--(?:ctty|wait)))*\s+"
    r"|xargs(?:\s+(?:-[InPsdEaLJ](?:\s+\S+|\S+)|-\w+"
    r"|--(?:max-args|max-procs|max-chars|delimiter|eof|arg-file"
    r"|max-lines|replace)(?:=\S+|\s+\S+)"
    r"|--[\w-]+(?:=\S+)?))*\s+"
    r"|find(?:\s+(?!-exec(?:dir)?\b)\S+)*\s+-exec(?:dir)?\s+"
    r"|nohup\s+)")
_POSITION = (r"(?:^|[;&|\n({])\s*(?:[&|]\s*)?"
             r"(?:(?:then|do|else|elif|if|while|until|!)\s+)*"
             r"(?:case\s+[^;&|]*?\bin\s+[^;&|()]+\)\s*)?"
             r"(?:[^\s;&|()]+\s*\)\s*)?"
             r"(?:" + _ASSIGN + r"|" + _PREFIX + r")*")
# Options may precede the render verb, at the top level
# (`reelforge --verbose render`, `reelforge --config x batch`) and
# between a group and its render (`reelforge mix --sfx y render`,
# `reelforge cinema --template z render`). An option value must not
# swallow the verb itself (`--verbose render` is flag + verb, not
# flag-with-value-render); --dry-run/--help suppression below still
# applies, and quoted mentions are masked before matching.
_OPTS = (
    r"(?:--[\w-]+(?:=[^\s]+)?"
    r"(?:\s+(?!--|render\b|batch\b|broll\b|mix\b|tracking\b"
    r"|cinema\b)[^\s]+)?"
    r"|-[A-Za-z](?:[^\s]+)?"
    r"(?:\s+(?!--|render\b|batch\b|broll\b|mix\b|tracking\b"
    r"|cinema\b)[^\s]+)?)")
_SUBCOMMAND = (
    r"(?:(?:" + _OPTS + r"\s+)*(?:render|batch)"
    r"|(?:" + _OPTS + r"\s+)*(?:broll|mix|tracking|cinema)"
    r"(?:\s+" + _OPTS + r")*\s+render)\b")
_EXE = (
    r"(?:\"[^\"]*reelforge(?:\.exe)?\""
    r"|'[^']*reelforge(?:\.exe)?'"
    r"|(?:[^\s\"']*[\\/])?reelforge(?:\.exe)?"
    r"|\$(?:rf|reelforge[A-Za-z0-9_]*|\{(?:rf|reelforge[^}]*)\}))")
_PYTHON = (
    r"(?:\"[^\"]*(?:python3?(?:\.\d+)?|py)(?:\.exe)?\""
    r"|'[^']*(?:python3?(?:\.\d+)?|py)(?:\.exe)?'"
    r"|(?:[^\s\"']*[\\/])?(?:python3?(?:\.\d+)?|py)(?:\.exe)?)")
# Interpreter flags that may precede -m (python -u -m ..., python
# -X utf8 -m ...): no-arg bundles plus -X/-W with a separate or
# attached argument. -c/-h are deliberately absent: they do not run
# the module that follows.
_PYOPT = (r"(?:-[bBdEiIOPqsuvx]+|-X(?:\s+\S+|\S+)|-W(?:\s+\S+|\S+)"
          r"|--check-hash-based-pycs(?:=\S+|\s+\S+))")
RENDER = re.compile(
    _POSITION + _EXE + r"\s+" + _SUBCOMMAND
    + r"|" + _POSITION + _PYTHON
    + r"\s+(?:-3(?:\.\d+)?\s+)?(?:" + _PYOPT + r"\s+)*"
    + r"-m\s+reelforge(?:\.cli)?\s+" + _SUBCOMMAND,
    re.IGNORECASE)


def _split_segments(command: str) -> list:
    """Split a compound command on ; & | and newlines OUTSIDE quotes.

    A naive re.split fired on `echo "x; reelforge render y"` (the
    separator and the render were both inside quotes) and could let a
    quoted --dry-run mask a real render. Handles POSIX single/double
    quotes with backslash escapes and PowerShell backtick escapes /
    doubled single quotes.
    """
    segments, buf = [], []
    quote = None
    i, n = 0, len(command)
    while i < n:
        ch = command[i]
        if quote == "'":
            buf.append(ch)
            if ch == "'":
                if i + 1 < n and command[i + 1] == "'":  # PowerShell ''
                    buf.append(command[i + 1]); i += 2; continue
                quote = None
            i += 1; continue
        if quote == '"':
            buf.append(ch)
            if ch in "\\`" and i + 1 < n:
                buf.append(command[i + 1]); i += 2; continue
            if ch == '"':
                quote = None
            i += 1; continue
        if ch in "'\"":
            quote = ch; buf.append(ch); i += 1; continue
        if ch in "\\`" and i + 1 < n:
            buf.append(ch); buf.append(command[i + 1]); i += 2; continue
        if ch in ";&|\n":
            segments.append("".join(buf)); buf = []
            # Swallow && / || as one separator.
            if ch in "&|" and i + 1 < n and command[i + 1] == ch:
                i += 1
            i += 1; continue
        buf.append(ch); i += 1
    segments.append("".join(buf))
    return segments


_QUOTED = re.compile(r'"([^"]*)"|\'([^\']*)\'')
_EXE_TAIL = re.compile(
    r"(?:^|[\\/])(?:reelforge|python3?(?:\.\d+)?|py)(?:\.exe)?$",
    re.IGNORECASE)


def _mask_quoted(segment: str) -> str:
    """Blank quoted text so a quoted mention cannot look like a command.

    A quoted executable path ("C:\\...\\reelforge.exe" render) is kept,
    since that IS the command; every other quoted span becomes "".
    """
    def repl(match):
        content = match.group(1) if match.group(1) is not None else match.group(2)
        return match.group(0) if _EXE_TAIL.search(content.strip()) else '""'
    return _QUOTED.sub(repl, segment)


def _message(cwd: str) -> str:
    # A UNC cwd (//server/share) would make isfile touch SMB
    # (NTLM leak on Windows) before any refusal: never stat it.
    if cwd.replace("\\", "/").startswith("//"):
        cwd = ""
    # A local cwd that IS a junction/symlink to UNC passes the
    # string check above and isfile would still touch SMB: refuse
    # any linked component (lstat only, never stat through it),
    # and any linked cited path, before isfile.
    def _linked(path: str) -> bool:
        parts = path.replace("\\", "/").split("/")
        cur = "/" if path.startswith("/") else ""
        for part in parts:
            if part in ("", "."):
                continue
            cur = cur + part if cur in ("", "/") else cur + "/" + part
            try:
                attrs = getattr(os.lstat(cur), "st_file_attributes", 0)
            except OSError:
                return False
            if os.path.islink(cur) or attrs & 0x400:
                return True
        return False
    cited = ("input/source.mp4", "work/edl.json", "work/studio.json")
    if cwd and _linked(cwd):
        cwd = ""
    if all(not _linked(os.path.join(cwd, path))
           and os.path.isfile(os.path.join(cwd, path))
           for path in cited):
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


def _truncated_reminder(raw: bytes) -> int:
    """Payload over the 1MB cap: salvage a generic QA reminder.

    The JSON no longer parses, but the first megabyte still shows
    whether this was a reelforge render/batch; losing the reminder
    silently on exactly the biggest renders is the failure mode.
    """
    text = raw.decode("utf-8", "ignore")
    if re.search(r'"(?:is_error|interrupted)"\s*:\s*true', text):
        return 0
    if not (re.search(r"reelforge", text, re.IGNORECASE)
            and re.search(r"\b(?:render|batch)\b", text, re.IGNORECASE)):
        return 0
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                "ReelForge: hook payload exceeded 1MB and was "
                "truncated, so this QA reminder is generic. "
                + _message(os.getcwd())),
        }}))
    return 0


def main() -> int:
    try:
        # Hook payloads are UTF-8; decoding via sys.stdin's locale
        # encoding (cp1252 on Windows) corrupts accented paths.
        # Cap the read: a hook payload is small JSON; an unbounded
        # read lets a huge payload exhaust memory before the 10s
        # hook timeout is the only guard.
        raw = sys.stdin.buffer.read(1_000_001)
        if len(raw) > 1_000_000:
            return _truncated_reminder(raw)
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, OSError, RecursionError, MemoryError):
        # Deeply nested JSON (100k brackets, far under the cap)
        # raises RecursionError in the decoder; a hook must never
        # traceback on a malformed payload.
        return 0
    if not isinstance(data, dict):
        return 0
    response = data.get("tool_response") or {}
    if isinstance(response, dict) and (
            response.get("is_error") or response.get("interrupted")):
        # is_error is the MCP shape; Bash tool_response carries
        # stdout/stderr/interrupted and no exit code, so an
        # interrupted render is the detectable failure. A render
        # that merely exited non-zero is not distinguishable here.
        return 0  # failed render: no QA reminder for output that is not there
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    # MCP renders (a reelforge MCP tool whose name/input says render
    # or batch) get the same reminder as CLI renders; the current
    # MCP tools are search/plan-only, so this fires only if a render
    # tool is added. Dry runs never fire.
    tool_name = str(data.get("tool_name") or "")
    if tool_name.startswith("mcp__") and "reelforge" in tool_name:
        action = str(tool_input.get("action") or tool_input.get("command") or "")
        if (tool_input.get("dry_run") or tool_input.get("dryRun")
                or "--dry-run" in action):
            return 0
        if not re.search(r"render|batch", tool_name + " " + action,
                         re.IGNORECASE):
            return 0
        cwd = str(data.get("cwd") or os.getcwd())
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": _message(cwd),
            }}))
        return 0
    command = str(tool_input.get("command", ""))
    # Per segment: a --dry-run/--help render must not mask a real render
    # later in the same compound command (and vice versa).
    segments = _split_segments(command)
    def _flags(seg):
        return re.sub(r'"[^"]*"|\'[^\']*\'', "", seg)  # ignore quoted text
    # Token match, not substring: --output x--dry-run.mp4 or a trailing
    # "# --dry-run" comment must not mask a real render. Nested
    # wrappers (bash -c '...', uv run ...) stay a documented residue:
    # the quoted inner command is masked like any quoted mention.
    def _suppressed(seg):
        code = re.split(r"\s#", _flags(seg), maxsplit=1)[0]
        return bool(re.search(r"(?:^|\s)(?:--dry-run|--help|-h)(?:\s|=|$)",
                              code))
    def _is_render(seg):
        # ReDoS guard: the prefix grammar backtracks exponentially
        # on repeated dangling options (sudo -u -u -u ...). A real
        # render segment names reelforge and is short; anything
        # else never reaches the regex.
        if len(seg) > 8192 or "reelforge" not in seg.lower():
            return False
        return bool(RENDER.search(_mask_quoted(seg)))
    real = [seg for seg in segments
            if _is_render(seg) and not _suppressed(seg)]
    if not real:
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
