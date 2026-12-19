"""smolagents adapter.

``@tool`` parses the function and ``get_tool_json_schema`` is the OpenAI tool
document ``ToolCallingAgent`` sends. The loop is that agent plus a ``Model``
subclass whose ``generate`` returns the scripted tool calls, then a final
answer with no tool calls. Agent errors are stored on the step and fed back
into the next ``generate`` call, which is the model-visible channel.

smolagents only loads MCP tools (``ToolCollection.from_mcp``). It does not
emit an MCP ``inputSchema`` or an Anthropic ``input_schema``.
"""

from __future__ import annotations

import importlib.metadata
import logging
from typing import Any

from smolagents import ToolCallingAgent
from smolagents.agents import ActionStep
from smolagents.models import (
    ChatMessage,
    ChatMessageToolCall,
    ChatMessageToolCallFunction,
    MessageRole,
    Model,
)
from smolagents.tools import tool as smol_tool

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation

# Tool failures are expected inputs. The default agent logger is noisy in CI.
logging.getLogger("smolagents").setLevel(logging.ERROR)


class SmolagentsAdapter(FrameworkAdapter):
    name = "smolagents"
    anthropic_unavailable = (
        "smolagents 1.26.0 builds an OpenAI function schema in get_tool_json_schema. "
        "It has no Anthropic input_schema converter."
    )
    mcp_unavailable = (
        "smolagents 1.26.0 loads MCP tools with ToolCollection.from_mcp (an MCP client "
        "via mcpadapt). It does not publish a @tool as an MCP Tool.inputSchema."
    )

    def version(self) -> str:
        return importlib.metadata.version("smolagents")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del strict  # smolagents has no strict-mode switch.
        from smolagents.models import get_tool_json_schema

        wrapped = smol_tool(fn)
        schema = get_tool_json_schema(wrapped)
        if not isinstance(schema, dict):
            raise TypeError("get_tool_json_schema did not return a dict")
        return schema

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
        wrapped = [smol_tool(fn) for fn in tools]
        model = _ScriptedModel(calls)
        agent = ToolCallingAgent(tools=wrapped, model=model, max_steps=4, verbosity_level=-1)
        channel = "smolagents.ToolCallingAgent + scripted Model"
        try:
            agent.run("run the scripted tool turn")
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        messages: list[str] = []
        for step in agent.memory.steps:
            if not isinstance(step, ActionStep):
                continue
            if step.observations and not _is_final_answer(step):
                messages.append(str(step.observations))
            if step.error is not None:
                messages.append(str(step.error))
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[],
            channel=channel,
        )


def _is_final_answer(step: ActionStep) -> bool:
    """The scripted ``final_answer`` call's observation is the answer, not a tool result."""
    return any(getattr(call, "name", None) == "final_answer" for call in step.tool_calls or [])


def adapter() -> SmolagentsAdapter:
    return SmolagentsAdapter()


class _ScriptedModel(Model):
    def __init__(self, calls: list[LoopCall]) -> None:
        super().__init__(model_id="toolcompat-scripted")
        self._calls = calls
        self._sent = False

    def generate(self, messages: list[Any], **kwargs: Any) -> ChatMessage:
        del messages, kwargs
        if self._sent:
            # ToolCallingAgent ends a run when the model calls the built-in
            # ``final_answer`` tool. A plain text reply with no tool calls is
            # parsed as a tool call, fails ("does not contain any JSON blob"),
            # and is retried until max_steps, which polluted every observation.
            return ChatMessage(
                role=MessageRole.ASSISTANT,
                content="",
                tool_calls=[
                    ChatMessageToolCall(
                        id="call_final",
                        type="function",
                        function=ChatMessageToolCallFunction(
                            name="final_answer", arguments={"answer": "done"}
                        ),
                    )
                ],
            )
        self._sent = True
        tool_calls = []
        for call in self._calls:
            arguments: Any = (
                call.raw_arguments if call.raw_arguments is not None else dict(call.arguments or {})
            )
            tool_calls.append(
                ChatMessageToolCall(
                    id=call.call_id,
                    type="function",
                    function=ChatMessageToolCallFunction(name=call.name, arguments=arguments),
                )
            )
        return ChatMessage(role=MessageRole.ASSISTANT, content="", tool_calls=tool_calls)
