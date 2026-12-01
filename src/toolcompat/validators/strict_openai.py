"""OpenAI Structured Outputs strict-mode checker.

The allowed subset follows the Structured Outputs guide as published for the
Responses API (root object, closed objects, every property required, ``anyOf``,
local ``$ref`` / ``$defs``, and the string, number, and array constraints listed
there). Keywords the guide still calls unsupported, plus ``default`` (not part
of the subset), are rejected. ``title`` and ``description`` are accepted as
annotations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toolcompat.schema_ops import resolve_pointer

_TYPES = {"string", "number", "boolean", "integer", "object", "array", "null"}
_FORMATS = {
    "date-time",
    "time",
    "date",
    "duration",
    "email",
    "hostname",
    "ipv4",
    "ipv6",
    "uuid",
}
_ALLOWED = {
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "const",
    "anyOf",
    "$ref",
    "$defs",
    "definitions",
    "description",
    "title",
    "pattern",
    "format",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "minItems",
    "maxItems",
}
_REF_SIBLINGS = {"$ref", "description", "title"}


@dataclass(frozen=True)
class StrictLimits:
    max_properties: int = 5000
    max_depth: int = 10
    max_enum_values: int = 1000
    max_string_budget: int = 120_000
    max_single_enum_string: int = 15_000
    large_enum_threshold: int = 250


def check_openai_strict(
    schema: Any,
    *,
    limits: StrictLimits | None = None,
) -> list[str]:
    """Return human-readable violations. An empty list means the schema is strict."""
    limits = limits or StrictLimits()
    errors: list[str] = []
    if not isinstance(schema, dict):
        return ["schema must be a JSON object"]
    stats = _Stats()
    seen: set[int] = set()
    _walk(schema, "#", schema, errors, stats, seen, depth=0, is_root=True, limits=limits)
    if stats.properties > limits.max_properties:
        errors.append(f"schema has {stats.properties} properties; strict mode allows {limits.max_properties}")
    if stats.enum_values > limits.max_enum_values:
        errors.append(
            f"schema has {stats.enum_values} enum values; strict mode allows {limits.max_enum_values}"
        )
    if stats.string_budget > limits.max_string_budget:
        errors.append(
            "property names, definition names, enum values, and const values "
            f"total {stats.string_budget} characters; strict mode allows {limits.max_string_budget}"
        )
    return errors


@dataclass
class _Stats:
    properties: int = 0
    enum_values: int = 0
    string_budget: int = 0


def _walk(
    node: Any,
    path: str,
    root: dict[str, Any],
    errors: list[str],
    stats: _Stats,
    seen: set[int],
    *,
    depth: int,
    is_root: bool,
    limits: StrictLimits,
) -> None:
    if not isinstance(node, dict):
        errors.append(f"{path}: schema node must be an object")
        return
    marker = id(node)
    if marker in seen:
        return
    seen.add(marker)
    unknown = sorted(set(node) - _ALLOWED)
    if unknown:
        errors.append(f"{path}: unsupported keywords {unknown}")
    if is_root:
        if "anyOf" in node and node.get("type") != "object":
            errors.append(f"{path}: root schema must be an object, not anyOf")
        if node.get("type") != "object":
            errors.append(f"{path}: root type must be 'object'")
    if "$ref" in node:
        _check_ref(node, path, root, errors, stats, seen, depth=depth, limits=limits)
        return
    _check_type(node, path, errors)
    _check_format(node, path, errors)
    _check_enum(node, path, errors, stats, limits)
    _check_const(node, stats)
    if _is_object(node):
        _check_object(node, path, root, errors, stats, seen, depth=depth, limits=limits)
    items = node.get("items")
    if "items" in node:
        if not isinstance(items, dict):
            errors.append(f"{path}: items must be a single schema, not a tuple")
        else:
            _walk(
                items,
                f"{path}/items",
                root,
                errors,
                stats,
                seen,
                depth=depth,
                is_root=False,
                limits=limits,
            )
    for index, branch in enumerate(node.get("anyOf") or []):
        _walk(
            branch,
            f"{path}/anyOf/{index}",
            root,
            errors,
            stats,
            seen,
            depth=depth,
            is_root=False,
            limits=limits,
        )
    for defs_key in ("$defs", "definitions"):
        defs = node.get(defs_key)
        if isinstance(defs, dict):
            for name, child in defs.items():
                if isinstance(name, str):
                    stats.string_budget += len(name)
                _walk(
                    child,
                    f"{path}/{defs_key}/{name}",
                    root,
                    errors,
                    stats,
                    seen,
                    depth=depth,
                    is_root=False,
                    limits=limits,
                )


def _check_ref(
    node: dict[str, Any],
    path: str,
    root: dict[str, Any],
    errors: list[str],
    stats: _Stats,
    seen: set[int],
    *,
    depth: int,
    limits: StrictLimits,
) -> None:
    siblings = sorted(set(node) - _REF_SIBLINGS)
    if siblings:
        errors.append(f"{path}: $ref has unsupported sibling keywords {siblings}")
    ref = node.get("$ref")
    if not isinstance(ref, str) or not _local_ref(ref):
        errors.append(f"{path}: $ref must be '#' or a local #/$defs or #/definitions pointer")
        return
    target = resolve_pointer(root, ref)
    if not isinstance(target, dict):
        errors.append(f"{path}: unresolvable $ref {ref}")
        return
    _walk(
        target,
        f"{path}({ref})",
        root,
        errors,
        stats,
        seen,
        depth=depth,
        is_root=False,
        limits=limits,
    )


def _local_ref(ref: str) -> bool:
    return ref == "#" or ref.startswith("#/$defs/") or ref.startswith("#/definitions/")


def _check_type(node: dict[str, Any], path: str, errors: list[str]) -> None:
    if "type" not in node:
        return
    type_value = node["type"]
    values = [type_value] if isinstance(type_value, str) else type_value
    if not isinstance(values, list) or not values or not all(isinstance(item, str) for item in values):
        errors.append(f"{path}: type must be a supported type name or list of type names")
        return
    bad = sorted(set(values) - _TYPES)
    if bad:
        errors.append(f"{path}: unsupported type {bad}")


def _check_format(node: dict[str, Any], path: str, errors: list[str]) -> None:
    if "format" not in node:
        return
    if node.get("format") not in _FORMATS:
        errors.append(f"{path}: format {node.get('format')!r} is not supported in strict mode")
    type_value = node.get("type")
    types = {type_value} if isinstance(type_value, str) else set(type_value or [])
    if "string" not in types:
        errors.append(f"{path}: format is only supported on strings")


def _check_enum(
    node: dict[str, Any],
    path: str,
    errors: list[str],
    stats: _Stats,
    limits: StrictLimits,
) -> None:
    if "enum" not in node:
        return
    values = node["enum"]
    if not isinstance(values, list) or not values:
        errors.append(f"{path}: enum must be a non-empty array")
        return
    stats.enum_values += len(values)
    string_lengths: list[int] = []
    for value in values:
        if not isinstance(value, (str, int, float, bool)) and value is not None:
            errors.append(f"{path}: enum value {value!r} is not a JSON scalar")
            continue
        if isinstance(value, str):
            stats.string_budget += len(value)
            string_lengths.append(len(value))
    if len(string_lengths) > limits.large_enum_threshold:
        total = sum(string_lengths)
        if total > limits.max_single_enum_string:
            errors.append(
                f"{path}: enum string values total {total} characters; "
                f"strict mode allows {limits.max_single_enum_string} once an enum exceeds "
                f"{limits.large_enum_threshold} values"
            )


def _check_const(node: dict[str, Any], stats: _Stats) -> None:
    value = node.get("const")
    if isinstance(value, str):
        stats.string_budget += len(value)


def _check_object(
    node: dict[str, Any],
    path: str,
    root: dict[str, Any],
    errors: list[str],
    stats: _Stats,
    seen: set[int],
    *,
    depth: int,
    limits: StrictLimits,
) -> None:
    next_depth = depth + 1
    if next_depth > limits.max_depth:
        errors.append(f"{path}: object nesting is {next_depth}; strict mode allows {limits.max_depth}")
    if node.get("additionalProperties") is not False:
        errors.append(f"{path}: additionalProperties must be false")
    properties = node.get("properties")
    if not isinstance(properties, dict):
        errors.append(f"{path}: object schema must include a properties object")
        properties = {}
    required = node.get("required")
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        errors.append(f"{path}: required must list every property")
        required_set: set[str] = set()
    else:
        required_set = set(required)
        if required_set != set(properties):
            missing = sorted(set(properties) - required_set)
            extra = sorted(required_set - set(properties))
            errors.append(f"{path}: required must equal properties (missing {missing}, extra {extra})")
    stats.properties += len(properties)
    for name, child in properties.items():
        if isinstance(name, str):
            stats.string_budget += len(name)
        _walk(
            child,
            f"{path}/properties/{name}",
            root,
            errors,
            stats,
            seen,
            depth=next_depth,
            is_root=False,
            limits=limits,
        )


def _is_object(node: dict[str, Any]) -> bool:
    if "$ref" in node or "anyOf" in node:
        return False
    if "properties" in node:
        return True
    type_value = node.get("type")
    if type_value == "object":
        return True
    return isinstance(type_value, list) and "object" in type_value
