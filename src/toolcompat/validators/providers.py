"""Anthropic, MCP, and JSON Schema document checks.

Anthropic rules follow the Messages API tool definition: ``name`` matches
``^[a-zA-Z0-9_-]{1,128}$``, ``input_schema`` is a JSON Schema whose root
``type`` is the string ``"object"``, and property names match
``^[a-zA-Z0-9_.-]{1,64}$``. A root ``anyOf`` or ``oneOf`` is rejected because
the API refuses the whole request (LangChain drops those tools for the same
reason). ``$defs`` and ``$ref`` stay legal: they are schema keywords, not
property names.

MCP rules follow the 2025-11-25 tools spec and SEP-1613. ``inputSchema`` is
required, must not be null, and ``type`` must be the string ``"object"``
(not a type array). With no ``$schema``, the document is Draft 2020-12.
"""

from __future__ import annotations

import re
from typing import Any

from jsonschema.exceptions import SchemaError
from jsonschema.validators import Draft202012Validator

_ANTHROPIC_NAME = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_ANTHROPIC_PROPERTY = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_MCP_SCHEMA_DIALECTS = {
    "https://json-schema.org/draft/2020-12/schema",
    "http://json-schema.org/draft-07/schema#",
    "https://json-schema.org/draft-07/schema#",
}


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
    errors = _check_tool_schema(tool, schema_key="input_schema", label="Anthropic")
    if not isinstance(tool, dict):
        return errors
    name = tool.get("name")
    if isinstance(name, str) and _ANTHROPIC_NAME.fullmatch(name) is None:
        errors.append("name must match ^[a-zA-Z0-9_-]{1,128}$")
    description = tool.get("description")
    if description is not None and not isinstance(description, str):
        errors.append("description must be a string when present")
    schema = tool.get("input_schema")
    if isinstance(schema, dict):
        root_union = [key for key in ("anyOf", "oneOf") if key in schema]
        if root_union:
            errors.append(
                "input_schema must not use "
                + "/".join(root_union)
                + " at the top level; the Messages API rejects the request"
            )
        errors.extend(_anthropic_property_names(schema, "input_schema"))
    return errors


def validate_mcp_tool(tool: Any) -> list[str]:
    """Check an MCP tool (``name`` + ``inputSchema``) against the 2025-11-25 spec."""
    errors = _check_tool_schema(tool, schema_key="inputSchema", label="MCP")
    if not isinstance(tool, dict):
        return errors
    if "inputSchema" not in tool:
        errors.append("inputSchema is required")
    elif tool.get("inputSchema") is None:
        errors.append("inputSchema must not be null")
    description = tool.get("description")
    if description is not None and not isinstance(description, str):
        errors.append("description must be a string when present")
    schema = tool.get("inputSchema")
    if isinstance(schema, dict):
        dialect = schema.get("$schema")
        if dialect is not None and dialect not in _MCP_SCHEMA_DIALECTS:
            errors.append(f"inputSchema.$schema {dialect!r} is not a dialect this checker accepts")
        type_value = schema.get("type")
        if isinstance(type_value, list):
            errors.append("inputSchema.type must be the string 'object', not an array of types")
    return errors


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


def _anthropic_property_names(schema: Any, path: str) -> list[str]:
    """Property names, not JSON Schema keywords, must match Anthropic's pattern."""
    errors: list[str] = []
    if isinstance(schema, list):
        for index, item in enumerate(schema):
            errors.extend(_anthropic_property_names(item, f"{path}[{index}]"))
        return errors
    if not isinstance(schema, dict):
        return errors
    properties = schema.get("properties")
    if isinstance(properties, dict):
        for name, child in properties.items():
            if _ANTHROPIC_PROPERTY.fullmatch(str(name)) is None:
                errors.append(f"{path}.properties key {name!r} must match ^[a-zA-Z0-9_.-]{{1,64}}$")
            errors.extend(_anthropic_property_names(child, f"{path}.properties.{name}"))
    for key in ("items", "additionalProperties", "contains", "propertyNames", "not", "if", "then", "else"):
        if key in schema:
            errors.extend(_anthropic_property_names(schema[key], f"{path}.{key}"))
    for key in ("anyOf", "oneOf", "allOf", "prefixItems"):
        if key in schema:
            errors.extend(_anthropic_property_names(schema[key], f"{path}.{key}"))
    for defs_key in ("$defs", "definitions"):
        defs = schema.get(defs_key)
        if isinstance(defs, dict):
            for name, child in defs.items():
                errors.extend(_anthropic_property_names(child, f"{path}.{defs_key}.{name}"))
    return errors
