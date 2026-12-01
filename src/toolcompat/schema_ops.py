"""JSON-schema helpers shared by the reference adapter and the evaluators."""

from __future__ import annotations

import copy
import inspect
from typing import Any

_SECTION_STOPS = {"returns", "raises", "yields", "examples", "example", "note", "notes"}


def summary_and_args(doc: str | None) -> tuple[str, dict[str, str]]:
    """Split a Google-style docstring into a summary and ``Args`` descriptions."""
    if not doc:
        return "", {}
    text = inspect.cleandoc(doc)
    lines = text.splitlines()
    summary: list[str] = []
    args_at: int | None = None
    for index, line in enumerate(lines):
        if line.strip().lower() in {"args:", "arguments:", "parameters:"}:
            args_at = index
            break
        summary.append(line)
    summary_text = " ".join(part.strip() for part in summary if part.strip())
    if args_at is None:
        return summary_text, {}
    descriptions: dict[str, str] = {}
    current: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current is not None:
            descriptions[current] = " ".join(buffer).strip()

    for line in lines[args_at + 1 :]:
        stripped = line.strip()
        if not stripped:
            continue
        token = stripped.split()[0].rstrip(":").lower()
        if stripped.endswith(":") and token in _SECTION_STOPS:
            break
        indent = len(line) - len(line.lstrip(" "))
        if ":" in stripped and indent <= 4:
            name, _, rest = stripped.partition(":")
            name = name.split("(", 1)[0].strip()
            if name.isidentifier():
                flush()
                current = name
                buffer = [rest.strip()]
                continue
        if current is not None:
            buffer.append(stripped)
    flush()
    return summary_text, descriptions


def json_types(schema: Any) -> set[str]:
    """Collect JSON Schema ``type`` names from a node, including union branches."""
    found: set[str] = set()
    if not isinstance(schema, dict):
        return found
    type_value = schema.get("type")
    if isinstance(type_value, str):
        found.add(type_value)
    elif isinstance(type_value, list):
        found.update(item for item in type_value if isinstance(item, str))
    for key in ("anyOf", "oneOf", "allOf"):
        for branch in schema.get(key) or []:
            found |= json_types(branch)
    return found


def is_nullable(schema: Any) -> bool:
    return "null" in json_types(schema)


def enum_values(schema: Any) -> list[Any] | None:
    if not isinstance(schema, dict):
        return None
    if "enum" in schema and isinstance(schema["enum"], list):
        return list(schema["enum"])
    for key in ("anyOf", "oneOf"):
        for branch in schema.get(key) or []:
            values = enum_values(branch)
            if values:
                return values
    return None


def description_text(schema: Any) -> str:
    if not isinstance(schema, dict):
        return ""
    parts: list[str] = []
    if isinstance(schema.get("description"), str):
        parts.append(schema["description"])
    for key in ("anyOf", "oneOf", "allOf"):
        for branch in schema.get(key) or []:
            text = description_text(branch)
            if text:
                parts.append(text)
    return " ".join(parts)


