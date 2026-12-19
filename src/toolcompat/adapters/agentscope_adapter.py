"""AgentScope adapter.

``FunctionTool`` builds ``input_schema`` from annotations and the docstring.
``Toolkit.get_tool_schemas`` wraps that schema as an OpenAI function tool,
which is what the agent sends. The loop is ``Toolkit.call_tool`` with a
scripted ``ToolCallBlock``. That is the tool half of the agent turn: unknown
tools, schema repair, and exceptions become ``ToolChunk`` text rather than a
raised error. Tools are registered with an explicit ALLOW permission so the
benchmark is not blocked on an interactive confirmation.

AgentScope 2.0.12 has no Anthropic tool converter. ``MCPTool`` adapts tools
received from an MCP client; local functions are not listed as MCP tools.
There is no public fake chat model that is smaller than a full provider
client, so the scripted block is passed to the toolkit the agent would call
after the model returns.
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import json
from typing import Any

from agentscope.message import ToolCallBlock
from agentscope.permission import PermissionBehavior, PermissionDecision
from agentscope.state import AgentState
from agentscope.tool import FunctionTool, Toolkit, ToolResponse

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation

_ALLOW = PermissionDecision(behavior=PermissionBehavior.ALLOW, message="toolcompat benchmark")


class AgentScopeAdapter(FrameworkAdapter):
    name = "agentscope"
    anthropic_unavailable = (
        "AgentScope 2.0.12 FunctionTool.input_schema is a JSON Schema object wrapped "
        "as an OpenAI function by Toolkit.get_tool_schemas. There is no Anthropic input_schema converter."
    )
    mcp_unavailable = (
        "AgentScope 2.0.12 MCPTool adapts tools listed by an MCP client. "
        "A local FunctionTool is not published as an MCP tools/list Tool with inputSchema."
    )

    def version(self) -> str:
        return importlib.metadata.version("agentscope")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del strict  # AgentScope has no strict-mode switch.
        return asyncio.run(_schema(fn))

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        call = LoopCall(
            name=fn.__name__,
            arguments=arguments,
            raw_arguments=raw_arguments,
            call_id="call_err",
        )
        observed = self.run_loop([fn], [call])
        message = "\n".join(observed.messages) if observed.messages else (observed.error or "")
        return ErrorObservation(
            message=message,
            returned_to_model=observed.completed and observed.returned_to_model,
        )

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        return asyncio.run(_run(tools, calls))


def adapter() -> AgentScopeAdapter:
    return AgentScopeAdapter()


async def _schema(fn: Any) -> dict[str, Any]:
    toolkit = await _toolkit([fn])
    schemas = await toolkit.get_tool_schemas()
    matched = [item for item in schemas if item.get("function", {}).get("name") == fn.__name__]
    if not matched:
        raise RuntimeError(f"agentscope did not register {fn.__name__}")
    return matched[0]


async def _run(tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
    toolkit = await _toolkit(tools)
    state = AgentState()
    messages: list[str] = []
    channel = "agentscope.Toolkit.call_tool + scripted ToolCallBlock"
    try:
        for call in calls:
            raw = json.dumps(dict(call.arguments or {}))
            if call.raw_arguments is not None:
                raw = call.raw_arguments
            block = ToolCallBlock(id=call.call_id, name=call.name, input=raw)
            response: ToolResponse | None = None
            async for item in toolkit.call_tool(block, state):
                if isinstance(item, ToolResponse):
                    response = item
            if response is not None:
                messages.append(_response_text(response))
    except Exception as exc:
        return LoopObservation(
            completed=False,
            returned_to_model=False,
            messages=messages,
            executed=[],
            error=f"{type(exc).__name__}: {exc}",
            channel=channel,
        )
    return LoopObservation(
        completed=True,
        returned_to_model=True,
        messages=messages,
        executed=[],
        channel=channel,
    )


async def _toolkit(tools: list[Any]) -> Toolkit:
    toolkit = Toolkit()
    await toolkit.add_tool([FunctionTool(fn, permission=_ALLOW) for fn in tools])
    return toolkit


def _response_text(response: ToolResponse) -> str:
    parts: list[str] = []
    for block in response.content:
        text = getattr(block, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "\n".join(parts)
