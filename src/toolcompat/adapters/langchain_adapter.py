"""LangChain adapter.

Schemas come from ``StructuredTool`` and ``convert_to_openai_tool``. Anthropic
tools come from ``langchain_anthropic.convert_to_anthropic_tool``. MCP tools
come from ``langchain_mcp_adapters.tools.to_fastmcp``, which is the library's
LangChain-tool to MCP-tool conversion; the parameters object is the MCP
``inputSchema``.

Loops use LangGraph ``create_react_agent`` and a ``GenericFakeChatModel`` that
only replays scripted messages. ``langchain-core`` has no agent loop; LangGraph
is the loop, so these cases are no longer skipped.
"""

from __future__ import annotations

import importlib.metadata
import json
import warnings
from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.prebuilt import ToolNode, create_react_agent

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation

_ANTHROPIC_MISSING = (
    "langchain-anthropic is not installed. langchain-core has no Anthropic tool converter; "
    "convert_to_anthropic_tool lives in langchain_anthropic."
)
_MCP_MISSING = (
    "langchain-mcp-adapters is not installed. That package's to_fastmcp is the "
    "LangChain tool to MCP tool conversion. Without it there is no inputSchema path."
)


class _FakeToolModel(GenericFakeChatModel):
    """Replay scripted messages. bind_tools is a no-op so the agent can build."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> _FakeToolModel:
        del tools, kwargs
        return self


class LangChainAdapter(FrameworkAdapter):
    name = "langchain"
    anthropic_unavailable = _ANTHROPIC_MISSING
    mcp_unavailable = _MCP_MISSING

    def version(self) -> str:
        return importlib.metadata.version("langchain-core")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        tool = StructuredTool.from_function(fn, parse_docstring=True)
        converted = convert_to_openai_tool(tool, strict=True if strict else None)
        if not isinstance(converted, dict):
            raise TypeError("convert_to_openai_tool did not return a dict")
        return converted

    def to_anthropic_schema(self, fn: Any) -> dict[str, Any] | None:
        try:
            from langchain_anthropic import convert_to_anthropic_tool
        except ImportError:
            return None
        tool = StructuredTool.from_function(fn, parse_docstring=True)
        converted = convert_to_anthropic_tool(tool)
        if not isinstance(converted, dict):
            raise TypeError("convert_to_anthropic_tool did not return a mapping")
        return dict(converted)

    def to_mcp_schema(self, fn: Any) -> dict[str, Any] | None:
        try:
            from langchain_mcp_adapters.tools import to_fastmcp
        except ImportError:
            return None
        tool = StructuredTool.from_function(fn, parse_docstring=True)
        mcp_tool = to_fastmcp(tool)
        parameters = getattr(mcp_tool, "parameters", None)
        if not isinstance(parameters, dict):
            raise TypeError("to_fastmcp did not attach a parameters schema")
        return {
            "name": mcp_tool.name,
            "description": mcp_tool.description or "",
            "inputSchema": parameters,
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
            exception_type=None if observed.completed else "LoopError",
        )

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        channel = "langgraph.prebuilt.create_react_agent + GenericFakeChatModel"
        try:
            structured = [StructuredTool.from_function(fn, parse_docstring=True) for fn in tools]
            scripted = _scripted_message(calls)
            model = _FakeToolModel(messages=iter([scripted, AIMessage(content="done")]))
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="create_react_agent has been moved")
                # ToolNode is the tool-execution node; create_react_agent drives it
                # with the scripted chat model.
                agent = create_react_agent(model, ToolNode(structured))
                result = agent.invoke({"messages": [("user", "run the scripted tool turn")]})
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        messages = [
            _message_text(item) for item in result.get("messages", []) if isinstance(item, ToolMessage)
        ]
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[],
            channel=channel,
        )


def adapter() -> LangChainAdapter:
    return LangChainAdapter()


def _scripted_message(calls: list[LoopCall]) -> AIMessage:
    """Build the AIMessage a provider integration would produce for these calls.

    Providers hand LangChain tool arguments as a JSON string in
    ``additional_kwargs["tool_calls"]``. ``AIMessage`` parses that string with
    ``default_tool_parser``: valid JSON becomes a ``tool_calls`` entry, and
    arguments that are not JSON become an ``invalid_tool_calls`` entry. Putting a
    raw non-JSON string straight into ``tool_calls[*].args`` is not something a
    provider does; it fails ``AIMessage`` validation before the agent runs.
    """
    raw_tool_calls: list[dict[str, Any]] = []
    for call in calls:
        if call.raw_arguments is not None:
            arguments = call.raw_arguments
        else:
            arguments = json.dumps(dict(call.arguments or {}))
        raw_tool_calls.append(
            {
                "id": call.call_id,
                "type": "function",
                "function": {"name": call.name, "arguments": arguments},
            }
        )
    return AIMessage(content="", additional_kwargs={"tool_calls": raw_tool_calls})


def _message_text(message: ToolMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "\n".join(parts)
    return str(content)