def resolve_pointer(root: Any, ref: str) -> Any:
    if ref == "#":
        return root
    if not ref.startswith("#/"):
        return None
    node = root
    for raw in ref[2:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def resolve_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Inline local ``$ref`` and single-entry ``allOf`` wrappers."""

    def walk(node: Any, seen: frozenset[str]) -> Any:
        if isinstance(node, list):
            return [walk(item, seen) for item in node]
        if not isinstance(node, dict):
            return node
        if isinstance(node.get("$ref"), str):
            ref = node["$ref"]
            extras = {key: walk(value, seen) for key, value in node.items() if key != "$ref"}
            if ref in seen:
                return {"$ref": ref, **extras}
            target = resolve_pointer(schema, ref)
            if not isinstance(target, dict):
                return dict(node)
            resolved = walk(target, seen | {ref})
            if isinstance(resolved, dict):
                return {**resolved, **extras}
            return resolved
        output: dict[str, Any] = {}
        for key, value in node.items():
            if key in {"properties", "$defs", "definitions"} and isinstance(value, dict):
                output[key] = {name: walk(child, seen) for name, child in value.items()}
            elif key in {"items", "additionalProperties"} and isinstance(value, dict):
                output[key] = walk(value, seen)
            elif key in {"anyOf", "oneOf", "allOf"} and isinstance(value, list):
                output[key] = [walk(item, seen) for item in value]
            else:
                output[key] = value
        if (
            isinstance(output.get("allOf"), list)
            and len(output["allOf"]) == 1
            and isinstance(output["allOf"][0], dict)
        ):
            base = output.pop("allOf")[0]
            return {**base, **output}
        return output

    resolved = walk(schema, frozenset())
    return resolved if isinstance(resolved, dict) else schema


def hoist_defs(schema: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    """Move nested ``$defs`` onto a shared object so ``#/$defs/...`` stays valid."""
    schema = copy.deepcopy(schema)
    nested = schema.pop("$defs", None) or schema.pop("definitions", None)
    if isinstance(nested, dict):
        for name, value in nested.items():
            defs.setdefault(name, value)
    return schema


def to_strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Rewrite a parameters schema toward OpenAI strict mode.

    This is the reference adapter's strict emitter. It does not weaken the checker:
    open objects and unsupported composition are left for the checker to reject.
    """
    rewritten = copy.deepcopy(schema)
    _strict_walk(rewritten)
    return rewritten


def _strict_walk(node: Any) -> None:
    if not isinstance(node, dict):
        return
    node.pop("default", None)
    node.pop("examples", None)
    node.pop("example", None)
    if isinstance(node.get("allOf"), list) and len(node["allOf"]) == 1 and isinstance(node["allOf"][0], dict):
        base = node.pop("allOf")[0]
        merged = {**base, **node}
        node.clear()
        node.update(merged)
    if "$ref" in node and set(node) <= {"$ref", "description", "title"}:
        return
    for key in ("anyOf", "oneOf"):
        for branch in node.get(key) or []:
            _strict_walk(branch)
    if isinstance(node.get("items"), dict):
        _strict_walk(node["items"])
    if isinstance(node.get("additionalProperties"), dict):
        _strict_walk(node["additionalProperties"])
    for defs_key in ("$defs", "definitions"):
        defs = node.get(defs_key)
        if isinstance(defs, dict):
            for child in defs.values():
                _strict_walk(child)
    if not _is_object(node):
        return
    properties = node.get("properties")
    if not isinstance(properties, dict):
        properties = {}
    required = set(node.get("required") or [])
    rebuilt: dict[str, Any] = {}
    for name, prop in properties.items():
        if not isinstance(prop, dict):
            rebuilt[name] = prop
            continue
        prop.pop("default", None)
        if name not in required and not is_nullable(prop):
            prop = _make_nullable(prop)
        _strict_walk(prop)
        rebuilt[name] = prop
    node["type"] = "object"
    node["properties"] = rebuilt
    node["required"] = list(rebuilt)
    node["additionalProperties"] = False


def _is_object(node: dict[str, Any]) -> bool:
    if "properties" in node:
        return True
    type_value = node.get("type")
    if type_value == "object":
        return True
    return isinstance(type_value, list) and "object" in type_value


def _make_nullable(prop: dict[str, Any]) -> dict[str, Any]:
    if "anyOf" in prop and isinstance(prop["anyOf"], list):
        branches = list(prop["anyOf"])
        if not any(isinstance(branch, dict) and branch.get("type") == "null" for branch in branches):
            branches.append({"type": "null"})
        updated = dict(prop)
        updated["anyOf"] = branches
        return updated
    type_value = prop.get("type")
    updated = dict(prop)
    if isinstance(type_value, str):
        updated["type"] = [type_value, "null"]
        return updated
    if isinstance(type_value, list) and "null" not in type_value:
        updated["type"] = [*type_value, "null"]
        return updated
    return {"anyOf": [prop, {"type": "null"}]}
