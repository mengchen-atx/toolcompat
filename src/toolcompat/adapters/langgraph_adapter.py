"""LangGraph adapter.

LangGraph does not invent a tool schema. ``create_react_agent`` binds LangChain
tools, so the OpenAI, Anthropic, and MCP documents are the same conversions the
LangChain adapter calls. The version on this row is LangGraph's, and the loop
channel is ``create_react_agent`` with a fake chat model. That is what stops
the LangChain loop cases from being skipped: the langchain extra depends on
LangGraph and uses this same loop.
"""

from __future__ import annotations

import importlib.metadata

from toolcompat.adapters.langchain_adapter import LangChainAdapter


class LangGraphAdapter(LangChainAdapter):
    name = "langgraph"

    def version(self) -> str:
        return importlib.metadata.version("langgraph")


def adapter() -> LangGraphAdapter:
    return LangGraphAdapter()
