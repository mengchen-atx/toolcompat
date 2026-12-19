"""Resolve framework names to adapters. Optional frameworks import lazily."""

from __future__ import annotations

import importlib

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.adapters.reference import ReferenceAdapter

_OPTIONAL: dict[str, str] = {
    "dspy": "toolcompat.adapters.dspy_adapter",
    "langchain": "toolcompat.adapters.langchain_adapter",
    "langgraph": "toolcompat.adapters.langgraph_adapter",
    "openai-agents": "toolcompat.adapters.openai_agents",
    "crewai": "toolcompat.adapters.crewai_adapter",
    "smolagents": "toolcompat.adapters.smolagents_adapter",
    "pydantic-ai": "toolcompat.adapters.pydantic_ai_adapter",
    "agentscope": "toolcompat.adapters.agentscope_adapter",
    "fastmcp": "toolcompat.adapters.fastmcp_adapter",
}
_ALIASES = {
    "openai_agents": "openai-agents",
    "openai": "openai-agents",
    "langchain-core": "langchain",
    "langchain_core": "langchain",
    "pydantic_ai": "pydantic-ai",
    "pydanticai": "pydantic-ai",
    "smolagent": "smolagents",
    "agent-scope": "agentscope",
    "agent_scope": "agentscope",
    "fast-mcp": "fastmcp",
}


class UnknownFrameworkError(LookupError):
    pass


class FrameworkUnavailableError(ImportError):
    pass


def canonical_name(name: str) -> str:
    key = name.strip().lower().replace(" ", "-")
    return _ALIASES.get(key, key)


def optional_frameworks() -> list[str]:
    """Framework extras this build knows about, installed or not."""
    return list(_OPTIONAL)


def available_frameworks() -> list[str]:
    """Frameworks whose extras import on this interpreter. ``reference`` is always included."""
    names = ["reference"]
    for name, module in _OPTIONAL.items():
        try:
            importlib.import_module(module)
        except ImportError:
            continue
        names.append(name)
    return names


def load_adapter(name: str) -> FrameworkAdapter:
    key = canonical_name(name)
    if key == "reference":
        return ReferenceAdapter()
    module_name = _OPTIONAL.get(key)
    if module_name is None:
        known = ", ".join(["reference", *_OPTIONAL])
        raise UnknownFrameworkError(f"unknown framework {name!r}; expected one of: {known}")
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise FrameworkUnavailableError(
            f"{key} is not installed. From a checkout, install it with: pip install -e '.[{_extra(key)}]'"
        ) from exc
    return module.adapter()


def _extra(name: str) -> str:
    return "openai-agents" if name == "openai-agents" else name
