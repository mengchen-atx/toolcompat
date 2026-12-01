"""Anthropic, MCP, and JSON Schema document checks."""

from __future__ import annotations

from typing import Any

from jsonschema.exceptions import SchemaError
from jsonschema.validators import Draft202012Validator


def validate_json_schema(schema: Any) -> list[str]:
    """Return errors if ``schema`` is not a Draft 2020-12 schema document."""
    if not isinstance(schema, dict):
        return ["schema must be a JSON object"]
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        return [exc.message]
    return []


def validate_anthropic_tool(tool: Any) -> list[str]:
    """Check an Anthropic tool (``name`` + ``input_schema``)."""
    return _check_tool_schema(tool, schema_key="input_schema", label="Anthropic")


def validate_mcp_tool(tool: Any) -> list[str]:
    """Check an MCP tool (``name`` + ``inputSchema``)."""
    return _check_tool_schema(tool, schema_key="inputSchema", label="MCP")


def _check_tool_schema(tool: Any, *, schema_key: str, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(tool, dict):
        return [f"{label} tool must be a JSON object"]
    name = tool.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("name must be a non-empty string")
    schema = tool.get(schema_key)
    if not isinstance(schema, dict):
        errors.append(f"{schema_key} must be a JSON schema object")
        return errors
    if schema.get("type") != "object":
        errors.append(f"{schema_key}.type must be 'object'")
    properties = schema.get("properties", {})
    if "properties" in schema and not isinstance(properties, dict):
        errors.append(f"{schema_key}.properties must be an object")
        properties = {}
    required = schema.get("required", [])
    if "required" in schema and (
        not isinstance(required, list) or not all(isinstance(item, str) for item in required)
    ):
        errors.append(f"{schema_key}.required must be an array of strings")
    elif isinstance(required, list) and isinstance(properties, dict):
        for item in required:
            if item not in properties:
                errors.append(f"{schema_key}.required entry {item!r} is not a property")
    errors.extend(validate_json_schema(schema))
    return errors
