"""CrewAI adapter.

Schemas are the native function-calling tools ``Agent`` sends to the model:
``crewai.utilities.agent_utils.convert_tools_to_openai_schema`` turns each
``@tool`` into an OpenAI tool and always sets ``"strict": true``. That document,
not the raw ``args_schema.model_json_schema()``, is what the model receives, so
it is what the signature and strict cases score. CrewAI has no non-strict switch.

The loop is ``Agent.kickoff`` with a ``BaseLLM`` that reports
``supports_function_calling() == True``. The executor then uses native tool
calling: it passes the OpenAI tools to ``llm.call``, a returned list of
``{id, type, function: {name, arguments}}`` objects is executed, and each result
is appended as a ``role: "tool"`` message that the next ``call`` sees. The
adapter records exactly those tool messages, i.e. what the model would read.

(The previous adapter drove the deprecated, text-only ``LiteAgent`` ReAct loop,
which cannot return native tool calls and only runs one action per turn.)

CrewAI's MCP integration (``Agent.get_mcp_tools``) only consumes MCP servers.
It does not publish a Python tool as an MCP ``inputSchema``. There is no
Anthropic tool converter.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
from typing import Any

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from crewai import Agent
from crewai.llms.base_llm import BaseLLM
from crewai.tools import tool as crew_tool
from crewai.utilities.agent_utils import convert_tools_to_openai_schema

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation


class CrewAIAdapter(FrameworkAdapter):
    name = "crewai"
    anthropic_unavailable = (
        "CrewAI tools expose a Pydantic args schema for the agent's own tool calling. "
        "CrewAI 1.15.47 has no converter that emits an Anthropic tool with input_schema."
    )
    mcp_unavailable = (
        "CrewAI 1.15.47 loads MCP servers through Agent.get_mcp_tools (an MCP client). "
        "It does not list a local @tool as an MCP Tool with inputSchema."
    )

    def version(self) -> str:
        return importlib.metadata.version("crewai")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del strict  # CrewAI has no strict switch: native tool calling always sends strict=true.
        wrapped = crew_tool(fn)
        openai_tools, _, _ = convert_tools_to_openai_schema([wrapped])
        if not openai_tools or not isinstance(openai_tools[0], dict):
            raise TypeError("convert_tools_to_openai_schema returned no tool")
        schema = dict(openai_tools[0])
        function = schema.get("function")
        if isinstance(function, dict) and function.get("parameters") == {}:
            # convert_tools_to_openai_schema swallows schema errors and sends
            # ``"parameters": {}``. Re-raise the underlying error so the result
            # records why (for postponed annotations: PydanticUserError
            # "... is not fully defined"). Every real args schema is an object.
            wrapped.args_schema.model_json_schema()
            raise RuntimeError("CrewAI sent an empty parameters object")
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
        if not observed.completed:
            return ErrorObservation(
                message=observed.error or "",
                returned_to_model=False,
                exception_type="LoopError",
            )
        message = "\n".join(observed.messages)
        return ErrorObservation(
            message=message,
            returned_to_model=observed.returned_to_model and bool(observed.messages),
        )

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        wrapped = [crew_tool(fn) for fn in tools]
        model = _ScriptedLLM(calls)
        channel = "crewai.Agent.kickoff + scripted native-tool-calling BaseLLM"
        try:
            agent = Agent(
                role="toolcompat",
                goal="Execute the scripted tool turn.",
                backstory="A deterministic benchmark agent.",
                llm=model,
                tools=wrapped,
                verbose=False,
                max_iter=4,
            )
            agent.kickoff("run the scripted tool turn")
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        return LoopObservation(
            completed=True,
            returned_to_model=model.saw_tool_results,
            messages=list(model.tool_messages),
            executed=[],
            channel=channel,
        )


def adapter() -> CrewAIAdapter:
    return CrewAIAdapter()


class _ScriptedLLM(BaseLLM):
    """Return one native tool-call list, then the string ``done``.

    Tool results are read from the ``role: "tool"`` messages of later calls,
    which is the channel the model sees them on.
    """

    model: str = "toolcompat-scripted"

    def __init__(self, calls: list[LoopCall]) -> None:
        super().__init__(model="toolcompat-scripted", temperature=0)
        self._calls = calls
        self._turns = 0
        self.tool_messages: list[str] = []
        self.saw_tool_results = False

    def supports_function_calling(self) -> bool:
        return True

    def supports_stop_words(self) -> bool:
        return False

    def call(
        self,
        messages: str | list[Any],
        tools: list[dict[str, Any]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any = None,
        from_agent: Any = None,
        response_model: type | None = None,
    ) -> Any:
        del tools, callbacks, available_functions, from_task, from_agent, response_model
        self._turns += 1
        if self._turns > 1:
            if isinstance(messages, list):
                for message in messages:
                    if isinstance(message, dict) and message.get("role") == "tool":
                        self.saw_tool_results = True
                        content = message.get("content", "")
                        self.tool_messages.append(content if isinstance(content, str) else str(content))
            return "done"
        tool_calls: list[dict[str, Any]] = []
        for call in self._calls:
            if call.raw_arguments is not None:
                payload = call.raw_arguments
            else:
                payload = json.dumps(dict(call.arguments or {}))
            tool_calls.append(
                {
                    "id": call.call_id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": payload},
                }
            )
        return tool_calls
