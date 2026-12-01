"""OpenAI Agents SDK adapter.

Signature checks request ``strict_mode=False``. Strict-validity checks and the
default tool loop use ``strict_mode=True``, which is the SDK default.
The loop is ``Runner`` plus ``agents.testing.model.ScriptedModel`` — no API call.
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import json
import logging
from typing import Any

from agents import Agent, Runner, function_tool, set_tracing_disabled
from agents.items import ToolCallOutputItem
from agents.testing.model import ScriptedModel, assistant_message, function_call
from agents.tool_context import ToolContext

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation


class OpenAIAgentsAdapter(FrameworkAdapter):
    name = "openai-agents"
    anthropic_unavailable = (
        "openai-agents function_tool exposes params_json_schema for Chat Completions. "
        "0.26.1 has no converter that emits an Anthropic tool with input_schema."
    )
    mcp_unavailable = (
        "openai-agents 0.26.1 is an MCP client. MCPServer.list_tools reads a server's "
        "tools and MCPUtil.to_function_tool copies inputSchema onto a FunctionTool. "
        "The SDK does not serve a function_tool as an MCP tools/list Tool."
    )

    def version(self) -> str:
        return importlib.metadata.version("openai-agents")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        set_tracing_disabled(True)
        _quiet_sdk_logs()
        tool = function_tool(fn, strict_mode=strict)
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.params_json_schema,
                "strict": bool(tool.strict_json_schema),
            },
        }

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        set_tracing_disabled(True)
        _quiet_sdk_logs()
        tool = function_tool(fn)
        payload = raw_arguments if raw_arguments is not None else json.dumps(arguments or {})
        context = ToolContext(
            context=None,
            tool_name=tool.name,
            tool_call_id="call_err",
            tool_arguments=payload,
        )
        try:
            result = asyncio.run(tool.on_invoke_tool(context, payload))
        except Exception as exc:
            return ErrorObservation(
                message=f"{type(exc).__name__}: {exc}",
                returned_to_model=False,
                exception_type=type(exc).__name__,
            )
        return ErrorObservation(message=str(result), returned_to_model=True)

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        set_tracing_disabled(True)
        _quiet_sdk_logs()
        wrapped = [function_tool(fn) for fn in tools]
        scripted = [
            function_call(
                call.name,
                call.raw_arguments if call.raw_arguments is not None else dict(call.arguments or {}),
                call_id=call.call_id,
            )
            for call in calls
        ]
        model = ScriptedModel([scripted, [assistant_message("done")]])
        agent = Agent(
            name="toolcompat",
            instructions="Use the provided tools.",
            tools=wrapped,
            model=model,
        )
        channel = "openai-agents Runner + ScriptedModel"
        try:
            result = Runner.run_sync(agent, "run the scripted tool turn", max_turns=4)
            model.assert_complete()
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        messages = [str(item.output) for item in result.new_items if isinstance(item, ToolCallOutputItem)]
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[],
            channel=channel,
        )


def adapter() -> OpenAIAgentsAdapter:
    return OpenAIAgentsAdapter()


def _quiet_sdk_logs() -> None:
    # Tool failures are expected benchmark inputs. The SDK warns when it records
    # them outside a tracing span; that warning is not part of the score.
    logging.getLogger("openai.agents").setLevel(logging.ERROR)
