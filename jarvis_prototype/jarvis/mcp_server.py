"""Read-only MCP stdio server for safe local assistant utilities."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Any

from .assistant.extra_skills import safe_calc

TOOLS = [
    {
        "name": "calculate",
        "description": "Evaluate a basic arithmetic expression without executing code.",
        "inputSchema": {
            "type": "object",
            "properties": {"expression": {"type": "string", "maxLength": 300}},
            "required": ["expression"],
            "additionalProperties": False,
        },
    },
    {
        "name": "current_datetime",
        "description": "Get the local system date and time.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def _call_tool(name: str, arguments: Any) -> str:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    if name == "calculate":
        expression = arguments.get("expression")
        if not isinstance(expression, str) or len(expression) > 300:
            raise ValueError("Provide an arithmetic expression of at most 300 characters.")
        return str(safe_calc(expression))
    if name == "current_datetime":
        if arguments:
            raise ValueError("This tool takes no arguments.")
        return datetime.now().astimezone().isoformat(timespec="seconds")
    raise ValueError("Unknown tool.")


def _dispatch(message: Any) -> dict[str, Any] | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return None
    method = message.get("method")
    request_id = message.get("id")
    if method == "notifications/initialized" or request_id is None:
        return None
    result: dict[str, Any]
    if method == "initialize":
        result = {
            "protocolVersion": "2025-03-26",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "butler-local", "version": "1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params")
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "Invalid params"}}
        try:
            text = _call_tool(params.get("name"), params.get("arguments", {}))
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except (ValueError, TypeError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
            result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def serve(input_stream=sys.stdin, output_stream=sys.stdout) -> None:
    """Read newline-delimited JSON-RPC requests; protocol responses go only to stdout."""
    for line in input_stream:
        try:
            message = json.loads(line)
            response = _dispatch(message)
        except (json.JSONDecodeError, UnicodeError):
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if response is not None:
            output_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
            output_stream.flush()
