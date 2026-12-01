"""LangChain adapter: StructuredTool plus convert_to_openai_tool.

``langchain-core`` 1.8.5 does not ship an agent loop, so loop cases are skipped.
"""

from __future__ import annotations

import importlib.metadata
from typing import Any

from langchain_core.tools import StructuredTool
from langchain_core.utils.function_calling import convert_to_openai_tool

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation

_SKIP = (
    "TODO: langchain-core exposes StructuredTool and convert_to_openai_tool, but not an "
    "agent loop that accepts a scripted chat model. Orchestration cases are skipped."
)


class LangChainAdapter(FrameworkAdapter):
    name = "langchain"
    loop_skip_reason = _SKIP

    def version(self) -> str:
        return importlib.metadata.version("langchain-core")

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        tool = StructuredTool.from_function(fn, parse_docstring=True)
        converted = convert_to_openai_tool(tool, strict=True if strict else None)
        if not isinstance(converted, dict):
            raise TypeError("convert_to_openai_tool did not return a dict")
        return converted

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        tool = StructuredTool.from_function(fn, parse_docstring=True)
        payload: str | dict[str, Any] = raw_arguments if raw_arguments is not None else dict(arguments or {})
        try:
            tool.invoke(payload)
        except Exception as exc:
            return ErrorObservation(
                message=f"{type(exc).__name__}: {exc}",
                returned_to_model=False,
                exception_type=type(exc).__name__,
            )
        return ErrorObservation(message="", returned_to_model=True)


def adapter() -> LangChainAdapter:
    return LangChainAdapter()
