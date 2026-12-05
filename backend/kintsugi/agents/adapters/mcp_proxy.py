"""Minimal MCP-style JSON-RPC request validation."""
from typing import Any


def validate_json_rpc(request: dict[str, Any]) -> dict[str, Any]:
    """Validate JSON-RPC 2.0 tool-call shape without executing arbitrary code."""
    if request.get("jsonrpc") != "2.0" or not isinstance(request.get("id"), (str, int)):
        raise ValueError("invalid JSON-RPC envelope")
    if request.get("method") != "tools/call":
        raise ValueError("only tools/call is supported")
    params = request.get("params")
    if not isinstance(params, dict) or not isinstance(params.get("name"), str):
        raise ValueError("tool call requires params.name")
    arguments = params.get("arguments", {})
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")
    return {"tool": params["name"], "arguments": arguments, "id": request["id"]}
