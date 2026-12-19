"""FastMCP adapter.

FastMCP is the reference MCP server library. ``FastMCP.tool`` plus
``list_tools`` and ``Tool.to_mcp_tool`` is the document a client receives from
``tools/list``. The Python SDK v2 attribute is ``input_schema``; the wire field
is ``inputSchema``. This adapter serializes with aliases so the checker sees
the spec document.

OpenAI output is that same ``inputSchema`` placed under ``function.parameters``.
FastMCP does not emit an Anthropic tool, and it does not host a model loop.
Loop cases are ``n/a``.

Error text is what ``_on_call_tool`` returns to a client: unknown tools and
``FastMCPError`` (validation, tool failures) become a ``CallToolResult`` with
``isError`` true rather than a protocol exception.
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import json
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import FastMCPError, NotFoundError

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation


class FastMCPAdapter(FrameworkAdapter):
    name = "fastmcp"
    anthropic_unavailable = (
        "FastMCP 4.2.6 publishes MCP tools via tools/list. "
        "It has no converter that emits an Anthropic tool with input_schema."
    )
    loop_not_applicable = (
        "FastMCP is an MCP server. It executes tools for a client and does not host a model tool loop, "
        "so there is no scripted model turn to score."
    )

    def version(self) -> str:
        return importlib.metadata.version("fastmcp")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del strict  # FastMCP does not have an OpenAI strict-mode switch.
        document = asyncio.run(_mcp_document(fn))
        return {
            "type": "function",
            "function": {
                "name": document["name"],
                "description": document.get("description") or "",
                "parameters": document["inputSchema"],
            },
        }

    def to_mcp_schema(self, fn: Any) -> dict[str, Any]:
        return asyncio.run(_mcp_document(fn))

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        return asyncio.run(_probe(fn, arguments, raw_arguments))


def adapter() -> FastMCPAdapter:
    return FastMCPAdapter()


async def _mcp_document(fn: Any) -> dict[str, Any]:
    server = FastMCP("toolcompat")
    server.tool(fn)
    listed = await server.list_tools()
    matched = [tool for tool in listed if tool.name == fn.__name__]
    if not matched:
        raise RuntimeError(f"fastmcp did not list {fn.__name__}")
    mcp_tool = matched[0].to_mcp_tool()
    if hasattr(mcp_tool, "model_dump"):
        payload = mcp_tool.model_dump(by_alias=True, mode="json", exclude_none=True)
    else:
        payload = {
            "name": mcp_tool.name,
            "description": getattr(mcp_tool, "description", "") or "",
            "inputSchema": getattr(mcp_tool, "input_schema", None) or getattr(mcp_tool, "inputSchema", None),
        }
    if not isinstance(payload, dict):
        raise TypeError("to_mcp_tool did not serialize to an object")
    if "inputSchema" not in payload and "input_schema" in payload:
        payload["inputSchema"] = payload.pop("input_schema")
    return payload


async def _probe(
    fn: Any,
    arguments: dict[str, Any] | None,
    raw_arguments: str | None,
) -> ErrorObservation:
    server = FastMCP("toolcompat")
    server.tool(fn)
    if raw_arguments is not None:
        try:
            parsed = json.loads(raw_arguments)
        except json.JSONDecodeError as exc:
            # MCP tool arguments are a JSON object on the wire. A non-JSON
            # string never becomes a tools/call params.arguments object.
            return ErrorObservation(
                message=(
                    f"FastMCP tools/call did not run: arguments must be a JSON object, "
                    f"got invalid JSON ({exc.msg})."
                ),
                returned_to_model=False,
            )
        if not isinstance(parsed, dict):
            return ErrorObservation(
                message="FastMCP tools/call arguments must be a JSON object.",
                returned_to_model=False,
            )
        arguments = parsed
    try:
        result = await server.call_tool(fn.__name__, dict(arguments or {}))
    except NotFoundError as exc:
        return ErrorObservation(message=f"Unknown tool: {exc}", returned_to_model=True)
    except FastMCPError as exc:
        return ErrorObservation(
            message=str(exc),
            returned_to_model=True,
            exception_type=type(exc).__name__,
        )
    except Exception as exc:
        return ErrorObservation(
            message=f"{type(exc).__name__}: {exc}",
            returned_to_model=False,
            exception_type=type(exc).__name__,
        )
    text = _result_text(result)
    is_error = bool(getattr(result, "is_error", False))
    if is_error or text:
        return ErrorObservation(message=text, returned_to_model=True)
    return ErrorObservation(message="", returned_to_model=True)


def _result_text(result: Any) -> str:
    content = getattr(result, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            text = block if isinstance(block, str) else getattr(block, "text", None)
            if isinstance(text, str):
                parts.append(text)
        if parts:
            return "\n".join(parts)
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return json.dumps(structured)
    return str(result)
