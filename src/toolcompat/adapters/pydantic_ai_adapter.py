"""Pydantic AI adapter.

Tool schemas are ``Tool.function_schema.json_schema``, which is the
``parameters_json_schema`` on the ``ToolDefinition`` sent to a model.
``strict=True`` sets the tool's strict flag. Pydantic AI does not rewrite the
JSON Schema for strict mode; the OpenAI mapper only adds ``function.strict``.

Anthropic output is the non-strict body of
``AnthropicModel._map_tool_definition``: ``name``, ``description``, and
``input_schema`` equal to ``parameters_json_schema``. Instantiating
``AnthropicModel`` imports the Anthropic SDK and a provider client, which this
benchmark does not need in order to score that mapping.

The loop is ``Agent.run_sync`` with ``FunctionModel``. The scripted function
emits the requested tool calls, then a text reply once it sees tool returns.

Pydantic AI's MCP support (``MCPToolset.list_tools``) lists tools that already
live on an MCP server. It does not publish an agent tool as an MCP
``inputSchema``.
"""

from __future__ import annotations

import importlib.metadata
import os
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.tools import Tool

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation


class PydanticAIAdapter(FrameworkAdapter):
    name = "pydantic-ai"
    mcp_unavailable = (
        "Pydantic AI 2.77 MCPToolset.list_tools lists tools from an MCP server and copies "
        "each input_schema onto a ToolDefinition. It does not serve a local Agent tool "
        "as an MCP tools/list Tool."
    )

    def version(self) -> str:
        return importlib.metadata.version("pydantic-ai")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        tool = Tool(fn, strict=strict)
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": dict(tool.function_schema.json_schema),
                "strict": bool(strict),
            },
        }

    def to_anthropic_schema(self, fn: Any) -> dict[str, Any]:
        tool = Tool(fn, strict=False)
        # Same mapping as AnthropicModel._map_tool_definition when strict is off.
        return {
            "name": tool.name,
            "description": tool.description or "",
            "input_schema": dict(tool.function_schema.json_schema),
        }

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
        wrapped = [Tool(fn) for fn in tools]
        channel = "pydantic_ai.Agent.run_sync + FunctionModel"

        def scripted(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
            del info
            if _has_tool_return(messages):
                return ModelResponse(parts=[TextPart(content="done")])
            parts: list[ToolCallPart] = []
            for call in calls:
                args: str | dict[str, Any] = dict(call.arguments or {})
                if call.raw_arguments is not None:
                    args = call.raw_arguments
                parts.append(ToolCallPart(tool_name=call.name, args=args, tool_call_id=call.call_id))
            return ModelResponse(parts=parts)

        agent = Agent(FunctionModel(scripted), tools=wrapped)
        try:
            result = agent.run_sync("run the scripted tool turn")
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        messages = _return_texts(result.all_messages())
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[],
            channel=channel,
        )


def adapter() -> PydanticAIAdapter:
    return PydanticAIAdapter()


def _has_tool_return(messages: list[ModelMessage]) -> bool:
    for message in messages:
        parts = getattr(message, "parts", ())
        if any(isinstance(part, ToolReturnPart) for part in parts):
            return True
    return False


def _return_texts(messages: list[ModelMessage]) -> list[str]:
    texts: list[str] = []
    for message in messages:
        for part in getattr(message, "parts", ()):
            if isinstance(part, ToolReturnPart):
                texts.append(part.model_response_str())
    return texts
