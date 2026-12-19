"""MCP server (stdio, JSON-RPC 2.0) exposing ReelForge to any agent.

Tools: prompts search, scene search/show, benchmark, styles, SEO pack
shape and self-check. Read-only planning surface — renders stay in the
CLI so a human approves every heavy operation.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .benchmark import benchmark_report
from .prompts import PROMPTS as all_prompts_list

def all_prompts():
    return all_prompts_list
from .scenes import get_scene, library_stats, search_scenes
from .cinema import TEMPLATES as CINEMA_TEMPLATES, build_plan as cinema_plan
from .styles import STYLES

TOOLS = [
    {"name": "reelforge_prompts_search", "description": "Search the 100 curated briefs",
     "inputSchema": {"type": "object", "properties": {"term": {"type": "string"}},
                     "required": ["term"]}},
    {"name": "reelforge_scenes_search", "description": "Search the 768-scene library",
     "inputSchema": {"type": "object", "properties": {"term": {"type": "string"}},
                     "required": ["term"]}},
    {"name": "reelforge_scene_show", "description": "Full prompt for one scene id",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}},
                     "required": ["id"]}},
    {"name": "reelforge_benchmark", "description": "Feature checklist vs adoption",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "reelforge_styles", "description": "24 one-command editing styles",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "reelforge_stats", "description": "Library counts",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "reelforge_cinema_templates",
     "description": "52 cinema product-film templates",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "reelforge_ecosystem",
     "description": "3 onboarding modes + companion repo catalog (consent-gated)",
     "inputSchema": {"type": "object", "properties": {
         "mode": {"type": "integer"}}}},
    {"name": "reelforge_cinema_plan",
     "description": "Build a cinema scene plan from template names",
     "inputSchema": {"type": "object", "properties": {
         "templates": {"type": "array", "items": {"type": "string"}},
         "title": {"type": "string"}}, "required": ["templates"]}},
]


MAX_TERM_CHARS = 200
MAX_LINE_CHARS = 1_000_000


def _require_str(arguments: dict[str, Any], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} is required (non-empty string): {value!r}")
    if len(value) > MAX_TERM_CHARS:
        raise ValueError(f"{key} too long: {len(value)} chars (cap {MAX_TERM_CHARS})")
    return value


def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    if not isinstance(name, str) or not name:
        raise ValueError(f"tool name must be a non-empty string: {name!r}")
    if not isinstance(arguments, dict):
        raise ValueError(f"tool arguments must be an object: {arguments!r}")
    if name == "reelforge_prompts_search":
        term = _require_str(arguments, "term").lower()
        return [p for p in all_prompts()
                if term in (p["id"] + p["title"] + p["category"]).lower()][:20]
    if name == "reelforge_scenes_search":
        return search_scenes(_require_str(arguments, "term"))[:20]
    if name == "reelforge_scene_show":
        return get_scene(_require_str(arguments, "id"))
    if name == "reelforge_ecosystem":
        from . import ecosystem as eco
        mode = arguments.get("mode") or 0
        if isinstance(mode, bool) or not isinstance(mode, int) or mode not in (0, 1, 2, 3):
            raise ValueError(f"mode must be an integer 0-3: {mode!r}")
        return eco.onboard_plan(mode) if mode else {"modes": eco.MODES, "catalog": eco.catalog()}
    if name == "reelforge_benchmark":
        return benchmark_report()
    if name == "reelforge_styles":
        return list(STYLES.values())
    if name == "reelforge_stats":
        return {"prompts": len(all_prompts()), **library_stats(),
                "counted_total": len(all_prompts()) + library_stats()["scenes"],
                "cinema_templates": len(CINEMA_TEMPLATES)}
    if name == "reelforge_cinema_templates":
        return [{"name": n, "description": d, "easing": e, "camera": c,
                 "palette": pal}
                for n, (d, e, c, pal) in CINEMA_TEMPLATES.items()]
    if name == "reelforge_cinema_plan":
        templates = arguments.get("templates", [])
        if not isinstance(templates, list) or not templates or not all(
                isinstance(t, str) and t.strip() for t in templates):
            raise ValueError(
                f"templates must be a list of template names: {templates!r}")
        if len(templates) > len(CINEMA_TEMPLATES):
            raise ValueError(
                f"too many templates: {len(templates)} "
                f"(cap {len(CINEMA_TEMPLATES)})")
        title = arguments.get("title", "REELFORGE")
        if not isinstance(title, str) or len(title) > MAX_TERM_CHARS:
            raise ValueError(f"title must be a string up to {MAX_TERM_CHARS} chars")
        return cinema_plan(title, templates)
    raise ValueError(f"unknown tool {name}")


def handle(request: Any) -> dict[str, Any] | None:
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
    if not isinstance(method, str) or not method:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32600,
                          "message": "invalid request: method must be a string"}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05",
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "reelforge-claude-code",
                                 "version": __import__("reelforge").__version__}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params", {})
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "invalid params: expected object"}}
        try:
            value = call_tool(params.get("name", ""),
                              params.get("arguments", {}))
            result = {"content": [{"type": "text",
                                   "text": json.dumps(value, ensure_ascii=False, allow_nan=False)}]}
        except Exception as exc:  # surfaced to the agent, never swallowed
            result = {"content": [{"type": "text", "text": str(exc)}],
                      "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def serve() -> int:
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError, OSError):
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if len(line) > MAX_LINE_CHARS:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32600,
                                  "message": f"request too large (cap {MAX_LINE_CHARS} chars)"}}
            sys.stdout.write(json.dumps(response, ensure_ascii=True,
                                        allow_nan=False) + "\n")
            sys.stdout.flush()
            continue
        try:
            # parse_constant rejects NaN/Infinity, which Python's json
            # otherwise accepts and re-emits as invalid JSON.
            def _reject_constant(value):
                raise ValueError(f"invalid JSON constant: {value}")
            request = json.loads(line, parse_constant=_reject_constant)
        except ValueError:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "parse error"}}
        else:
            try:
                response = handle(request)
            except Exception as exc:  # one bad line must not kill the server
                response = {"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32603, "message": str(exc)}}
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=True,
                                        allow_nan=False) + "\n")
            sys.stdout.flush()
    return 0
