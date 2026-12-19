"""DSPy adapter. Schemas come from ``dspy.Tool.as_function_tool``.

The loop hook calls ``ReAct._execute_tool_calls`` with scripted ``ToolCalls``.
That is the framework's tool-turn body; it does not call a language model.
"""

from __future__ import annotations

import importlib.metadata
from typing import Any

import dspy
from dspy.adapters.types.tool import ToolCalls

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation


class _Task(dspy.Signature):
    """Complete the request."""

    request: str = dspy.InputField()
    answer: str = dspy.OutputField()


class DSPyAdapter(FrameworkAdapter):
    name = "dspy"
    anthropic_unavailable = (
        "DSPy Tool.as_function_tool emits an OpenAI function tool only. "
        "DSPy 3.5.0 has no API that emits an Anthropic tool with input_schema."
    )
    mcp_unavailable = (
        "DSPy 3.5.0 does not publish a Python callable as an MCP tools/list Tool. "
        "Its optional mcp extra only connects to an MCP server as a client."
    )

    def version(self) -> str:
        return importlib.metadata.version("dspy")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del strict  # DSPy has no strict-mode switch; the only schema is scored as-is.
        native = dspy.Tool(fn).as_function_tool()
        parameters = native.parameters if isinstance(native.parameters, dict) else {}
        return {
            "type": "function",
            "function": {
                "name": native.name,
                "description": native.description or "",
                "parameters": parameters,
            },
        }

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        observed = self.run_loop(
            [fn],
            [
                LoopCall(
                    name=fn.__name__,
                    arguments=arguments,
                    raw_arguments=raw_arguments,
                    call_id="call_err",
                )
            ],
        )
        message = "\n".join(observed.messages) if observed.messages else (observed.error or "")
        return ErrorObservation(
            message=message,
            returned_to_model=observed.completed and observed.returned_to_model,
        )

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        agent = dspy.ReAct(_Task, tools=list(tools))
        payload = [_call_payload(call) for call in calls]
        try:
            tool_calls = ToolCalls.model_validate(payload)
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel="dspy.ToolCalls.model_validate",
            )
        results, _final = agent._execute_tool_calls(tool_calls)
        messages = [str(item.value) for item in results.tool_call_results]
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[item.name for item in results.tool_call_results if not item.is_error],
            channel="dspy.ReAct._execute_tool_calls",
        )


def adapter() -> DSPyAdapter:
    return DSPyAdapter()


def _call_payload(call: LoopCall) -> dict[str, Any]:
    arguments: Any = call.raw_arguments if call.raw_arguments is not None else dict(call.arguments or {})
    return {"name": call.name, "args": arguments, "id": call.call_id}
