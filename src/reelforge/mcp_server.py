"""MCP server (stdio, JSON-RPC 2.0) exposing ReelForge to any agent.

Tools: prompts search, scene search/show, benchmark, styles, library
stats, cinema templates/plan and the ecosystem catalog. Read-only
planning surface — renders stay in the CLI so a human approves every
heavy operation.
"""

from __future__ import annotations

import copy
import json
import reprlib
import sys
from typing import Any

from .benchmark import benchmark_report
from .prompts import PROMPTS as all_prompts_list, search_prompts

def all_prompts():
    # Copies, like prompts.list_prompts: mutating the returned
    # list/dicts must not corrupt the shared registry.
    return copy.deepcopy(all_prompts_list)
from .scenes import get_scene, library_stats, search_scenes
from .cinema import TEMPLATES as CINEMA_TEMPLATES, build_plan as cinema_plan
from .styles import STYLES

TOOLS = [
    {"name": "reelforge_prompts_search", "description": "Search the 100 curated briefs",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"term": {"type": "string", "minLength": 1, "maxLength": 200}},
                     "required": ["term"]}},
    {"name": "reelforge_scenes_search", "description": "Search the 768-scene library",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"term": {"type": "string", "minLength": 1, "maxLength": 200}},
                     "required": ["term"]}},
    {"name": "reelforge_scene_show", "description": "Full prompt for one scene id",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"id": {"type": "string", "minLength": 1, "maxLength": 200}},
                     "required": ["id"]}},
    {"name": "reelforge_benchmark", "description": "Feature checklist vs adoption",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}},
    {"name": "reelforge_styles", "description": "24 one-command editing styles",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}},
    {"name": "reelforge_stats", "description": "Library counts",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}},
    {"name": "reelforge_cinema_templates",
     "description": "52 cinema product-film templates",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}},
    {"name": "reelforge_ecosystem",
     "description": "3 onboarding modes + companion repo catalog (consent-gated)",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {
         "mode": {"type": ["integer", "null"], "enum": [0, 1, 2, 3, None]}}}},
    {"name": "reelforge_cinema_plan",
     "description": "Build a cinema scene plan from template names",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {
         "templates": {"type": "array", "minItems": 1, "maxItems": 52, "items": {"type": "string", "minLength": 1, "maxLength": 200}},
         "title": {"type": "string", "maxLength": 200}}, "required": ["templates"]}},
]


MAX_TERM_CHARS = 200
MAX_BATCH_ITEMS = 100
MAX_LINE_CHARS = 1_000_000
MAX_LINE_BYTES = 4 * MAX_LINE_CHARS  # UTF-8 worst case


_REPR = reprlib.Repr()
_REPR.maxlevel = 2
_REPR.maxdict = 4
_REPR.maxarray = 4
_REPR.maxlong = 24
_REPR.maxstring = 80
_REPR.maxother = 80
_REPR.maxtuple = 4
_REPR.maxlist = 4


def _short(value: object, cap: int = 160) -> str:
    try:
        text = _REPR.repr(value)
    except Exception:
        text = f"<{type(value).__name__}>"
    return text if len(text) <= cap else text[:cap] + '…[truncated]'
# Draining an oversized line is itself bounded: a peer streaming
# forever without "\n" must not pin the server in the drain loop.
# Past this many drained bytes the server answers -32600 and exits.
MAX_DRAIN_BYTES = 16 * MAX_LINE_CHARS
# Per-chunk silence deadline while draining an oversized line.
DRAIN_DEADLINE_SECONDS = 5.0
# Protocol versions this tools-only server can speak, newest first.
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2024-11-05"


