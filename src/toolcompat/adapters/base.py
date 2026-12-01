"""Adapter interface. Framework adapters normalize everything to these return values."""

from __future__ import annotations

from typing import Any

from toolcompat.models import ErrorObservation, LoopCall, LoopObservation


class FrameworkAdapter:
    """One agent framework, or the in-repo spec oracle (``reference``)."""

    name: str
    #: When set, every loop case is skipped with this TODO instead of failing.
    loop_skip_reason: str | None = None
    #: When set, loop cases are ``n/a``: the framework has no model tool loop at all.
    loop_not_applicable: str | None = None
    #: Shown when ``to_anthropic_schema`` returns None.
    anthropic_unavailable: str | None = None
    #: Shown when ``to_mcp_schema`` returns None.
    mcp_unavailable: str | None = None

    def version(self) -> str:
        raise NotImplementedError

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        """Return a Chat Completions tool: ``{"type": "function", "function": {...}}``."""
        raise NotImplementedError

    def to_anthropic_schema(self, fn: Any) -> dict[str, Any] | None:
        """Return an Anthropic tool, or None when this framework has no converter."""
        return None

    def to_mcp_schema(self, fn: Any) -> dict[str, Any] | None:
        """Return an MCP tool, or None when this framework has no converter."""
        return None

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation | None:
        """Return the model-facing error, or None when the adapter cannot probe."""
        return None

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation | None:
        """Run one scripted tool turn, or None when no loop hook exists."""
        return None
