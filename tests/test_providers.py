"""Anthropic, MCP, and JSON Schema document checks."""

from __future__ import annotations

from toolcompat.validators.providers import (
    validate_anthropic_tool,
    validate_json_schema,
    validate_mcp_tool,
)


def test_json_schema_accepts_a_closed_object() -> None:
    assert (
        validate_json_schema(
            {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
                "additionalProperties": False,
            }
        )
        == []
    )


def test_json_schema_rejects_a_bad_type() -> None:
    errors = validate_json_schema({"type": "object", "properties": {"name": {"type": "int"}}})
    assert errors


def test_anthropic_tool_requires_object_input_schema() -> None:
    assert (
        validate_anthropic_tool(
            {
                "name": "get_weather",
                "description": "Fetch the weather.",
                "input_schema": {
                    "type": "object",
                    "properties": {"location": {"type": "string"}},
                    "required": ["location"],
                },
            }
        )
        == []
    )
    assert validate_anthropic_tool({"name": "get_weather"})


def test_mcp_tool_uses_input_schema_key() -> None:
    assert (
        validate_mcp_tool(
            {
                "name": "get_weather",
                "inputSchema": {"type": "object", "properties": {"location": {"type": "string"}}},
            }
        )
        == []
    )
    errors = validate_mcp_tool(
        {
            "name": "get_weather",
            "inputSchema": {
                "type": "object",
                "properties": {"location": {"type": "string"}},
                "required": ["missing"],
            },
        }
    )
    assert any("missing" in error for error in errors)


def test_anthropic_name_and_root_union() -> None:
    errors = validate_anthropic_tool(
        {
            "name": "bad name",
            "input_schema": {"anyOf": [{"type": "object"}, {"type": "string"}]},
        }
    )
    assert any("name must match" in error for error in errors)
    assert any("top level" in error for error in errors)


def test_mcp_rejects_a_type_array_at_the_root() -> None:
    errors = validate_mcp_tool(
        {"name": "get_weather", "inputSchema": {"type": ["object", "null"], "properties": {}}}
    )
    assert any("string 'object'" in error for error in errors)