def _require_str(arguments: dict[str, Any], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{key} is required (non-empty string): {_short(value)}")
    if len(value) > MAX_TERM_CHARS:
        raise ValueError(f"{key} too long: {len(value)} chars (cap {MAX_TERM_CHARS})")
    return value


def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    if not isinstance(name, str) or not name:
        raise ValueError(f"tool name must be a non-empty string: {_short(name)}")
    if not isinstance(arguments, dict):
        raise ValueError(f"tool arguments must be an object: {_short(arguments)}")
    _allowed = {tool["name"]: set(tool["inputSchema"].get("properties", {}))
                for tool in TOOLS}
    if name in _allowed:
        _extra = sorted(set(arguments) - _allowed[name], key=repr)
        if _extra:
            raise ValueError(
                f"unknown argument(s) for {name}: "
                f"{_short(_extra)}; "
                f"allowed: {sorted(_allowed[name])}")
    if name == "reelforge_prompts_search":
        # Same search as the CLI (id+title+goal+prompt): searching
        # only id/title/category hid briefs the CLI finds.
        found = search_prompts(_require_str(arguments, "term"))
        return {"total": len(found), "truncated": len(found) > 20,
                "results": found[:20]}
    if name == "reelforge_scenes_search":
        found = search_scenes(_require_str(arguments, "term"))
        return {"total": len(found), "truncated": len(found) > 20,
                "results": found[:20]}
    if name == "reelforge_scene_show":
        return get_scene(_require_str(arguments, "id"))
    if name == "reelforge_ecosystem":
        from . import ecosystem as eco
        # Missing/null mode means "catalog"; any other falsy value
        # (False, " ", [], 0.0) is a type error, not a silent catalog.
        mode = arguments.get("mode", 0)
        if mode is None:
            mode = 0
        if isinstance(mode, bool) or not isinstance(mode, int) or mode not in (0, 1, 2, 3):
            raise ValueError(f"mode must be an integer 0-3: {_short(mode)}")
        # Deep copy: returning eco.MODES itself let a caller mutate
        # the shared registry for every later request.
        return eco.onboard_plan(mode) if mode else {
            "modes": copy.deepcopy(eco.MODES), "catalog": eco.catalog()}
    if name == "reelforge_benchmark":
        return benchmark_report()
    if name == "reelforge_styles":
        return [dict(style) for style in STYLES.values()]
    if name == "reelforge_stats":
        return {"prompts": len(all_prompts()), **library_stats(),
                "counted_total": len(all_prompts()) + library_stats()["scenes"],
                "cinema_templates": len(CINEMA_TEMPLATES)}
    if name == "reelforge_cinema_templates":
        return [{"name": n, "description": d, "easing": e, "camera": c,
                 "palette": list(pal)}
                for n, (d, e, c, pal) in CINEMA_TEMPLATES.items()]
    if name == "reelforge_cinema_plan":
        templates = arguments.get("templates", [])
        if isinstance(templates, list) \
                and len(templates) > len(CINEMA_TEMPLATES):
            raise ValueError(
                f"too many templates: {len(templates)} "
                f"(cap {len(CINEMA_TEMPLATES)})")
        if not isinstance(templates, list) or not templates or not all(
                isinstance(t, str) and t.strip()
                and len(t) <= MAX_TERM_CHARS for t in templates):
            raise ValueError(
                f"templates must be a list of template names: "
                f"{_short(templates)}")
        if len(templates) > len(CINEMA_TEMPLATES):
            raise ValueError(
                f"too many templates: {len(templates)} "
                f"(cap {len(CINEMA_TEMPLATES)})")
        title = arguments.get("title", "REELFORGE")
        if not isinstance(title, str) or len(title) > MAX_TERM_CHARS:
            raise ValueError(f"title must be a string up to {MAX_TERM_CHARS} chars")
        return cinema_plan(title, templates)
    raise ValueError(f"unknown tool {_short(name)}")


def handle(request: Any) -> dict[str, Any] | list | None:
    if isinstance(request, list):
        # JSON-RPC batch (announced protocol versions predate its
        # removal): answer each, notifications get no entry.
        # Capped: an unbounded batch (a 1MB line holds ~50k pings)
        # amplified one line into unbounded work/output, and a
        # nested list item recursed handle() without limit.
        if not request:
            return {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32600,
                              "message": "invalid request: empty batch"}}
        if len(request) > MAX_BATCH_ITEMS:
            return {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32600,
                              "message": "invalid request: batch too "
                                         f"large ({len(request)} items, "
                                         f"cap {MAX_BATCH_ITEMS})"}}
        if any(isinstance(item, list) for item in request):
            return {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32600,
                              "message": "invalid request: nested "
                                         "batch is not allowed"}}
        responses = [handle(item) for item in request]
        answered = [r for r in responses if r is not None]
        # Batch of notifications only: JSON-RPC sends nothing,
        # never a literal [].
        return answered or None
    if not isinstance(request, dict):
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "invalid request: expected object"}}
    method, req_id = request.get("method"), request.get("id")
    # Notifications (no id) never get a response — not even errors.
    if "id" not in request:
        return None
    if request.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": req_id if isinstance(req_id, (str, int))
                and not isinstance(req_id, bool) else None,
                "error": {"code": -32600,
                          "message": "invalid request: jsonrpc must be '2.0'"}}
    if isinstance(req_id, bool) or not isinstance(req_id, (str, int, type(None))):
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32600,
                          "message": "invalid request: id must be string, integer or null"}}
    if isinstance(req_id, str):
        try:
            req_id.encode("utf-8")
        except UnicodeEncodeError:
            # A lone surrogate id ("\ud800") is not a valid Unicode
            # scalar: echoing it made strict MCP clients (Go/Rust)
            # reject the whole response line.
            return {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32600,
                              "message": "invalid request: id string "
                                         "must be valid Unicode "
                                         "(no lone surrogates)"}}
    if not isinstance(method, str) or not method:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32600,
                          "message": "invalid request: method must be a string"}}
    if method in ("ping", "tools/list"):
        params = request.get("params", {})
        if params is not None and not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: expected object"}}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        params = request.get("params", {})
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: expected object"}}
        # Version negotiation: echo a supported client version, answer
        # an unsupported one with our newest (the client then decides),
        # and default when the client sent none.
        for _field, _type in (("protocolVersion", str),
                              ("capabilities", dict),
                              ("clientInfo", dict)):
            if _field in params and not isinstance(
                    params[_field], _type):
                return {"jsonrpc": "2.0", "id": req_id,
                        "error": {"code": -32602,
                                  "message": f"invalid params: "
                                             f"{_field} type"}}
        requested = params.get("protocolVersion")
        if requested in SUPPORTED_PROTOCOL_VERSIONS:
            negotiated = requested
        elif isinstance(requested, str) and requested:
            negotiated = SUPPORTED_PROTOCOL_VERSIONS[0]
        else:
            negotiated = DEFAULT_PROTOCOL_VERSION
        result = {"protocolVersion": negotiated,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "reelforge-claude-code",
                                 "version": __import__("reelforge").__version__}}
    elif method == "tools/list":
        # Deep copy: the caller must not mutate the shared TOOLS
        # registry (nested inputSchema included) for later requests.
        result = {"tools": copy.deepcopy(TOOLS)}
    elif method == "tools/call":
        params = request.get("params", {})
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: expected object"}}
        # Protocol-level shape errors are -32602 uniformly (only
        # arguments=None was); isError is for execution failures.
        _name = params.get("name")
        if not isinstance(_name, str) or not _name:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: name must "
                                         "be a non-empty string"}}
        if _name not in {tool["name"] for tool in TOOLS}:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: unknown "
                                         f"tool {_short(_name)}"}}
        if "arguments" in params and not isinstance(
                params["arguments"], dict):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: arguments "
                                         "must be an object"}}
        try:
            value = call_tool(params.get("name", ""),
                              params.get("arguments", {}))
            result = {"content": [{"type": "text",
                                   "text": json.dumps(value, ensure_ascii=False, allow_nan=False)}]}
        except Exception as exc:  # surfaced to the agent, never swallowed
            result = {"content": [{"type": "text",
                                   "text": str(exc)[:500]}],
                      "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"unknown method {_short(method)}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _send(response: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(response, ensure_ascii=True,
                                allow_nan=False) + "\n")
    sys.stdout.flush()


def serve() -> int:
    """Stdio loop that survives any single bad line.

    Reads through a bounded buffer (never an unbounded readline: a
    peer that never sends \n must not grow memory forever), answers
    -32700 for unparseable/oversized/non-UTF-8 lines and -32603 for
    handler crashes (incl. RecursionError from deeply nested JSON),
    then keeps serving the next line.
    """
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    buffer = getattr(sys.stdin, "buffer", None)

    def safe_send(response: dict[str, Any]) -> bool:
        # A closed stdout (client hung up) is a clean shutdown, not a
        # crash: BrokenPipeError/OSError on send ends serve() with 0.
        try:
            _send(response)
        except (BrokenPipeError, OSError, ValueError):
            return False
        return True

    # Bytes read past an oversized line's newline during the
    # drain belong to the NEXT request: push them back here.
    pending = b""

    def _read_raw(limit: int) -> bytes:
        nonlocal pending
        if pending:
            newline = pending.find(b"\n", 0, limit)
            if newline >= 0:
                raw, pending = (pending[:newline + 1],
                                pending[newline + 1:])
                return raw
            if len(pending) >= limit:
                raw, pending = pending[:limit], pending[limit:]
                return raw
            raw, pending = pending, b""
            return raw + buffer.readline(limit - len(raw))
        return buffer.readline(limit)

    def _drain_oversized() -> bool:
        """Discard to the oversized line's newline.

        Returns True when serve() must close (deadline, drain
        cap, or read error; the -32600 was already sent where
        applicable). A peer that goes silent mid-line must not
        pin the server: peek()/readline() on a blocking buffer
        defeat any select deadline (peek itself blocks for the
        next byte), so the fd goes non-blocking for the drain
        and each chunk waits in select with its own deadline.
        Streams without a selectable fd (BytesIO in tests,
        Windows pipes) keep the bounded readline drain.
        """
        nonlocal pending
        drained = 0

        def _too_large_close() -> bool:
            safe_send({"jsonrpc": "2.0", "id": None,
                       "error": {"code": -32600,
                                 "message": "request too large; "
                                            "closing connection"}})
            return True

        fd = None
        flags = None
        try:
            import fcntl as _fcntl
            import os as _os
            fd = buffer.fileno()
            flags = _fcntl.fcntl(fd, _fcntl.F_GETFL)
            _fcntl.fcntl(fd, _fcntl.F_SETFL, flags | _os.O_NONBLOCK)
        except Exception:
            fd = None
        if fd is None:
            while True:
                try:
                    chunk = _read_raw(MAX_LINE_BYTES + 2)
                except (ValueError, OSError):
                    return True
                if not chunk or chunk.endswith(b"\n"):
                    return False
                drained += len(chunk)
                if drained > MAX_DRAIN_BYTES:
                    return _too_large_close()
        import select as _select
        import time as _time
        try:
            deadline = _time.monotonic() + DRAIN_DEADLINE_SECONDS
            while True:
                # Data already in Python's buffer is invisible
                # to select on the fd; peek first (the fd is
                # non-blocking now, so peek cannot pin either).
                try:
                    buffered = bool(buffer.peek(1))
                except Exception:
                    buffered = False
                if not buffered:
                    remaining = deadline - _time.monotonic()
                    if remaining <= 0 or not _select.select(
                            [fd], [], [], remaining)[0]:
                        return _too_large_close()
                try:
                    chunk = buffer.read1(MAX_LINE_BYTES + 2)
                except BlockingIOError:
                    continue  # spurious wakeup; deadline stands
                except (ValueError, OSError):
                    return True
                if not chunk:
                    return False  # EOF mid-line: drain complete
                deadline = _time.monotonic() + DRAIN_DEADLINE_SECONDS
                newline = chunk.find(b"\n")
                if newline >= 0:
                    pending = chunk[newline + 1:] + pending
                    return False
                drained += len(chunk)
                if drained > MAX_DRAIN_BYTES:
                    return _too_large_close()
        finally:
            try:
                import fcntl as _fcntl
                _fcntl.fcntl(fd, _fcntl.F_SETFL, flags)
            except Exception:
                pass

    first_line = True
    while True:
        if buffer is not None:
            try:
                raw = _read_raw(MAX_LINE_BYTES + 2)
            except (ValueError, OSError):
                return 0  # closed stdin: clean shutdown
            if not raw:
                break
            oversized = len(raw) > MAX_LINE_BYTES and not raw.endswith(b"\n")
            if oversized and _drain_oversized():
                return 0
            if oversized:
                # The bounded read cut mid-character: decoding the
                # prefix reported a valid-UTF-8 oversized line as
                # "not UTF-8" (-32700) instead of too-large.
                line = ""
            else:
                try:
                    line = raw.decode(
                        "utf-8-sig" if first_line else "utf-8")
                except UnicodeDecodeError:
                    if not safe_send({"jsonrpc": "2.0", "id": None,
                           "error": {"code": -32700,
                                     "message": "parse error: line is not UTF-8"}}):
                        return 0
                    continue
        else:  # text stream without .buffer (tests/embedders)
            try:
                line = sys.stdin.readline(MAX_LINE_CHARS + 2)
            except (ValueError, OSError):
                return 0  # closed stdin: clean shutdown
            if not line:
                break
            oversized = len(line) > MAX_LINE_CHARS and not line.endswith("\n")
            drained = 0
            while oversized:
                try:
                    chunk = sys.stdin.readline(MAX_LINE_CHARS + 2)
                except (ValueError, OSError):
                    return 0  # closed stdin mid-drain: clean shutdown
                if not chunk or chunk.endswith("\n"):
                    break
                drained += len(chunk)
                if drained > MAX_DRAIN_BYTES:
                    safe_send({"jsonrpc": "2.0", "id": None,
                               "error": {"code": -32600,
                                         "message": "request too large; "
                                         "closing connection"}})
                    return 0
        first_line = False
        line = line.strip().lstrip("\ufeff")
        if not line and not oversized:
            continue
        if oversized or len(line) > MAX_LINE_CHARS:
            if not safe_send({"jsonrpc": "2.0", "id": None,
                   "error": {"code": -32600,
                             "message": f"request too large (cap {MAX_LINE_CHARS} chars)"}}):
                return 0
            continue
        try:
            # parse_constant rejects NaN/Infinity, which Python's json
            # otherwise accepts and re-emits as invalid JSON.
            def _reject_constant(value):
                raise ValueError(f"invalid JSON constant: {value}")
            request = json.loads(line, parse_constant=_reject_constant)
        except (ValueError, RecursionError, UnicodeError):
            if not safe_send({"jsonrpc": "2.0", "id": None,
                   "error": {"code": -32700, "message": "parse error"}}):
                return 0
            continue
        try:
            response = handle(request)
        except (RecursionError, UnicodeError) as exc:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32603,
                                  "message": f"internal error: {type(exc).__name__}"}}
        except Exception as exc:  # one bad line must not kill the server
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32603,
                                  "message": str(exc)[:500]}}
        if response is not None:
            try:
                sent = safe_send(response)
            except (ValueError, RecursionError, UnicodeError):
                sent = safe_send({"jsonrpc": "2.0", "id": None,
                       "error": {"code": -32603,
                                 "message": "internal error: unserializable result"}})
            if not sent:
                return 0
    return 0
