"""Compare adapter output with a case spec. Returns failure strings; empty means pass."""

from __future__ import annotations

from typing import Any

from jsonschema.exceptions import SchemaError
from jsonschema.validators import Draft202012Validator

from toolcompat.models import (
    ErrorObservation,
    ErrorSpec,
    LoopObservation,
    LoopSpec,
    Prop,
    Signature,
)
from toolcompat.schema_ops import (
    description_text,
    enum_values,
    is_nullable,
    json_types,
    resolve_refs,
)

_ACTIONABLE = (
    "expected",
    "type",
    "missing",
    "required",
    "invalid",
    "must",
    "should",
    "not in",
    "unexpected",
    "unknown",
    "malformed",
    "json",
    "parse",
    "decode",
    "exception",
    "raised",
    "error",
)


def evaluate_signature(schema: Any, expect: Signature, function_name: str) -> list[str]:
    errors: list[str] = []
    function = _function_block(schema, errors)
    if function is None:
        return errors
    if function.get("name") != function_name:
        errors.append(f"name: expected {function_name!r}, observed {function.get('name')!r}")
    description = function.get("description") or ""
    if expect.description_contains and expect.description_contains not in description:
        errors.append(
            f"description does not contain {expect.description_contains!r} (observed {description!r})"
        )
    parameters = function.get("parameters")
    if not isinstance(parameters, dict):
        return [*errors, "parameters schema is missing"]
    resolved = resolve_refs(parameters)
    if resolved.get("type") != "object":
        errors.append(f"parameters.type: expected 'object', observed {resolved.get('type')!r}")
    properties = resolved.get("properties")
    if not isinstance(properties, dict):
        return [*errors, "parameters.properties is missing"]
    required = set(resolved.get("required") or [])
    for name, prop in expect.properties.items():
        if name not in properties:
            errors.append(f"missing property {name}")
            continue
        errors.extend(_check_prop(properties[name], prop, name, name in required))
    if not expect.allow_extra_properties:
        extra = sorted(set(properties) - set(expect.properties))
        if extra:
            errors.append(f"unexpected properties {extra}")
    if expect.additional_properties_type:
        errors.extend(
            _check_additional_properties_type(resolved, expect.additional_properties_type, "parameters")
        )
    if not any(message.startswith("missing property") for message in errors):
        errors.extend(_instance_errors(parameters, expect))
    return errors


def evaluate_loop(spec: LoopSpec, observed: LoopObservation, calls: list[str]) -> list[str]:
    if not observed.completed:
        detail = observed.error or "tool loop did not complete"
        return [f"loop aborted: {detail}"]
    errors: list[str] = []
    if spec.require_model_visible and not observed.returned_to_model:
        errors.append("tool results were not returned to the model")
    blob = "\n".join(observed.messages)
    for token in spec.must_mention:
        if token not in blob:
            errors.append(f"model-visible text does not mention {token!r}")
    if spec.must_match_any:
        haystack = blob.lower()
        if not any(token.lower() in haystack for token in spec.must_match_any):
            errors.append(f"model-visible text matches none of {list(spec.must_match_any)}")
    for name in spec.must_execute:
        if name not in calls:
            errors.append(f"function {name} did not run")
    for name in spec.must_not_execute:
        if name in calls:
            errors.append(f"function {name} ran and should have been rejected")
    if spec.min_result_length is not None:
        longest = max((len(message) for message in observed.messages), default=0)
        if longest < spec.min_result_length:
            errors.append(
                f"longest tool result is {longest} characters; expected at least {spec.min_result_length}"
            )
    return errors


def evaluate_error(spec: ErrorSpec, observed: ErrorObservation) -> list[str]:
    if spec.require_model_visible and not observed.returned_to_model:
        detail = observed.message.strip() or observed.exception_type or "empty error"
        return [f"error was not returned to the model: {detail}"]
    text = observed.message or ""
    if not text.strip():
        return ["no error was produced; the tool call was accepted"]
    errors: list[str] = []
    folded = text.lower()
    for token in spec.must_mention:
        if token.lower() not in folded:
            errors.append(f"error text does not mention {token!r}")
    if not any(pattern in folded for pattern in _ACTIONABLE):
        errors.append(f"error text is not actionable: {text}")
    return errors


def rejection_matches(exc: BaseException, expect: Signature) -> bool:
    if not expect.accept_rejection_mentioning:
        return False
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(token.lower() in text for token in expect.accept_rejection_mentioning)


def _function_block(schema: Any, errors: list[str]) -> dict[str, Any] | None:
    if not isinstance(schema, dict):
        errors.append("adapter returned a non-object schema")
        return None
    function = schema.get("function")
    if not isinstance(function, dict):
        errors.append("adapter did not return an OpenAI tool with a function object")
        return None
    return function


