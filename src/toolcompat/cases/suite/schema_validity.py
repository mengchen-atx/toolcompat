"""Provider-validity cases. These do not re-check the signature contract."""

from __future__ import annotations

from toolcompat.cases import fixtures as fx
from toolcompat.models import Case, Validity

CASES = [
    Case(
        id="strict_flat",
        category="schema_validity",
        description=(
            "A fully required flat object is valid OpenAI strict mode when strict output is requested."
        ),
        fixture=fx.get_weather,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="strict_defaults",
        category="schema_validity",
        description=(
            "Strict mode for a function with defaults has no default keyword "
            "and lists every property as required."
        ),
        fixture=fx.search_documents,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="strict_nested",
        category="schema_validity",
        description="Strict mode closes nested objects and lists every nested property in required.",
        fixture=fx.save_person,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="strict_enum",
        category="schema_validity",
        description="A string Enum parameter stays inside the strict-mode subset.",
        fixture=fx.set_priority,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="jsonschema_nested",
        category="schema_validity",
        description="The non-strict parameters object is a Draft 2020-12 JSON Schema.",
        fixture=fx.save_person,
        validity=Validity(target="jsonschema"),
    ),
    Case(
        id="anthropic_flat",
        category="schema_validity",
        description="The framework emits an Anthropic tool whose input_schema is a JSON object schema.",
        fixture=fx.get_weather,
        validity=Validity(target="anthropic"),
    ),
    Case(
        id="anthropic_nested",
        category="schema_validity",
        description="An Anthropic input_schema for a nested model is a valid JSON Schema object.",
        fixture=fx.save_person,
        validity=Validity(target="anthropic"),
    ),
    Case(
        id="mcp_flat",
        category="schema_validity",
        description="The framework emits an MCP tool whose inputSchema is a JSON object schema.",
        fixture=fx.get_weather,
        validity=Validity(target="mcp"),
    ),
    Case(
        id="mcp_nested",
        category="schema_validity",
        description="An MCP inputSchema for a nested model is a valid JSON Schema object.",
        fixture=fx.save_person,
        validity=Validity(target="mcp"),
    ),
]
