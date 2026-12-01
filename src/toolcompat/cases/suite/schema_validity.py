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
        spec=(
            "OpenAI Structured Outputs: the root is an object, additionalProperties is false, "
            "and every property is listed in required."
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
        spec=(
            "OpenAI Structured Outputs subset: default is not a supported keyword, "
            "and a property with a default is still listed in required."
        ),
        fixture=fx.search_documents,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="strict_nested",
        category="schema_validity",
        description="Strict mode closes nested objects and lists every nested property in required.",
        spec=(
            "OpenAI Structured Outputs: every nested object sets additionalProperties false "
            "and lists every nested property in required."
        ),
        fixture=fx.save_person,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="strict_enum",
        category="schema_validity",
        description="A string Enum parameter stays inside the strict-mode subset.",
        spec="OpenAI Structured Outputs allows string enums. The schema must still close the root object.",
        fixture=fx.set_priority,
        validity=Validity(target="openai_strict"),
    ),
    Case(
        id="jsonschema_nested",
        category="schema_validity",
        description="The non-strict parameters object is a Draft 2020-12 JSON Schema.",
        spec="The parameters object must be a valid JSON Schema Draft 2020-12 document.",
        fixture=fx.save_person,
        validity=Validity(target="jsonschema"),
    ),
    Case(
        id="anthropic_flat",
        category="schema_validity",
        description="The framework emits an Anthropic tool whose input_schema is a JSON object schema.",
        spec=(
            "Anthropic Messages API tool: name matches ^[a-zA-Z0-9_-]{1,128}$, "
            "input_schema.type is the string 'object', and the schema is Draft 2020-12. "
            "n/a only when the framework has no Anthropic tool converter."
        ),
        fixture=fx.get_weather,
        validity=Validity(target="anthropic"),
    ),
    Case(
        id="anthropic_nested",
        category="schema_validity",
        description="An Anthropic input_schema for a nested model is a valid JSON Schema object.",
        spec=(
            "Anthropic input_schema for a nested model stays type object. "
            "Property names match ^[a-zA-Z0-9_.-]{1,64}$. "
            "A top-level anyOf or oneOf is rejected by the API."
        ),
        fixture=fx.save_person,
        validity=Validity(target="anthropic"),
    ),
    Case(
        id="mcp_flat",
        category="schema_validity",
        description="The framework emits an MCP tool whose inputSchema is a JSON object schema.",
        spec=(
            "MCP tools spec (2025-11-25): Tool.inputSchema is required, is not null, "
            "and type is the string 'object'. Without $schema the dialect is JSON Schema 2020-12. "
            "n/a only when the framework never emits that document."
        ),
        fixture=fx.get_weather,
        validity=Validity(target="mcp"),
    ),
    Case(
        id="mcp_nested",
        category="schema_validity",
        description="An MCP inputSchema for a nested model is a valid JSON Schema object.",
        spec=(
            "MCP 2025-11-25 inputSchema for a nested model is a JSON object schema. "
            "required entries must name properties that exist. A type array is not accepted at the root."
        ),
        fixture=fx.save_person,
        validity=Validity(target="mcp"),
    ),
]