def _check_prop(schema: Any, expect: Prop, path: str, is_required: bool) -> list[str]:
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: schema is not an object"]
    if expect.required is not None and is_required != expect.required:
        errors.append(f"{path}: required={is_required}, expected {expect.required}")
    types = json_types(schema)
    if expect.type and expect.type not in types:
        errors.append(f"{path}: type {sorted(types) or 'missing'} does not include {expect.type}")
    if expect.any_of_types:
        missing = [name for name in expect.any_of_types if name not in types]
        if missing:
            errors.append(f"{path}: union is missing types {missing} (observed {sorted(types)})")
    if expect.nullable is not None and is_nullable(schema) != expect.nullable:
        errors.append(f"{path}: nullable={is_nullable(schema)}, expected {expect.nullable}")
    if expect.enum is not None:
        observed = enum_values(schema)
        if observed is None or set(observed) != set(expect.enum):
            errors.append(f"{path}: enum {observed}, expected {list(expect.enum)}")
    if expect.description_contains:
        text = description_text(schema)
        if expect.description_contains not in text:
            errors.append(f"{path}: description {text!r} does not contain {expect.description_contains!r}")
    if expect.format is not None and expect.format not in _formats(schema):
        observed_formats = sorted(_formats(schema)) or ["missing"]
        errors.append(f"{path}: format {observed_formats} does not include {expect.format}")
    if expect.minimum is not None and not _minimum_matches(schema, expect.minimum):
        errors.append(f"{path}: minimum {schema.get('minimum')!r}, expected {expect.minimum}")
    if expect.any_of:
        errors.extend(_check_any_of(schema, expect.any_of, path))
    if expect.additional_properties_type:
        errors.extend(_check_additional_properties_type(schema, expect.additional_properties_type, path))
    if expect.items is not None:
        items = schema.get("items")
        if not isinstance(items, dict):
            errors.append(f"{path}.items is missing")
        else:
            errors.extend(_check_prop(items, expect.items, f"{path}.items", False))
    if expect.properties:
        child_properties = schema.get("properties")
        if not isinstance(child_properties, dict):
            errors.append(f"{path}.properties is missing")
        else:
            child_required = set(schema.get("required") or [])
            for name, child in expect.properties.items():
                if name not in child_properties:
                    errors.append(f"missing property {path}.{name}")
                    continue
                errors.extend(
                    _check_prop(child_properties[name], child, f"{path}.{name}", name in child_required)
                )
    return errors


def _check_additional_properties_type(schema: dict[str, Any], json_type: str, path: str) -> list[str]:
    additional = schema.get("additionalProperties")
    if not isinstance(additional, dict) or json_type not in json_types(additional):
        return [f"{path}.additionalProperties does not declare {json_type} (observed {additional!r})"]
    return []


def _instance_errors(parameters: dict[str, Any], expect: Signature) -> list[str]:
    errors: list[str] = []
    try:
        validator = Draft202012Validator(parameters)
    except SchemaError as exc:
        return [f"parameters schema is not a valid JSON Schema: {exc.message}"]
    minimal = {name: _sample(prop) for name, prop in expect.properties.items() if prop.required is not False}
    full = {name: _sample(prop) for name, prop in expect.properties.items()}
    errors.extend(_validate_instance(validator, minimal, "required-only instance"))
    errors.extend(_validate_instance(validator, full, "full instance"))
    for name, prop in expect.properties.items():
        if prop.nullable and prop.required is not False:
            nulled = dict(minimal)
            nulled[name] = None
            errors.extend(_validate_instance(validator, nulled, f"null {name}"))
        if prop.nullable and prop.required is False:
            nulled = dict(full)
            nulled[name] = None
            errors.extend(_validate_instance(validator, nulled, f"null {name}"))
    if expect.additional_properties_type:
        extra = dict(minimal)
        extra["extra_field"] = _sample(Prop(type=expect.additional_properties_type))
        errors.extend(_validate_instance(validator, extra, "kwargs instance"))
    return errors


def _validate_instance(validator: Draft202012Validator, instance: dict[str, Any], label: str) -> list[str]:
    problems = sorted(error.message for error in validator.iter_errors(instance))
    if not problems:
        return []
    return [f"{label} was rejected: {problems[0]}"]


def _formats(schema: Any) -> set[str]:
    found: set[str] = set()
    if not isinstance(schema, dict):
        return found
    if isinstance(schema.get("format"), str):
        found.add(schema["format"])
    for key in ("anyOf", "oneOf", "allOf"):
        for branch in schema.get(key) or []:
            found |= _formats(branch)
    return found


def _minimum_matches(schema: dict[str, Any], expected: float) -> bool:
    observed = schema.get("minimum", schema.get("exclusiveMinimum"))
    if isinstance(observed, bool) or not isinstance(observed, (int, float)):
        return False
    return abs(float(observed) - float(expected)) < 1e-9


def _check_any_of(schema: dict[str, Any], expected: tuple[Prop, ...], path: str) -> list[str]:
    branches: list[dict[str, Any]] = []
    for key in ("anyOf", "oneOf"):
        for branch in schema.get(key) or []:
            if isinstance(branch, dict):
                branches.append(branch)
    if not branches:
        return [f"{path}: expected {len(expected)} union branches, found none"]
    unused = list(branches)
    errors: list[str] = []
    for index, branch_expect in enumerate(expected):
        match_at = None
        for position, branch in enumerate(unused):
            if not _check_prop(branch, branch_expect, f"{path}.anyOf[{index}]", False):
                match_at = position
                break
        if match_at is None:
            errors.append(f"{path}: no union branch matched alternative {index}")
        else:
            unused.pop(match_at)
    for branch in unused:
        if json_types(branch) == {"null"}:
            continue
        errors.append(f"{path}: unexpected union branch")
    return errors


def _sample(prop: Prop) -> Any:
    if prop.any_of:
        return _sample(prop.any_of[0])
    if prop.enum:
        return prop.enum[0]
    if prop.nullable and prop.type is None and not prop.properties and prop.items is None:
        return None
    kind = prop.type or (prop.any_of_types[0] if prop.any_of_types else None)
    if kind == "integer":
        return 1
    if kind == "number":
        return 0.5
    if kind == "boolean":
        return True
    if kind == "array":
        return [] if prop.items is None else [_sample(prop.items)]
    if kind == "object" or prop.properties:
        return {name: _sample(child) for name, child in (prop.properties or {}).items()}
    return "example"
