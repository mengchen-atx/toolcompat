"""CrewAI adapter.

Schemas come from ``@tool`` / ``Tool.args_schema.model_json_schema``, which is
the JSON schema the agent sends. The loop is ``LiteAgent.kickoff`` driven by a
``BaseLLM`` whose ``call`` returns scripted tool calls and then a final answer.
That is the native tool-calling path in ``AgentExecutor``: a list of
``{name, arguments, id}`` objects is executed and the tool result is appended
to the message list the next ``call`` sees.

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

from crewai.lite_agent import LiteAgent
from crewai.llms.base_llm import BaseLLM
from crewai.tools import tool as crew_tool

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
        del strict  # CrewAI has no strict-mode switch. The args schema is the schema.
        wrapped = crew_tool(fn)
        parameters = wrapped.args_schema.model_json_schema()
        return {
            "type": "function",
            "function": {
                "name": wrapped.name,
                "description": wrapped.description or "",
                "parameters": parameters,
            },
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
        wrapped = [crew_tool(fn) for fn in tools]
        model = _ScriptedLLM(calls)
        agent = LiteAgent(
            role="toolcompat",
            goal="Execute the scripted tool turn.",
            backstory="A deterministic benchmark agent.",
            llm=model,
            tools=wrapped,
            verbose=False,
            max_iterations=4,
            respect_context_window=False,
            use_stop_words=False,
        )
        channel = "crewai.LiteAgent.kickoff + scripted BaseLLM"
        try:
            result = agent.kickoff("run the scripted tool turn")
        except Exception as exc:
            return LoopObservation(
                completed=False,
                returned_to_model=False,
                messages=[],
                executed=[],
                error=f"{type(exc).__name__}: {exc}",
                channel=channel,
            )
        messages = [_message_text(item) for item in result.messages]
        for failure in result.tool_failures:
            messages.append(str(failure))
        if result.raw:
            messages.append(result.raw)
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=[item for item in messages if item],
            executed=[],
            channel=channel,
        )


def adapter() -> CrewAIAdapter:
    return CrewAIAdapter()


class _ScriptedLLM(BaseLLM):
    """Return one scripted tool-call list, then the string ``done``."""

    model: str = "toolcompat-scripted"

    def __init__(self, calls: list[LoopCall]) -> None:
        super().__init__(model="toolcompat-scripted", temperature=0)
        self._calls = calls
        self._turns = 0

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
    ) -> str:
        del messages, tools, callbacks, available_functions, from_task, from_agent, response_model
        self._turns += 1
        if self._turns > 1:
            return "Thought: the tool turn is complete\nFinal Answer: done"
        # LiteAgent parses a ReAct string. It does not pass tools into llm.call,
        # so a list of native tool calls is treated as text and crashes.
        blocks: list[str] = []
        for call in self._calls:
            if call.raw_arguments is not None:
                payload = call.raw_arguments
            else:
                payload = json.dumps(dict(call.arguments or {}))
            blocks.append(f"Action: {call.name}\nAction Input: {payload}")
        return "Thought: run the scripted tool calls\n" + "\n".join(blocks)


def _message_text(message: Any) -> str:
    if isinstance(message, dict):
        content = message.get("content", "")
        return content if isinstance(content, str) else str(content)
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content
    return str(message)
